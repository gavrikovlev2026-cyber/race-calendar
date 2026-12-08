"""Источники расписания. Новая серия = новый Provider (или одна строка в service.py)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from countries import country_from_f1, country_from_location
from models import Race, parse_dt

if TYPE_CHECKING:
    import httpx


class Provider:
    key = "base"          # имя файла кэша
    label = "Источник"    # для сообщений об ошибках
    remote = True         # False: локальный файл, кэшировать не нужно

    async def fetch(self, year: int, client: httpx.AsyncClient) -> list[Race]:
        raise NotImplementedError


class F1Provider(Provider):
    """Формула 1 через Jolpica (преемник Ergast). Ключ не нужен."""

    key, label = "f1", "F1"
    URL = "https://api.jolpi.ca/ergast/f1/{year}.json"

    async def fetch(self, year, client):
        resp = await client.get(self.URL.format(year=year), params={"limit": 100})
        resp.raise_for_status()
        items = resp.json()["MRData"]["RaceTable"]["Races"]
        return [
            Race(
                series="F1",
                name=it["raceName"],
                # если время старта ещё не опубликовано, берём 12:00 UTC
                start=parse_dt(f'{it["date"]}T{it.get("time", "12:00:00Z")}'),
                circuit=it["Circuit"]["circuitName"],
                country=country_from_f1(it["Circuit"]["Location"].get("country", "")),
            )
            for it in items
        ]


class IcsProvider(Provider):
    """Любая .ics-лента (WEC, IMSA, GTWC, DTM ...)."""

    def __init__(self, key: str, series: str, url: str,
                 skip: tuple[str, ...] = ()):
        self.key, self.label, self.series = key, series, series
        self.url = url
        self.skip = skip

    async def fetch(self, year, client):
        resp = await client.get(self.url)
        resp.raise_for_status()
        races = parse_ics(resp.text, self.series, skip=self.skip)
        return [r for r in races if r.start.year == year]


_NAME_PREFIXES = (
    "FIA WEC | ",
    "FIA WEC - ",
    "WEC | ",
    "WEC - ",
    "IMSA WeatherTech Championship | ",
    "GTWC America & IGTC | ",
    "GTWC America | ",
    "GTWC Europe & IGTC | ",
    "GTWC Europe | ",
)


def _clean_name(name: str) -> str:
    """Убирает название серии из SUMMARY и делает «|» аккуратным разделителем."""
    for prefix in _NAME_PREFIXES:
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    return " · ".join(part.strip() for part in name.split("|") if part.strip())


def _unescape(s: str) -> str:
    s = (s.replace("\\N", "\n").replace("\\n", "\n")
          .replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\"))
    # в некоторых лентах встречается экранированная запятая после обратного слэша
    return " ".join(s.replace("\\,", ",").split())


def _param(head: str, name: str) -> str | None:
    for part in head.split(";")[1:]:
        key, _, value = part.partition("=")
        if key.strip().upper() == name:
            return value.strip().strip('"')
    return None


def _ics_dt(head: str, value: str) -> tuple[datetime, bool]:
    """'DTSTART;VALUE=DATE:20261213', 'DTSTART;TZID=Europe/Paris:...' или UTC."""
    value = value.strip()
    is_date = (_param(head, "VALUE") or "").upper() == "DATE" or "T" not in value
    if is_date:
        # полдень UTC, чтобы дата не «переезжала» при выводе в другом поясе
        return datetime.strptime(value[:8], "%Y%m%d").replace(
            hour=12, tzinfo=timezone.utc), True

    utc = value.endswith("Z")
    fmt = "%Y%m%dT%H%M%SZ" if utc else "%Y%m%dT%H%M%S"
    naive = datetime.strptime(value[:16], fmt)
    if utc:
        return naive.replace(tzinfo=timezone.utc), False

    tzid = _param(head, "TZID")
    if tzid:
        try:
            return naive.replace(tzinfo=ZoneInfo(tzid)).astimezone(timezone.utc), False
        except (ZoneInfoNotFoundError, ValueError):
            pass  # на устройстве может не быть базы часовых поясов
    return naive.replace(tzinfo=timezone.utc), False


def parse_ics(text: str, series: str, skip: tuple[str, ...] = ()) -> list[Race]:
    lines: list[str] = []
    for raw in text.splitlines():  # «сложенные» строки склеиваем
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw)

    races: list[Race] = []
    seen: set[tuple[str, str]] = set()
    event: dict[str, str] | None = None
    for line in lines:
        if line == "BEGIN:VEVENT":
            event = {}
        elif line == "END:VEVENT":
            has_start = event is not None and any(
                h.split(";")[0].upper() == "DTSTART" for h in event)
            if event and "SUMMARY" in event and has_start:
                start_head = next(h for h in event if h.split(";")[0].upper() == "DTSTART")
                start, all_day = _ics_dt(start_head, event[start_head])
                name = _clean_name(_unescape(event.get("SUMMARY", "")))
                cancelled = event.get("STATUS", "").upper() == "CANCELLED"
                skipped = any(token.casefold() in name.casefold() for token in skip)
                key = (name.casefold(), start.date().isoformat())
                if name and not cancelled and not skipped and key not in seen:
                    seen.add(key)
                    end = None
                    end_head = next(
                        (h for h in event if h.split(";")[0].upper() == "DTEND"), None)
                    if end_head:
                        end, end_all_day = _ics_dt(end_head, event[end_head])
                        if all_day and end_all_day:  # в .ics конец дня не включается
                            end = (end - timedelta(days=1)).replace(
                                hour=23, minute=59, second=59)
                        elif end <= start:
                            end = None
                    elif all_day:
                        end = start.replace(hour=23, minute=59, second=59)
                    location = _unescape(event.get("LOCATION", ""))
                    races.append(Race(
                        series=series,
                        name=name,
                        start=start,
                        end=end,
                        circuit=location,
                        country=country_from_location(location),
                        all_day=all_day,
                    ))
            event = None
        elif event is not None and ":" in line:
            head, _, value = line.partition(":")
            event[head.strip()] = value
    return races
