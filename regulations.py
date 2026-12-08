"""Загрузка краткого регламента из data/regulations.json."""
from __future__ import annotations

import json
from pathlib import Path

REGS_PATH = Path(__file__).parent / "data" / "regulations.json"


def load_regulations() -> dict:
    """При ошибке чтения возвращает пустую структуру, и вкладка покажет сообщение."""
    try:
        data = json.loads(REGS_PATH.read_text(encoding="utf-8"))
        data["disciplines"]  # проверка структуры
        return data
    except (OSError, ValueError, KeyError):
        return {"updated": "", "disclaimer": "", "disciplines": []}
