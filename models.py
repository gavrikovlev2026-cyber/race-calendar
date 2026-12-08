from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone


def parse_dt(value: str) -> datetime:
    """ISO-строка -> datetime в UTC. Понимает 'Z' и дату без времени."""
    dt = datetime.fromisoformat(value.strip())
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@dataclass(frozen=True)
class Race:
    series: str                  # "F1", "WEC", "IMSA", "GTWC Europe"...
    name: str                    # "24 Hours of Le Mans"
    start: datetime              # всегда UTC
    end: datetime | None = None  # для многодневных этапов
    circuit: str = ""
    country: str = ""
    all_day: bool = False        # этап без точного времени старта

    @property
    def key(self) -> str:
        """Стабильный ключ для избранного: серия + название + дата."""
        raw = f"{self.series}|{self.name}|{self.start.date().isoformat()}"
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]

    @property
    def finish(self) -> datetime:
        return self.end or self.start

    def to_json(self) -> dict:
        return {
            "series": self.series,
            "name": self.name,
            "start": self.start.isoformat(),
            "end": self.end.isoformat() if self.end else None,
            "circuit": self.circuit,
            "country": self.country,
            "all_day": self.all_day,
        }

    @classmethod
    def from_json(cls, d: dict) -> Race:
        return cls(
            series=d["series"],
            name=d["name"],
            start=parse_dt(d["start"]),
            end=parse_dt(d["end"]) if d.get("end") else None,
            circuit=d.get("circuit", ""),
            country=d.get("country", ""),
            all_day=bool(d.get("all_day", False)),
        )
