"""Источники расписания. Новая серия = новый Provider (или одна строка в service.py)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING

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
                country=it["Circuit"]["Location"].get("country", ""),
            )
            for it in items
        ]


class IcsProvider(Provider):
    """Любая .ics-лента (WEC, IMSA, GTWC, DTM ...). Ссылку подставляете сами."""

    def __init__(self, key: str, series: str, url: str):
        self.key, self.label, self.series, self.url = key, series, series, url

    async def fetch(self, year, client):
        resp = await client.get(self.url)
        resp.raise_for_status()
        return [r for r in parse_ics(resp.text, self.series) if r.start.year == year]


class JsonProvider(Provider):
    """Ручной список из data/manual_races.json: для серий без API и без ленты."""

    key, label, remote = "manual", "Свой список", False

    def __init__(self, path: Path):
        self.path = path

    async def fetch(self, year, client):
        data = json.loads(self.path.read_text(encoding="utf-8"))
        return [r for r in map(Race.from_json, data) if r.start.year == year]


def _unescape(s: str) -> str:
    return s.replace("\\,", ",").replace("\\;", ";").replace("\\n", " ").strip()


def _ics_dt(value: str) -> tuple[datetime, bool]:
    """'20261213T140000Z' или '20261213' -> (UTC-время, это целый день?).
    Время с TZID пока читается как UTC: для календарей гонок обычно хватает."""
    value = value.strip()
    if "T" in value:
        fmt = "%Y%m%dT%H%M%SZ" if value.endswith("Z") else "%Y%m%dT%H%M%S"
        return datetime.strptime(value, fmt).replace(tzinfo=timezone.utc), False
    return datetime.strptime(value, "%Y%m%d").replace(tzinfo=timezone.utc), True


def parse_ics(text: str, series: str) -> list[Race]:
    lines: list[str] = []
    for raw in text.splitlines():  # «сложенные» строки склеиваем
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw)

    races: list[Race] = []
    event: dict[str, str] | None = None
    for line in lines:
        if line == "BEGIN:VEVENT":
            event = {}
        elif line == "END:VEVENT":
            if event and "DTSTART" in event:
                start, all_day = _ics_dt(event["DTSTART"])
                end = _ics_dt(event["DTEND"])[0] if "DTEND" in event else None
                if end and all_day:  # в .ics конец целого дня не включается
                    end -= timedelta(days=1)
                races.append(Race(
                    series=series,
                    name=_unescape(event.get("SUMMARY", "")),
                    start=start,
                    end=end,
                    circuit=_unescape(event.get("LOCATION", "")),
                ))
            event = None
        elif event is not None and ":" in line:
            head, _, value = line.partition(":")
            event[head.split(";")[0].upper()] = value
    return races
