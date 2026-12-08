"""Загрузка расписания из всех источников + кэш на диске."""
from __future__ import annotations

import asyncio
import json
import os
import tempfile
import time
from pathlib import Path

import httpx

from models import Race
from providers import F1Provider, IcsProvider, Provider

DATA_DIR = Path(__file__).parent / "data"

# Открытые источники. Ссылки на ICS-ленты взяты с toomuchracing.com/calendar/
# (публичные календари Google, обновляются организаторами серий).
PROVIDERS: list[Provider] = [
    F1Provider(),
    IcsProvider(
        "wec", "WEC",
        "https://calendar.google.com/calendar/ical/"
        "61jccgg4rshh1temqk0dj4lens%40group.calendar.google.com/public/basic.ics",
        skip=("[TEST]", "Prologue", "Test Day"),
    ),
    IcsProvider(
        "imsa", "IMSA",
        "https://calendar.google.com/calendar/ical/"
        "njulhksvo83qeoruc3nhend9js%40group.calendar.google.com/public/basic.ics",
        skip=("[TEST]", "Roar Before"),
    ),
    IcsProvider(
        "gtwc_eu", "GTWC Europe",
        "https://calendar.google.com/calendar/ical/"
        "drne83rrmn7m9baje25qh2248s%40group.calendar.google.com/public/basic.ics",
    ),
    IcsProvider(
        "gtwc_am", "GTWC America",
        "https://www.google.com/calendar/ical/"
        "1g47v5qu33g114060qa1ula9d0%40group.calendar.google.com/public/basic.ics",
    ),
]

SOURCE_NAMES = ["F1 · Jolpica", "WEC", "IMSA", "GTWC Europe", "GTWC America"]

_BASE = (os.getenv("FLET_APP_STORAGE_CACHE")
         or os.getenv("FLET_APP_STORAGE_DATA")
         or tempfile.gettempdir())
CACHE_DIR = Path(_BASE) / "race_calendar"
CACHE_TTL = 12 * 3600  # секунд; у Jolpica лимит 4 запроса/с и 500/час

_HEADERS = {"User-Agent": "RaceCalendar/0.2 (+https://github.com/gavrikovlev2026-cyber/race-calendar)"}


def _read_cache(path: Path, *, fresh_only: bool) -> list[Race] | None:
    try:
        if fresh_only and time.time() - path.stat().st_mtime > CACHE_TTL:
            return None
        return [Race.from_json(d) for d in json.loads(path.read_text("utf-8"))]
    except (OSError, ValueError, KeyError):
        return None


def _write_cache(path: Path, races: list[Race]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps([r.to_json() for r in races], ensure_ascii=False), "utf-8")
    except OSError:
        pass  # кэш приятный бонус, без него приложение тоже работает


async def _load_one(p: Provider, year: int, client: httpx.AsyncClient, force: bool):
    path = CACHE_DIR / f"{p.key}_{year}.json"
    if p.remote and not force:
        fresh = _read_cache(path, fresh_only=True)
        if fresh is not None:
            return fresh, None
    try:
        races = await p.fetch(year, client)
    except Exception as exc:  # нет сети, лимит API, поменялся формат ответа
        stale = _read_cache(path, fresh_only=False) if p.remote else None
        note = f"{p.label}: не удалось обновить ({type(exc).__name__})"
        return stale or [], note + (", показаны сохранённые данные" if stale else "")
    if p.remote:
        _write_cache(path, races)
    return races, None


async def load_year(year: int, force: bool = False) -> tuple[list[Race], list[str]]:
    """Все гонки года из всех источников и список сообщений об ошибках."""
    async with httpx.AsyncClient(timeout=20, follow_redirects=True,
                                 headers=_HEADERS) as client:
        results = await asyncio.gather(
            *(_load_one(p, year, client, force) for p in PROVIDERS))
    races = sorted((r for rs, _ in results for r in rs), key=lambda r: r.start)
    return races, [err for _, err in results if err]


def in_month(race: Race, year: int, month: int) -> bool:
    """Этап (или его часть) попадает в месяц."""
    if race.all_day:
        start, end = race.start.date(), race.finish.date()
    else:
        start, end = race.start.astimezone().date(), race.finish.astimezone().date()
    return (start.year, start.month) <= (year, month) <= (end.year, end.month)
