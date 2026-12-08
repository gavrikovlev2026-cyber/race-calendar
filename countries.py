"""Страны и флаги: подсказки из строки LOCATION в .ics и из F1 API."""
from __future__ import annotations

COUNTRY_FLAGS = {
    "Австралия": "🇦🇺",
    "Австрия": "🇦🇹",
    "Азербайджан": "🇦🇿",
    "Аргентина": "🇦🇷",
    "Бахрейн": "🇧🇭",
    "Бельгия": "🇧🇪",
    "Бразилия": "🇧🇷",
    "Великобритания": "🇬🇧",
    "Венгрия": "🇭🇺",
    "Вьетнам": "🇻🇳",
    "Германия": "🇩🇪",
    "Дания": "🇩🇰",
    "Индия": "🇮🇳",
    "Испания": "🇪🇸",
    "Италия": "🇮🇹",
    "Канада": "🇨🇦",
    "Катар": "🇶🇦",
    "Китай": "🇨🇳",
    "Колумбия": "🇨🇴",
    "Малайзия": "🇲🇾",
    "Марокко": "🇲🇦",
    "Мексика": "🇲🇽",
    "Монако": "🇲🇨",
    "Нидерланды": "🇳🇱",
    "Новая Зеландия": "🇳🇿",
    "ОАЭ": "🇦🇪",
    "Португалия": "🇵🇹",
    "Россия": "🇷🇺",
    "Саудовская Аравия": "🇸🇦",
    "Сингапур": "🇸🇬",
    "США": "🇺🇸",
    "Турция": "🇹🇷",
    "Финляндия": "🇫🇮",
    "Франция": "🇫🇷",
    "Швейцария": "🇨🇭",
    "Швеция": "🇸🇪",
    "ЮАР": "🇿🇦",
    "Южная Корея": "🇰🇷",
    "Япония": "🇯🇵",
}

_ALIASES = {
    "australia": "Австралия",
    "austria": "Австрия",
    "azerbaijan": "Азербайджан",
    "argentina": "Аргентина",
    "bahrain": "Бахрейн",
    "belgium": "Бельгия",
    "brazil": "Бразилия",
    "brasil": "Бразилия",
    "great britain": "Великобритания",
    "united kingdom": "Великобритания",
    "uk": "Великобритания",
    "england": "Великобритания",
    "hungary": "Венгрия",
    "vietnam": "Вьетнам",
    "germany": "Германия",
    "deutschland": "Германия",
    "denmark": "Дания",
    "india": "Индия",
    "spain": "Испания",
    "españa": "Испания",
    "italy": "Италия",
    "italia": "Италия",
    "canada": "Канада",
    "qatar": "Катар",
    "china": "Китай",
    "colombia": "Колумбия",
    "malaysia": "Малайзия",
    "morocco": "Марокко",
    "mexico": "Мексика",
    "méxico": "Мексика",
    "monaco": "Монако",
    "netherlands": "Нидерланды",
    "holland": "Нидерланды",
    "new zealand": "Новая Зеландия",
    "uae": "ОАЭ",
    "united arab emirates": "ОАЭ",
    "abu dhabi": "ОАЭ",
    "portugal": "Португалия",
    "russia": "Россия",
    "saudi arabia": "Саудовская Аравия",
    "singapore": "Сингапур",
    "usa": "США",
    "united states": "США",
    "united states of america": "США",
    "turkey": "Турция",
    "türkiye": "Турция",
    "finland": "Финляндия",
    "france": "Франция",
    "switzerland": "Швейцария",
    "sweden": "Швеция",
    "south africa": "ЮАР",
    "south korea": "Южная Корея",
    "korea": "Южная Корея",
    "japan": "Япония",
}


def country_from_location(location: str) -> str:
    """Ищет название страны в конце LOCATION (после запятых)."""
    if not location:
        return ""
    parts = [p.strip() for p in location.replace("\\,", ",").split(",")]
    for part in reversed(parts):
        key = " ".join(part.lower().replace(".", "").split())
        if key in _ALIASES:
            return _ALIASES[key]
    return ""


def country_from_f1(value: str) -> str:
    """F1 API отдаёт английские названия стран, приводим к русским."""
    key = " ".join((value or "").lower().replace(".", "").split())
    return _ALIASES.get(key, value or "")


def flag(country: str) -> str:
    return COUNTRY_FLAGS.get(country, "")
