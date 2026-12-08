from __future__ import annotations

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
    series: str                  # "F1", "GT3", "WEC / Le Mans"
    name: str                    # "Abu Dhabi Grand Prix"
    start: datetime              # всегда UTC
    end: datetime | None = None  # для многодневных этапов
    circuit: str = ""
    country: str = ""

    def to_json(self) -> dict:
        return {
            "series": self.series,
            "name": self.name,
            "start": self.start.isoformat(),
            "end": self.end.isoformat() if self.end else None,
            "circuit": self.circuit,
            "country": self.country,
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
        )
