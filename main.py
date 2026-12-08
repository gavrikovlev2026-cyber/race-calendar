from __future__ import annotations

from datetime import datetime

import flet as ft

from models import Race
from regulations import load_regulations
from service import in_month, load_year

MONTHS = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
          "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
MONTHS_SHORT = ["янв", "фев", "мар", "апр", "мая", "июн",
                "июл", "авг", "сен", "окт", "ноя", "дек"]
WEEKDAYS = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]

SERIES_COLORS = {
    "F1": ft.Colors.RED_400,
    "GT3": ft.Colors.AMBER_600,
    "WEC / Le Mans": ft.Colors.BLUE_400,
}
FALLBACK_COLORS = [ft.Colors.TEAL_400, ft.Colors.PURPLE_300,
                   ft.Colors.GREEN_400, ft.Colors.ORANGE_400]


def color_for(series: str) -> str:
    # цвет новой серии стабилен между запусками (hash() у строк случайный)
    return SERIES_COLORS.get(series) or FALLBACK_COLORS[sum(map(ord, series)) % len(FALLBACK_COLORS)]


def when(race: Race) -> str:
    s = race.start.astimezone()  # время показывается по поясу устройства
    if race.end and race.end.astimezone().date() != s.date():
        e = race.end.astimezone()
        if (e.year, e.month) == (s.year, s.month):
            return f"{s.day}–{e.day} {MONTHS_SHORT[s.month - 1]}"
        return f"{s.day} {MONTHS_SHORT[s.month - 1]} – {e.day} {MONTHS_SHORT[e.month - 1]}"
    return f"{WEEKDAYS[s.weekday()]}, {s.day} {MONTHS_SHORT[s.month - 1]}, {s:%H:%M}"


class RaceCalendar:
    def __init__(self, page: ft.Page):
        now = datetime.now()
        self.page = page
        self.year, self.month = now.year, now.month
        self.data: dict[int, tuple[list[Race], list[str]]] = {}  # год -> (гонки, ошибки)
        self.hidden: set[str] = set()                            # выключенные серии

        self.title = ft.Text(size=20, weight=ft.FontWeight.BOLD, expand=True,
                             text_align=ft.TextAlign.CENTER)
        self.loading = ft.ProgressBar(visible=False)
        self.notice = ft.Text(size=12, color=ft.Colors.ERROR, visible=False)
        self.chips = ft.Row(wrap=True, spacing=6)
        self.races = ft.ListView(expand=True, spacing=4)

    def view(self) -> ft.Control:
        header = ft.Row(controls=[
            ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, on_click=self.prev_month),
            self.title,
            ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, on_click=self.next_month),
            ft.IconButton(icon=ft.Icons.REFRESH, tooltip="Обновить", on_click=self.reload),
        ])
        return ft.Column(expand=True, controls=[
            header, self.loading, self.chips, self.notice, self.races,
        ])

    # --- действия ---------------------------------------------------------
    async def prev_month(self, e):
        self.month -= 1
        if self.month == 0:
            self.year, self.month = self.year - 1, 12
        await self.load()

    async def next_month(self, e):
        self.month += 1
        if self.month == 13:
            self.year, self.month = self.year + 1, 1
        await self.load()

    async def reload(self, e):
        await self.load(force=True)

    def toggle(self, series: str):
        if series in self.hidden:
            self.hidden.discard(series)
        else:
            self.hidden.add(series)
        self.render()

    async def load(self, force: bool = False):
        if force or self.year not in self.data:
            self.loading.visible = True
            self.page.update()
            self.data[self.year] = await load_year(self.year, force=force)
            self.loading.visible = False
        self.render()

    # --- отрисовка --------------------------------------------------------
    def render(self):
        races, errors = self.data.get(self.year, ([], []))
        month_races = [r for r in races if in_month(r, self.year, self.month)]
        shown = [r for r in month_races if r.series not in self.hidden]

        self.title.value = f"{MONTHS[self.month - 1]} {self.year}"
        self.notice.value, self.notice.visible = "\n".join(errors), bool(errors)
        self.chips.controls = [
            ft.Chip(
                label=ft.Text(s),
                selected=s not in self.hidden,
                on_select=lambda e, s=s: self.toggle(s),
            )
            for s in sorted({r.series for r in races})
        ]
        if shown:
            self.races.controls = [self.card(r) for r in shown]
        else:
            text = ("Серии этого месяца выключены. Включите нужные фильтры выше."
                    if month_races else
                    "В этом месяце гонок нет. Листайте месяцы стрелками.")
            self.races.controls = [ft.Text(text, color=ft.Colors.OUTLINE)]
        self.page.update()

    def card(self, race: Race) -> ft.Control:
        finished = (race.end or race.start).astimezone() < datetime.now().astimezone()
        color = color_for(race.series)
        place = ", ".join(x for x in (race.circuit, race.country) if x)
        return ft.Card(content=ft.Container(
            padding=12,
            opacity=0.5 if finished else 1,
            content=ft.Row(spacing=12, controls=[
                ft.Container(width=5, height=54, bgcolor=color, border_radius=3),
                ft.Column(expand=True, spacing=2, controls=[
                    ft.Text(race.name, weight=ft.FontWeight.BOLD),
                    ft.Text(when(race), size=13),
                    ft.Text(place, size=12, color=ft.Colors.OUTLINE, visible=bool(place)),
                ]),
                ft.Text(race.series, size=12, color=color),
            ]),
        ))


class Regulations:
    """Вторая вкладка: краткий регламент по дисциплинам (data/regulations.json)."""

    def __init__(self, page: ft.Page):
        self.page = page
        self.data = load_regulations()
        self.items = {d["id"]: d for d in self.data["disciplines"]}
        self.current = next(iter(self.items), None)
        self.chips = ft.Row(wrap=True, spacing=6)
        self.body = ft.ListView(expand=True, spacing=4)

    def view(self) -> ft.Control:
        return ft.Column(expand=True, controls=[self.chips, self.body])

    def select(self, discipline_id: str):
        self.current = discipline_id
        self.render()

    def render(self):
        self.chips.controls = [
            ft.Chip(
                label=ft.Text(d["title"]),
                selected=d["id"] == self.current,
                on_select=lambda e, i=d["id"]: self.select(i),
            )
            for d in self.items.values()
        ]
        d = self.items.get(self.current)
        if d is None:
            self.body.controls = [ft.Text(
                "Не удалось прочитать data/regulations.json.", color=ft.Colors.ERROR)]
        else:
            color = color_for(d["series"])
            controls = [ft.Text(d.get("tagline", ""), color=ft.Colors.OUTLINE)]
            controls += [self.section(s, color) for s in d["sections"]]
            if d.get("links"):
                controls.append(self.sources(d["links"]))
            controls.append(ft.Text(
                f'{self.data["disclaimer"]} Обновлено: {self.data["updated"]}.',
                size=12, color=ft.Colors.OUTLINE))
            self.body.controls = controls
        self.page.update()

    def section(self, section: dict, color: str) -> ft.Control:
        rows = [
            ft.Row(
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.START,
                controls=[ft.Text("•", color=color), ft.Text(item, expand=True)],
            )
            for item in section["items"]
        ]
        return ft.Card(content=ft.Container(
            padding=12,
            content=ft.Column(spacing=6, controls=[
                ft.Text(section["title"], weight=ft.FontWeight.BOLD, color=color),
                *rows,
            ]),
        ))

    def sources(self, links: list[dict]) -> ft.Control:
        def button(link: dict) -> ft.Control:
            async def open_link(e):
                await ft.UrlLauncher().launch_url(link["url"])
            return ft.TextButton(content=link["title"], on_click=open_link)

        return ft.Card(content=ft.Container(
            padding=12,
            content=ft.Column(spacing=0, controls=[
                ft.Text("Официальные документы и источники", weight=ft.FontWeight.BOLD),
                *[button(link) for link in links],
            ]),
        ))


async def main(page: ft.Page):
    page.title = "Календарь гонок"
    page.theme_mode = ft.ThemeMode.DARK
    calendar = RaceCalendar(page)
    rules = Regulations(page)
    page.add(ft.SafeArea(
        expand=True,
        content=ft.Tabs(
            length=2,
            expand=True,
            content=ft.Column(expand=True, controls=[
                ft.TabBar(tabs=[ft.Tab(label="Календарь"), ft.Tab(label="Регламент")]),
                ft.TabBarView(expand=True, controls=[calendar.view(), rules.view()]),
            ]),
        ),
    ))
    rules.render()
    await calendar.load()


ft.run(main)
