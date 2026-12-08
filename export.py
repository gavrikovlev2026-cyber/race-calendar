"""Экспорт расписания в .ics и отправка через системное меню «Поделиться»."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import flet as ft

from models import Race


def _escape(value: str) -> str:
    return (value.replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def build_ics(races: list[Race], calendar_name: str = "Календарь гонок") -> str:
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Race Calendar//RU//",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_escape(calendar_name)}",
        "X-WR-TIMEZONE:UTC",
    ]
    for race in sorted(races, key=lambda r: r.start):
        summary = race.name if race.name.startswith(race.series) else f"{race.series}: {race.name}"
        lines.extend(["BEGIN:VEVENT", f"UID:{race.key}@race-calendar", f"DTSTAMP:{now}"])
        if race.all_day:
            lines.append(f"DTSTART;VALUE=DATE:{race.start:%Y%m%d}")
            last_day = (race.end or race.start).date()
            lines.append(f"DTEND;VALUE=DATE:{last_day + timedelta(days=1):%Y%m%d}")
        else:
            lines.append(f"DTSTART:{race.start:%Y%m%dT%H%M%SZ}")
            end = race.end if race.end and race.end > race.start else race.start + timedelta(hours=2)
            lines.append(f"DTEND:{end:%Y%m%dT%H%M%SZ}")
        lines.append(f"SUMMARY:{_escape(summary)}")
        if race.circuit:
            lines.append(f"LOCATION:{_escape(race.circuit)}")
        lines.append(f"DESCRIPTION:{_escape('Календарь гонок · ' + race.series)}")
        lines.append("TRANSP:OPAQUE")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


async def share_ics(share: ft.Share, paths: ft.StoragePaths, races: list[Race],
                    filename: str, title: str) -> ft.ShareResult:
    if not races:
        raise ValueError("Список гонок пуст")
    payload = build_ics(races, title).encode("utf-8")

    file: ft.ShareFile
    try:
        tmp = await paths.get_temporary_directory()
        path = Path(tmp) / filename
        path.write_bytes(payload)
        file = ft.ShareFile.from_path(str(path), name=filename)
    except Exception:
        # на веб-платформе временных путей нет — отправляем байты напрямую
        file = ft.ShareFile.from_bytes(payload, mime_type="text/calendar", name=filename)

    return await share.share_files(
        [file], title=title, subject=title,
        text="Расписание гонок в формате iCalendar",
    )
