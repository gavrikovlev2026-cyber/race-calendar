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
from providers import F1Provider, IcsProvider, JsonProvider, Provider  # noqa: F401

DATA_DIR = Path(__file__).parent / "data"

# Здесь подключаются серии: один источник = одна строка.
PROVIDERS: list[Provider] = [
    F1Provider(),
    JsonProvider(DATA_DIR / "manual_races.json"),
    # IcsProvider("wec", "WEC / Le Mans", "https://example.com/wec.ics"),
    # IcsProvider("gtwc", "GT3", "https://example.com/gt3.ics"),
]

_BASE = os.getenv("FLET_APP_STORAGE_CACHE") or os.getenv("FLET_APP_STORAGE_DATA") or tempfile.gettempdir()
CACHE_DIR = Path(_BASE) / "race_calendar"
CACHE_TTL = 12 * 3600  # секунд; у Jolpica лимит 4 запроса/с и 500/час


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
    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        results = await asyncio.gather(*(_load_one(p, year, client, force) for p in PROVIDERS))
    races = sorted((r for rs, _ in results for r in rs), key=lambda r: r.start)
    return races, [err for _, err in results if err]


def in_month(race: Race, year: int, month: int) -> bool:
    """Этап (или его часть) попадает в месяц по местному времени."""
    start, end = race.start.astimezone(), (race.end or race.start).astimezone()
    return (start.year, start.month) <= (year, month) <= (end.year, end.month)
