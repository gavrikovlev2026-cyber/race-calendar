"""Прогноз на ближайшие крупные этапы 2027 года.

Это не букмекерские коэффициенты, а предположение по известным на
11 декабря 2026 года данным: составам, календарю и изменениям регламента.
Обновляется вручную вместе с регламентом в data/regulations.json.
"""
from __future__ import annotations

from datetime import date

FORECAST_UPDATED = "11 декабря 2026"
FORECAST_WINDOW = "март — апрель 2027"

FORECASTS: list[dict] = [
    {
        "date": date(2027, 3, 14),
        "series": "F1",
        "name": "Гран-при Бахрейна",
        "circuit": "Bahrain International Circuit, Сахир",
        "favorite": "Mercedes · Антонелли / Расселл",
        "intrigue": (
            "Первый этап 2027 года. Новый баланс 58:42 в пользу ДВС и дистанция "
            "290 км вместо 305: меньше пит-стопов, важнее выход из медленных "
            "поворотов. Red Bull и Ferrari остаются в пределах одного пит-стопа."
        ),
        "confidence": "средняя",
    },
    {
        "date": date(2027, 3, 21),
        "series": "F1",
        "name": "Гран-при Саудовской Аравии",
        "circuit": "Jeddah Corniche Circuit, Джидда",
        "favorite": "Red Bull · Ферстаппен / Хаджар",
        "intrigue": (
            "Ночная уличная трасса с длинными прямыми играет на сторону "
            "двигателя. Если Mercedes не прибавит в мощности ДВС, здесь "
            "преимущество может перейти к Red Bull или Ferrari."
        ),
        "confidence": "низкая",
    },
    {
        "date": date(2027, 3, 27),
        "series": "WEC",
        "name": "Qatar 1812 km",
        "circuit": "Lusail International Circuit, Лусаил",
        "favorite": "Ferrari 499 P2",
        "intrigue": (
            "Старт сезона WEC: дебют McLaren и Ford, уход Peugeot и Alpine, "
            "обязательный ERS для новых машин и success handicap по итогам 2026. "
            "На 1812 км трафик LMGT3 может важнее BoP."
        ),
        "confidence": "средняя",
    },
    {
        "date": date(2027, 4, 4),
        "series": "F1",
        "name": "Гран-при Австралии",
        "circuit": "Albert Park Circuit, Мельбурн",
        "favorite": "McLaren · Норрис / Пиастри",
        "intrigue": (
            "Спринт-уик-энд и неровная быстрая трасса. С 2027 года КПП можно "
            "менять внутри сезона, поэтому гибкость команд в настройках станет "
            "заметнее, чем в 2026-м."
        ),
        "confidence": "низкая",
    },
    {
        "date": date(2027, 4, 11),
        "series": "WEC",
        "name": "6 Hours of Imola",
        "circuit": "Autodromo Enzo e Dino Ferrari, Имола",
        "favorite": "Toyota TR010 Hybrid",
        "intrigue": (
            "Всего шесть часов и узкая трасса: ошибки в трафике стоят дороже. "
            "BoP после Катара и быстрая адаптация новичков могут перетасовать "
            "первую тройку."
        ),
        "confidence": "низкая",
    },
    {
        "date": date(2027, 4, 25),
        "series": "WEC",
        "name": "6 Hours of Silverstone",
        "circuit": "Silverstone Circuit, Сильверстоун",
        "favorite": "Aston Martin Valkyrie",
        "intrigue": (
            "Silverstone возвращается в календарь впервые с сезона 2019/20. "
            "Домашний этап для Aston Martin и BMW, а дождь здесь обычное "
            "дело — шансы на неожиданный подиум высоки."
        ),
        "confidence": "низкая",
    },
]

FORECAST_DISCLAIMER = (
    "Прогноз — предположение по данным на "
    f"{FORECAST_UPDATED}, а не гарантия результата. "
    "Точные составы и BoP будут известны ближе к гонкам."
)
