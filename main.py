from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone

import flet as ft

from countries import flag
from export import share_ics
from forecast import (
    FORECAST_DISCLAIMER,
    FORECAST_UPDATED,
    FORECAST_WINDOW,
    FORECASTS,
)
from models import Race
from regulations import load_regulations
from service import SOURCE_NAMES, in_month, load_year

MONTHS = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
          "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
MONTHS_GEN = ["января", "февраля", "марта", "апреля", "мая", "июня",
              "июля", "августа", "сентября", "октября", "ноября", "декабря"]
MONTHS_SHORT = ["янв", "фев", "мар", "апр", "мая", "июн",
                "июл", "авг", "сен", "окт", "ноя", "дек"]
WEEKDAYS = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]
VERSION = "0.3.0"

BG = "#080C0B"
SURFACE = "#101816"
SURFACE_2 = "#16211E"
SURFACE_3 = "#1E2C27"
BORDER = "#26352F"
TEXT = "#F2F4EC"
MUTED = "#9BAA9F"
DIM = "#6B7B71"
ACCENT = "#C9F24D"   # кислотный лайм
AMBER = "#FF9E7A"    # тёплый коралл
GREEN = "#4FE0A6"    # мягкий ментол

SERIES_COLORS = {
    "F1": "#FF7A66",
    "WEC": "#53D6B0",
    "WEC / Le Mans": "#53D6B0",
    "IMSA": "#F2C14E",
    "GTWC Europe": "#B9A3FF",
    "GTWC America": "#5CC9C2",
    "GT3": "#E3D577",
}
SERIES_GRADIENTS = {
    "F1": ("#FF7A66", "#6B2A24"),
    "WEC": ("#53D6B0", "#124C3E"),
    "IMSA": ("#F2C14E", "#6A4A12"),
    "GTWC Europe": ("#B9A3FF", "#3A2E66"),
    "GTWC America": ("#5CC9C2", "#124B48"),
    "GT3": ("#E3D577", "#554B1A"),
}
FALLBACK_COLORS = ["#53D6B0", "#FF9E7A", "#B9A3FF", "#F2C14E"]
FALLBACK_GRADIENTS = [("#5CC9C2", "#124B48"), ("#FF9E7A", "#6B2A24")]


def _w(opacity: float, color) -> str:
    return ft.Colors.with_opacity(opacity, color)


def color_for(series: str) -> str:
    return SERIES_COLORS.get(series) or FALLBACK_COLORS[
        sum(map(ord, series)) % len(FALLBACK_COLORS)]


def gradient_for(series: str) -> tuple[str, str]:
    return SERIES_GRADIENTS.get(series) or FALLBACK_GRADIENTS[
        sum(map(ord, series)) % len(FALLBACK_GRADIENTS)]


def _local_date(race: Race):
    return race.start.date() if race.all_day else race.start.astimezone().date()


def _local_finish_date(race: Race):
    return race.finish.date() if race.all_day else race.finish.astimezone().date()


def is_finished(race: Race) -> bool:
    today = datetime.now().astimezone().date()
    if race.all_day:
        return _local_finish_date(race) < today
    return race.finish.astimezone() < datetime.now().astimezone()


def when(race: Race) -> str:
    s_date = _local_date(race)
    e_date = _local_finish_date(race)
    if e_date != s_date:
        if (s_date.year, s_date.month) == (e_date.year, e_date.month):
            return f"{s_date.day}–{e_date.day} {MONTHS_GEN[s_date.month - 1]}"
        if s_date.year == e_date.year:
            return (f"{s_date.day} {MONTHS_GEN[s_date.month - 1]} – "
                    f"{e_date.day} {MONTHS_GEN[e_date.month - 1]}")
        return (f"{s_date.day} {MONTHS_GEN[s_date.month - 1]} {s_date.year} – "
                f"{e_date.day} {MONTHS_GEN[e_date.month - 1]} {e_date.year}")
    if race.all_day:
        return f"{WEEKDAYS[s_date.weekday()]}, {s_date.day} {MONTHS_GEN[s_date.month - 1]}"
    s = race.start.astimezone()
    return (f"{WEEKDAYS[s.weekday()]}, {s.day} {MONTHS_GEN[s.month - 1]}"
            f" · {s:%H:%M}")


def full_when(race: Race) -> str:
    d = _local_date(race)
    return f"{when(race)} · {d.year}"


def date_block(race: Race) -> tuple[int, str, str]:
    if race.all_day:
        d = race.start.date()
    else:
        d = race.start.astimezone()
    return d.day, MONTHS_SHORT[d.month - 1], WEEKDAYS[d.weekday()]


def relative_label(race: Race) -> str:
    today = datetime.now().astimezone().date()
    start, end = _local_date(race), _local_finish_date(race)
    if start <= today <= end:
        return "Сегодня" if start == end else "Идёт"
    days = (start - today).days
    if days == 0:
        return "Сегодня"
    if days == 1:
        return "Завтра"
    if 2 <= days <= 7:
        return f"Через {days} дн."
    return ""


def plural_races(n: int) -> str:
    if n % 10 == 1 and n % 100 != 11:
        word = "гонка"
    elif n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        word = "гонки"
    else:
        word = "гонок"
    return f"{n} {word}"


def countdown_parts(target: datetime) -> list[str]:
    delta = int((target - datetime.now(timezone.utc)).total_seconds())
    if delta < 0:
        delta = 0
    days, rem = divmod(delta, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, seconds = divmod(rem, 60)
    return [f"{days:02d}", f"{hours:02d}", f"{minutes:02d}", f"{seconds:02d}"]


def build_theme() -> ft.Theme:
    scheme = ft.ColorScheme(
        primary=ACCENT,
        on_primary="#0A0C0B",
        secondary=AMBER,
        on_secondary="#241410",
        surface=SURFACE,
        on_surface=TEXT,
        on_surface_variant=MUTED,
        outline=BORDER,
        outline_variant="#1C2723",
        surface_container=SURFACE,
        surface_container_high=SURFACE_2,
        surface_container_highest=SURFACE_3,
        error="#FF7A66",
        on_error="#2A1210",
    )
    return ft.Theme(
        color_scheme=scheme,
        use_material3=True,
        scaffold_bgcolor=BG,
        card_bgcolor=SURFACE,
        divider_color=BORDER,
        font_family="Roboto",
    )


class RaceCalendarApp:
    def __init__(self, page: ft.Page, prefs: ft.SharedPreferences,
                 share: ft.Share, paths: ft.StoragePaths,
                 launcher: ft.UrlLauncher):
        now = datetime.now().astimezone()
        self.page = page
        self.prefs, self.share, self.paths = prefs, share, paths
        self.launcher = launcher
        self.year, self.month = now.year, now.month
        self.data: dict[int, tuple[list[Race], list[str]]] = {}
        self.favorites: dict[str, Race] = {}
        self.hidden: set[str] = set()
        self.favorites_only = False
        self.tab = 0
        self.sync_time: datetime | None = None
        self.hero_target: Race | None = None
        # Постоянные Text-контролы обратного отсчёта: переживают перерисовку,
        # поэтому таймер не шлёт патчи для уже удалённых элементов.
        self.cd_labels: list[ft.Text] = [
            ft.Text("00", size=19, weight=ft.FontWeight.W_800,
                    color="#FFFFFF", text_align=ft.TextAlign.CENTER)
            for _ in range(4)
        ]
        self.busy = False
        self.loading_text = ""

        self._build_layout()

    # ---------------------------------------------------------------- layout
    def _build_layout(self):
        self.sync_text = ft.Text("онлайн-календарь · 5 источников", size=9, color=MUTED)
        self.loading = ft.ProgressBar(
            height=2, color=ACCENT, bgcolor="transparent", visible=False)
        self.share_btn = ft.IconButton(
            icon=ft.Icons.IOS_SHARE, icon_color=TEXT, icon_size=19,
            tooltip="Поделиться расписанием (.ics)", on_click=self.share_current)
        self.refresh_btn = ft.IconButton(
            icon=ft.Icons.REFRESH, icon_color=TEXT, icon_size=20,
            tooltip="Обновить из источников", on_click=self.refresh)

        logo = ft.Container(
            width=40, height=40, border_radius=13, alignment=ft.Alignment.CENTER,
            gradient=ft.LinearGradient(
                colors=[ACCENT, AMBER],
                begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT),
            content=ft.Icon(ft.Icons.SPORTS_MOTORSPORTS, size=22, color="#0A0C0B"),
        )
        header = ft.Container(
            padding=ft.Padding.only(left=18, right=8, top=12, bottom=8),
            content=ft.Column(spacing=0, controls=[
                ft.Row(spacing=11, controls=[
                    logo,
                    ft.Column(expand=True, spacing=1, controls=[
                        ft.Text("RACE CALENDAR", size=15, weight=ft.FontWeight.W_900,
                                color=TEXT),
                        self.sync_text,
                    ]),
                    self.share_btn,
                    self.refresh_btn,
                ]),
                ft.Container(height=4),
                self.loading,
            ]),
        )

        # --- календарь ----------------------------------------------------
        self.month_title = ft.Text("", size=28, weight=ft.FontWeight.W_800, color=TEXT)
        self.month_sub = ft.Text("", size=11, color=MUTED)
        self.prev_btn = ft.IconButton(
            icon=ft.Icons.CHEVRON_LEFT, icon_size=19, icon_color=TEXT,
            tooltip="Предыдущий месяц", on_click=self.prev_month,
            width=36, height=36)
        self.next_btn = ft.IconButton(
            icon=ft.Icons.CHEVRON_RIGHT, icon_size=19, icon_color=TEXT,
            tooltip="Следующий месяц", on_click=self.next_month,
            width=36, height=36)
        self.today_btn = ft.TextButton(
            content=ft.Text("Сегодня", size=11, weight=ft.FontWeight.W_600),
            on_click=self.go_today,
            style=ft.ButtonStyle(color=MUTED))

        month_bar = ft.Container(
            padding=ft.Padding.only(left=18, right=12, top=4, bottom=8),
            content=ft.Row(spacing=6, controls=[
                ft.Column(expand=True, spacing=0, controls=[
                    self.month_title, self.month_sub]),
                self.today_btn,
                ft.Container(
                    bgcolor=SURFACE, border=ft.Border.all(1, BORDER),
                    border_radius=12, padding=2,
                    content=ft.Row(spacing=0, controls=[self.prev_btn, self.next_btn]),
                ),
            ]),
        )

        self.filter_row = ft.Row(scroll=ft.ScrollMode.HIDDEN, spacing=8)
        filters = ft.Container(
            padding=ft.Padding.only(left=16, right=16, top=0, bottom=8),
            content=self.filter_row,
        )
        self.cal_list = ft.Column(
            expand=True, spacing=12, scroll=ft.ScrollMode.AUTO)
        self.cal_view = ft.Column(expand=True, spacing=0, controls=[
            month_bar, filters,
            ft.Container(
                expand=True,
                padding=ft.Padding.only(left=16, right=16, top=4, bottom=24),
                content=self.cal_list),
        ])

        # --- избранное ----------------------------------------------------
        self.fav_sub = ft.Text("", size=11, color=MUTED)
        self.fav_share_btn = ft.TextButton(
            icon=ft.Icons.IOS_SHARE,
            content=ft.Text("Поделиться .ics", size=11, weight=ft.FontWeight.W_600),
            on_click=self.share_favorites,
            style=ft.ButtonStyle(color=ACCENT))
        fav_header = ft.Container(
            padding=ft.Padding.only(left=18, right=14, top=4, bottom=10),
            content=ft.Row(controls=[
                ft.Column(expand=True, spacing=1, controls=[
                    ft.Text("Избранное", size=28, weight=ft.FontWeight.W_800, color=TEXT),
                    self.fav_sub,
                ]),
                self.fav_share_btn,
            ]),
        )
        self.fav_list = ft.Column(
            expand=True, spacing=10, scroll=ft.ScrollMode.AUTO)
        self.fav_view = ft.Column(expand=True, spacing=0, controls=[
            fav_header,
            ft.Container(
                expand=True,
                padding=ft.Padding.only(left=16, right=16, top=4, bottom=24),
                content=self.fav_list),
        ])

        # --- регламент ----------------------------------------------------
        self.rules_data = load_regulations()
        self.rule_items = {d["id"]: d for d in self.rules_data.get("disciplines", [])}
        self.current_rule = next(iter(self.rule_items), None)
        self.rule_chips = ft.Row(scroll=ft.ScrollMode.HIDDEN, spacing=8)
        rules_header = ft.Container(
            padding=ft.Padding.only(left=18, right=18, top=4, bottom=8),
            content=ft.Column(spacing=1, controls=[
                ft.Text("Регламент", size=28, weight=ft.FontWeight.W_800, color=TEXT),
                ft.Text("Коротко о правилах серий", size=11, color=MUTED),
            ]),
        )
        self.rules_list = ft.Column(
            expand=True, spacing=10, scroll=ft.ScrollMode.AUTO)
        self.rules_view = ft.Column(expand=True, spacing=0, controls=[
            rules_header,
            ft.Container(
                padding=ft.Padding.only(left=16, right=16, bottom=8),
                content=self.rule_chips),
            ft.Container(
                expand=True,
                padding=ft.Padding.only(left=16, right=16, top=4, bottom=24),
                content=self.rules_list),
        ])

        # --- прогноз на ближайшие этапы ----------------------------------
        self.forecast_list = ft.Column(
            expand=True, spacing=10, scroll=ft.ScrollMode.AUTO)
        forecast_header = ft.Container(
            padding=ft.Padding.only(left=18, right=18, top=4, bottom=8),
            content=ft.Column(spacing=1, controls=[
                ft.Row(spacing=8, controls=[
                    ft.Icon(ft.Icons.INSIGHTS, size=20, color=ACCENT),
                    ft.Text("Прогноз", size=28, weight=ft.FontWeight.W_800,
                            color=TEXT),
                ]),
                ft.Text(f"Гонки {FORECAST_WINDOW} · {FORECAST_UPDATED}",
                        size=11, color=MUTED),
            ]),
        )
        self.forecast_view = ft.Column(expand=True, spacing=0, controls=[
            forecast_header,
            ft.Container(
                expand=True,
                padding=ft.Padding.only(left=16, right=16, top=4, bottom=24),
                content=self.forecast_list),
        ])

        self.views = [self.cal_view, self.fav_view, self.rules_view,
                      self.forecast_view]
        self.content = ft.Container(expand=True, content=self.cal_view)

        self.nav = ft.NavigationBar(
            selected_index=0,
            bgcolor=SURFACE,
            indicator_color=_w(0.20, ACCENT),
            label_behavior=ft.NavigationBarLabelBehavior.ALWAYS_SHOW,
            elevation=0,
            destinations=self._nav_destinations(),
            on_change=self.on_nav_change,
        )
        self._update_nav()
        self.root = ft.Column(expand=True, spacing=0, controls=[
            header, self.content, self.nav])

    def _nav_destinations(self) -> list[ft.NavigationBarDestination]:
        badge = str(len(self.favorites)) if self.favorites else None
        return [
            ft.NavigationBarDestination(
                icon=ft.Icons.CALENDAR_MONTH, selected_icon=ft.Icons.CALENDAR_MONTH,
                label="Гонки"),
            ft.NavigationBarDestination(
                icon=ft.Icons.STAR_BORDER, selected_icon=ft.Icons.STAR,
                label="Избранное", badge=badge),
            ft.NavigationBarDestination(
                icon=ft.Icons.MENU_BOOK, selected_icon=ft.Icons.MENU_BOOK,
                label="Регламент"),
            ft.NavigationBarDestination(
                icon=ft.Icons.INSIGHTS, selected_icon=ft.Icons.INSIGHTS,
                label="Прогноз"),
        ]

    def _update_nav(self):
        self.nav.destinations = self._nav_destinations()
        self.nav.selected_index = self.tab

    # --------------------------------------------------------------- startup
    async def start(self):
        await self._load_prefs()
        self._render_all()
        self.page.update()
        self.busy = True
        self._set_loading(True, "Подключаюсь к открытым источникам…")
        years = [self.year]
        if self.month >= 10:  # в конце сезона сразу подтягиваем следующий год
            years.append(self.year + 1)
        try:
            await asyncio.gather(*(self._load_year(y) for y in years))
        finally:
            self.busy = False
            self.sync_time = datetime.now().astimezone()
            await self._sync_favorites()
            self._set_loading(False)
            self._render_all()
            self.page.update()
        self.page.run_task(self._countdown_loop)

    async def _load_year(self, year: int, force: bool = False):
        if not force and year in self.data:
            return
        self.data[year] = await load_year(year, force=force)

    async def _load_prefs(self):
        try:
            raw = await self.prefs.get("favorites")
        except Exception:
            raw = None
        if not isinstance(raw, list):
            return
        for item in raw:
            if not isinstance(item, str):
                continue
            try:
                race = Race.from_json(json.loads(item))
            except (ValueError, KeyError, TypeError):
                continue
            self.favorites[race.key] = race

    async def _save_favorites(self):
        payload = [json.dumps(r.to_json(), ensure_ascii=False)
                   for r in self.favorites.values()]
        try:
            await self.prefs.set("favorites", payload)
        except Exception:
            pass

    async def _sync_favorites(self):
        changed = False
        for races, _ in self.data.values():
            for race in races:
                old = self.favorites.get(race.key)
                if old is not None and old != race:
                    self.favorites[race.key] = race
                    changed = True
        if changed:
            await self._save_favorites()

    # ---------------------------------------------------------------- данные
    def _all_races(self) -> list[Race]:
        return [r for races, _ in self.data.values() for r in races]

    def _month_races(self) -> list[Race]:
        return [r for r in self.data.get(self.year, ([], []))[0]
                if in_month(r, self.year, self.month)]

    def _shown_races(self) -> list[Race]:
        return [r for r in self._month_races()
                if r.series not in self.hidden
                and (not self.favorites_only or r.key in self.favorites)]

    def _next_race(self) -> Race | None:
        now = datetime.now(timezone.utc)
        future = [r for r in self._all_races() if r.start >= now]
        return min(future, key=lambda r: r.start) if future else None

    def _errors(self) -> list[str]:
        return self.data.get(self.year, ([], []))[1]

    # ------------------------------------------------------------- действия
    async def prev_month(self, e=None):
        self.month -= 1
        if self.month == 0:
            self.year, self.month = self.year - 1, 12
        await self._change_month()

    async def next_month(self, e=None):
        self.month += 1
        if self.month == 13:
            self.year, self.month = self.year + 1, 1
        await self._change_month()

    async def _change_month(self):
        if self.year not in self.data:
            self._set_loading(True, f"Загружаю {self.year} год…")
            try:
                await self._load_year(self.year)
            finally:
                self.sync_time = datetime.now().astimezone()
                self._set_loading(False)
        self._render_calendar()
        self._update_nav()
        self.page.update()

    async def go_today(self, e=None):
        now = datetime.now().astimezone()
        self.year, self.month = now.year, now.month
        self.hidden.clear()
        self.favorites_only = False
        await self._change_month()

    def toggle_series(self, series: str):
        if series in self.hidden:
            self.hidden.discard(series)
        else:
            self.hidden.add(series)
        self._render_calendar()
        self.page.update()

    def reset_filters(self):
        self.hidden.clear()
        self.favorites_only = False
        self._render_calendar()
        self.page.update()

    def toggle_favorites_filter(self):
        self.favorites_only = not self.favorites_only
        self._render_calendar()
        self.page.update()

    async def toggle_favorite(self, race: Race):
        if race.key in self.favorites:
            del self.favorites[race.key]
        else:
            self.favorites[race.key] = race
        await self._save_favorites()
        self._render_calendar()
        self._render_favorites()
        self._update_nav()
        self.page.update()

    async def refresh(self, e=None):
        if self.busy:
            return
        self.busy = True
        self._set_loading(True, "Обновляю расписание…")
        years = sorted(self.data) or [self.year]
        try:
            results = await asyncio.gather(
                *(load_year(y, force=True) for y in years))
            for year, result in zip(years, results):
                self.data[year] = result
            self.sync_time = datetime.now().astimezone()
            await self._sync_favorites()
        except Exception as exc:
            self._toast(f"Не удалось обновить: {type(exc).__name__}")
        finally:
            self.busy = False
            self._set_loading(False)
            self._render_all()
            self.page.update()
        errors = [err for year in years for err in self.data.get(year, ([], []))[1]]
        if errors:
            self._toast("Часть источников недоступна — показаны сохранённые данные")
        else:
            self._toast("Расписание обновлено")

    # ----------------------------------------------------------- навигация
    def on_nav_change(self, e):
        self._go_tab(int(e.control.selected_index))

    def _go_tab(self, index: int):
        self.tab = max(0, min(index, 3))
        self.nav.selected_index = self.tab
        self.content.content = self.views[self.tab]
        self._update_header_actions()
        if self.tab == 0:
            self._render_calendar()
        elif self.tab == 1:
            self._render_favorites()
        elif self.tab == 2:
            self._render_rules()
        else:
            self._render_forecast()
        self.page.update()

    def _update_header_actions(self):
        self.share_btn.visible = self.tab in (0, 1)
        self.share_btn.tooltip = ("Поделиться избранным (.ics)" if self.tab == 1
                                  else "Поделиться месяцем (.ics)")

    def _set_loading(self, visible: bool, text: str = ""):
        self.loading.visible = visible
        self.refresh_btn.disabled = visible
        self.prev_btn.disabled = visible
        self.next_btn.disabled = visible
        if text:
            self.loading_text = text
        if visible:
            self.sync_text.value = self.loading_text or "Обновляю…"
        elif self.sync_time:
            self.sync_text.value = (f"{len(SOURCE_NAMES)} источников · "
                                    f"{self.sync_time:%H:%M}")
        else:
            self.sync_text.value = f"{len(SOURCE_NAMES)} источников · онлайн"
        try:
            self.page.update()
        except Exception:
            pass

    # ------------------------------------------------------------- отрисовка
    def _render_all(self):
        self._render_calendar()
        self._render_favorites()
        self._render_rules()
        self._render_forecast()
        self._update_nav()
        self._update_header_actions()

    def _render_calendar(self):
        races, _ = self.data.get(self.year, ([], []))
        month_races = self._month_races()
        shown = self._shown_races()
        self.month_title.value = MONTHS[self.month - 1]
        self.month_sub.value = f"{self.year} · {plural_races(len(month_races))}"
        self.filter_row.controls = self._filters(races)

        self.hero_target = self._next_race()
        items: list[ft.Control] = []
        errors = self._errors()
        if errors:
            items.append(self._notice(errors))
        items.append(self._hero())
        items.append(self._section_label(
            "ИЗБРАННОЕ В МЕСЯЦЕ" if self.favorites_only else "ГОНКИ МЕСЯЦА",
            len(shown)))
        if shown:
            items.extend(self._race_card(r) for r in shown)
        else:
            items.append(self._empty_month(month_races))
        items.append(self._sources_footer())
        self.cal_list.controls = items
        self._update_header_actions()

    def _render_favorites(self):
        items = sorted(self.favorites.values(), key=lambda r: r.start)
        now = datetime.now(timezone.utc)
        upcoming = [r for r in items if r.finish >= now]
        past = [r for r in items if r.finish < now]
        past.sort(key=lambda r: r.start, reverse=True)
        self.fav_sub.value = (f"{plural_races(len(items))} · сохраняются на устройстве"
                              if items else "Звёздочка на карточке гонки — и она здесь")
        self.fav_share_btn.visible = bool(items)

        controls: list[ft.Control] = []
        if not items:
            controls.append(self._empty_state(
                ft.Icons.STAR_BORDER, "Пока пусто",
                "Отмечайте гонки звёздочкой — они сохранятся на телефоне "
                "и не потеряются после перезапуска.",
                "Открыть календарь", lambda e: self._go_tab(0)))
        else:
            if upcoming:
                controls.append(self._section_label("БЛИЖАЙШИЕ", len(upcoming)))
                controls.extend(self._race_card(r) for r in upcoming)
            if past:
                controls.append(self._section_label("ПРОШЕДШИЕ", len(past)))
                controls.extend(self._race_card(r) for r in past)
        self.fav_list.controls = controls
        self._update_nav()

    def _render_rules(self):
        self.rule_chips.controls = [
            self._pill(
                d["title"], d["id"] == self.current_rule,
                lambda e, i=d["id"]: self.select_rule(i),
                accent=color_for(d["series"]))
            for d in self.rule_items.values()
        ]
        d = self.rule_items.get(self.current_rule)
        if d is None:
            self.rules_list.controls = [self._empty_state(
                ft.Icons.MENU_BOOK, "Регламент недоступен",
                "Не удалось прочитать data/regulations.json.", None, None)]
            return
        color = color_for(d["series"])
        controls: list[ft.Control] = [
            ft.Container(
                padding=ft.Padding.symmetric(horizontal=2, vertical=2),
                content=ft.Text(d.get("tagline", ""), size=12, color=MUTED)),
        ]
        for index, section in enumerate(d.get("sections", []), start=1):
            controls.append(self._rule_section(index, section, color))
        if d.get("links"):
            controls.append(self._rule_links(d["links"]))
        controls.append(ft.Text(
            f'{self.rules_data.get("disclaimer", "")} '
            f'Обновлено: {self.rules_data.get("updated", "")}.',
            size=10, color=DIM))
        self.rules_list.controls = controls

    def select_rule(self, discipline_id: str):
        self.current_rule = discipline_id
        self._render_rules()
        self.page.update()

    # --------------------------------------------------------------- прогноз
    def _render_forecast(self):
        controls: list[ft.Control] = [
            self._forecast_card(item) for item in FORECASTS
        ]
        controls.append(ft.Container(
            padding=ft.Padding.symmetric(horizontal=2, vertical=2),
            content=ft.Text(FORECAST_DISCLAIMER, size=9.5, color=DIM),
        ))
        controls.append(ft.Container(
            bgcolor=SURFACE, border=ft.Border.all(1, BORDER),
            border_radius=18, padding=13,
            content=ft.Column(spacing=4, controls=[
                ft.Text("На чём основан прогноз", size=11,
                        weight=ft.FontWeight.W_600, color=MUTED),
                ft.Text(
                    "Календарь и составы F1 2027, календарь WEC 2027, "
                    "омологации GT3 и изменения регламента. "
                    "Точные BoP и финальные составы появятся ближе к этапам.",
                    size=9.5, color=DIM),
            ]),
        ))
        self.forecast_list.controls = controls

    def _forecast_card(self, item: dict) -> ft.Control:
        d = item["date"]
        color = color_for(item["series"])
        confidence = item["confidence"]
        conf_color = GREEN if confidence == "средняя" else AMBER
        return ft.Container(
            bgcolor=SURFACE, border=ft.Border.all(1, BORDER),
            border_radius=18, padding=14,
            content=ft.Column(spacing=9, controls=[
                ft.Row(spacing=12,
                       vertical_alignment=ft.CrossAxisAlignment.START,
                       controls=[
                    ft.Column(width=42, spacing=0,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                              controls=[
                        ft.Text(str(d.day), size=22,
                                weight=ft.FontWeight.W_800, color=TEXT),
                        ft.Text(MONTHS_SHORT[d.month - 1], size=9, color=MUTED),
                        ft.Text(WEEKDAYS[d.weekday()], size=9, color=DIM),
                    ]),
                    ft.Container(width=3, height=56, bgcolor=color,
                                 border_radius=3),
                    ft.Column(expand=True, spacing=5, controls=[
                        ft.Row(spacing=6, controls=[
                            self._badge(item["series"], color),
                            ft.Container(
                                bgcolor=_w(0.14, ACCENT), border_radius=6,
                                padding=ft.Padding.symmetric(
                                    horizontal=6, vertical=2),
                                content=ft.Text(
                                    "ПРОГНОЗ", size=8.5,
                                    weight=ft.FontWeight.W_700, color=ACCENT)),
                        ]),
                        ft.Text(item["name"], size=13.5,
                                weight=ft.FontWeight.W_700, color=TEXT,
                                max_lines=2),
                        ft.Row(spacing=4, controls=[
                            ft.Icon(ft.Icons.PLACE, size=11, color=MUTED),
                            ft.Text(item["circuit"], size=10, color=MUTED,
                                    max_lines=1, expand=True),
                        ]),
                    ]),
                ]),
                ft.Container(
                    bgcolor=SURFACE_2, border_radius=12, padding=10,
                    content=ft.Column(spacing=6, controls=[
                        ft.Row(spacing=6, controls=[
                            ft.Icon(ft.Icons.TRENDING_UP, size=13, color=AMBER),
                            ft.Text("Фаворит", size=9, color=MUTED),
                            ft.Text(item["favorite"], size=10.5,
                                    weight=ft.FontWeight.W_700,
                                    color=TEXT, expand=True),
                        ]),
                        ft.Text(item["intrigue"], size=10.5, color=MUTED),
                        ft.Container(
                            bgcolor=_w(0.15, conf_color), border_radius=99,
                            padding=ft.Padding.symmetric(
                                horizontal=8, vertical=3),
                            content=ft.Text(
                                f"Уверенность: {confidence}", size=9,
                                weight=ft.FontWeight.W_600, color=conf_color)),
                    ]),
                ),
            ]),
        )

    # --------------------------------------------------------------- элементы
    def _pill(self, label: str, selected: bool, on_click, accent: str = ACCENT):
        return ft.Container(
            bgcolor=accent if selected else SURFACE,
            border=ft.Border.all(1, accent if selected else BORDER),
            border_radius=99,
            padding=ft.Padding.symmetric(horizontal=13, vertical=8),
            on_click=on_click,
            content=ft.Text(
                label, size=10.5, weight=ft.FontWeight.W_600,
                color="#0A0C0B" if selected else TEXT),
        )

    def _filters(self, races: list[Race]) -> list[ft.Control]:
        series = sorted({r.series for r in races})
        controls: list[ft.Control] = [
            self._pill(
                "Все", not self.hidden and not self.favorites_only,
                lambda e: self.reset_filters()),
            self._pill(
                "★ Избранное", self.favorites_only,
                lambda e: self.toggle_favorites_filter(), accent=AMBER),
        ]
        for s in series:
            controls.append(self._pill(
                s, s not in self.hidden and not self.favorites_only,
                lambda e, name=s: self.toggle_series(name),
                accent=color_for(s)))
        return controls

    def _badge(self, text: str, color: str) -> ft.Container:
        return ft.Container(
            padding=ft.Padding.symmetric(horizontal=7, vertical=2),
            border_radius=6,
            bgcolor=_w(0.14, color),
            content=ft.Text(text, size=9, weight=ft.FontWeight.W_700, color=color),
        )

    def _section_label(self, text: str, count: int) -> ft.Control:
        return ft.Row(controls=[
            ft.Text(text, size=10, weight=ft.FontWeight.W_700, color=MUTED),
            ft.Container(expand=True),
            ft.Text(str(count), size=10, color=DIM),
        ])

    def _hero(self) -> ft.Control:
        race = self.hero_target
        if race is None:
            return self._hero_empty()
        gradient_colors = gradient_for(race.series)
        color = gradient_colors[0]
        star = race.key in self.favorites
        parts = countdown_parts(race.start)
        boxes: list[ft.Control] = []
        for label, value, caption in zip(
                self.cd_labels, parts, ["ДН", "ЧАС", "МИН", "СЕК"]):
            label.value = value
            boxes.append(ft.Container(
                expand=True, bgcolor=_w(0.17, ft.Colors.BLACK),
                border_radius=12,
                padding=ft.Padding.symmetric(horizontal=6, vertical=7),
                content=ft.Column(spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                  controls=[
                                      label,
                                      ft.Text(caption, size=8, color=_w(0.65, ft.Colors.WHITE)),
                                  ]),
            ))

        place = race.circuit
        country = f"{flag(race.country)} {race.country}".strip()

        async def on_star(e):
            await self.toggle_favorite(race)

        return ft.Container(
            border_radius=24,
            padding=18,
            gradient=ft.LinearGradient(
                colors=list(gradient_colors),
                begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT),
            shadow=ft.BoxShadow(
                blur_radius=26, color=_w(0.28, color),
                offset=ft.Offset(x=0, y=10)),
            content=ft.Column(spacing=9, controls=[
                ft.Row(controls=[
                    ft.Text("СЛЕДУЮЩАЯ ГОНКА", size=9, weight=ft.FontWeight.W_800,
                            color=_w(0.8, ft.Colors.WHITE)),
                    ft.Container(expand=True),
                    ft.Container(
                        bgcolor=_w(0.18, ft.Colors.WHITE), border_radius=99,
                        content=ft.IconButton(
                            icon=ft.Icons.STAR if star else ft.Icons.STAR_BORDER,
                            icon_color=ft.Colors.WHITE, icon_size=19,
                            tooltip="Убрать из избранного" if star else "В избранное",
                            on_click=on_star),
                    ),
                ]),
                ft.Text(race.name, size=21, weight=ft.FontWeight.W_800,
                        color=ft.Colors.WHITE, max_lines=2),
                ft.Row(wrap=True, spacing=8, run_spacing=6, controls=[
                    ft.Container(
                        bgcolor=_w(0.16, ft.Colors.WHITE), border_radius=8,
                        padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                        content=ft.Text(when(race), size=10,
                                        color=_w(0.92, ft.Colors.WHITE))),
                    ft.Container(
                        bgcolor=_w(0.16, ft.Colors.WHITE), border_radius=8,
                        padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                        content=ft.Text(race.series, size=10,
                                        weight=ft.FontWeight.W_600,
                                        color=_w(0.92, ft.Colors.WHITE))),
                ]),
                ft.Text(place or "Место уточняется", size=10.5,
                        color=_w(0.72, ft.Colors.WHITE), max_lines=1),
                ft.Text(country, size=10, color=_w(0.72, ft.Colors.WHITE),
                        visible=bool(country)),
                ft.Container(height=2),
                ft.Text("ДО СТАРТА", size=8, weight=ft.FontWeight.W_700,
                        color=_w(0.6, ft.Colors.WHITE)),
                ft.Row(spacing=7, controls=boxes),
            ]),
        )

    def _hero_empty(self) -> ft.Control:
        loaded = bool(self.data)
        title = "Межсезонье" if loaded else "Загружаю календарь"
        text = ("Следующая гонка появится здесь, как только организаторы "
                "опубликуют новые даты. Расписание обновляется из открытых источников."
                if loaded else
                "Подключаюсь к F1, WEC, IMSA и GT World Challenge.")
        return ft.Container(
            border_radius=24, padding=18,
            bgcolor=SURFACE,
            border=ft.Border.all(1, BORDER),
            content=ft.Column(spacing=7, controls=[
                ft.Row(controls=[
                    ft.Icon(ft.Icons.TIMER, size=16, color=AMBER),
                    ft.Text("СЛЕДУЮЩАЯ ГОНКА", size=9,
                            weight=ft.FontWeight.W_800, color=MUTED),
                ]),
                ft.Text(title, size=20, weight=ft.FontWeight.W_800, color=TEXT),
                ft.Text(text, size=11, color=MUTED),
                ft.TextButton(
                    icon=ft.Icons.REFRESH,
                    content=ft.Text("Проверить обновления", size=11),
                    on_click=self.refresh,
                    style=ft.ButtonStyle(color=ACCENT)),
            ]),
        )

    def _race_card(self, race: Race) -> ft.Control:
        color = color_for(race.series)
        day, month, weekday = date_block(race)
        favorite = race.key in self.favorites
        rel = relative_label(race)
        finished = is_finished(race)
        place = race.circuit or race.country or "Место уточняется"

        async def on_star(e, r=race):
            await self.toggle_favorite(r)

        def on_open(e, r=race):
            self._open_race(r)

        return ft.Container(
            bgcolor=SURFACE,
            border=ft.Border.all(1, _w(0.45, AMBER) if favorite else BORDER),
            border_radius=18,
            padding=ft.Padding.symmetric(horizontal=13, vertical=12),
            opacity=0.45 if finished else 1,
            on_click=on_open,
            content=ft.Row(spacing=12, vertical_alignment=ft.CrossAxisAlignment.START,
                           controls=[
                               ft.Column(width=42, spacing=0,
                                         horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                         controls=[
                                             ft.Text(str(day), size=22,
                                                     weight=ft.FontWeight.W_800, color=TEXT),
                                             ft.Text(month, size=9, color=MUTED),
                                             ft.Text(weekday, size=9, color=DIM),
                                         ]),
                               ft.Container(width=3, height=54, bgcolor=color,
                                            border_radius=3),
                               ft.Column(expand=True, spacing=4, controls=[
                                   ft.Row(spacing=6, controls=[
                                       self._badge(race.series, color),
                                       ft.Container(
                                           bgcolor=_w(0.13, AMBER), border_radius=6,
                                           padding=ft.Padding.symmetric(
                                               horizontal=6, vertical=2),
                                           visible=bool(rel),
                                           content=ft.Text(rel, size=8.5,
                                                           weight=ft.FontWeight.W_600,
                                                           color=AMBER)),
                                   ]),
                                   ft.Text(race.name, size=13.5,
                                           weight=ft.FontWeight.W_600, color=TEXT,
                                           max_lines=2),
                                   ft.Row(spacing=4, controls=[
                                       ft.Icon(ft.Icons.PLACE, size=11, color=MUTED),
                                       ft.Text(place, size=10, color=MUTED,
                                               max_lines=1, expand=True),
                                   ]),
                                   ft.Text(when(race), size=10, color=DIM),
                               ]),
                               ft.IconButton(
                                   icon=ft.Icons.STAR if favorite else ft.Icons.STAR_BORDER,
                                   icon_color=AMBER if favorite else _w(0.55, MUTED),
                                   icon_size=19,
                                   tooltip="Убрать из избранного" if favorite else "В избранное",
                                   on_click=on_star),
                           ]),
        )

    def _notice(self, errors: list[str]) -> ft.Control:
        return ft.Container(
            bgcolor="#221A15", border=ft.Border.all(1, "#5A3C2E"),
            border_radius=16, padding=12,
            content=ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.START,
                           controls=[
                               ft.Icon(ft.Icons.WARNING_AMBER, size=17, color=AMBER),
                               ft.Column(expand=True, spacing=3, controls=[
                                   ft.Text("Не все источники обновились", size=11,
                                           weight=ft.FontWeight.W_600, color=AMBER),
                                   ft.Text("\n".join(errors), size=9, color=_w(0.8, TEXT),
                                           max_lines=4),
                               ]),
                               ft.IconButton(icon=ft.Icons.REFRESH, icon_size=17,
                                             icon_color=AMBER, tooltip="Повторить",
                                             on_click=self.refresh),
                           ]),
        )

    def _empty_month(self, month_races: list[Race]) -> ft.Control:
        if month_races and self.favorites_only:
            title = "В избранном пока пусто"
            text = "Отметьте гонку звёздочкой — и она появится здесь."
            action_label, action = "Показать все гонки", lambda e: self.reset_filters()
        elif month_races:
            title = "Серии скрыты фильтрами"
            text = "Включите нужные серии выше или сбросьте фильтры."
            action_label, action = "Сбросить фильтры", lambda e: self.reset_filters()
        else:
            title = "В этом месяце гонок нет"
            text = "Загляните в соседний месяц — календарь обновляется онлайн."
            action_label, action = "Следующий месяц", self.next_month
        return self._empty_state(
            ft.Icons.EVENT_BUSY, title, text, action_label, action)

    def _empty_state(self, icon, title: str, text: str,
                     action_label: str | None, action) -> ft.Control:
        controls: list[ft.Control] = [
            ft.Container(
                width=54, height=54, border_radius=16, bgcolor=SURFACE_2,
                alignment=ft.Alignment.CENTER,
                content=ft.Icon(icon, size=26, color=MUTED)),
            ft.Text(title, size=16, weight=ft.FontWeight.W_700, color=TEXT,
                    text_align=ft.TextAlign.CENTER),
            ft.Text(text, size=11, color=MUTED, text_align=ft.TextAlign.CENTER),
        ]
        if action_label and action:
            controls.append(ft.TextButton(
                content=ft.Text(action_label, size=11),
                on_click=action, style=ft.ButtonStyle(color=ACCENT)))
        return ft.Container(
            bgcolor=SURFACE, border=ft.Border.all(1, BORDER),
            border_radius=18,
            padding=ft.Padding.symmetric(horizontal=24, vertical=26),
            content=ft.Column(horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                              spacing=7, controls=controls),
        )

    def _sources_footer(self) -> ft.Control:
        updated = (f"Обновлено {self.sync_time:%H:%M} · кэш 12 ч"
                   if self.sync_time else "Кэш 12 ч · обновление при запуске")
        updated = f"Версия {VERSION} · {updated}"
        return ft.Container(
            padding=ft.Padding.only(top=6, bottom=8),
            content=ft.Column(spacing=3, controls=[
                ft.Row(spacing=6, controls=[
                    ft.Container(width=5, height=5, border_radius=99, bgcolor=GREEN),
                    ft.Text("Данные из открытых источников", size=9, color=MUTED),
                ]),
                ft.Text(" · ".join(SOURCE_NAMES), size=8.5, color=DIM),
                ft.Text(updated, size=8.5, color=DIM),
            ]),
        )

    # --------------------------------------------------------------- регламент
    def _rule_section(self, index: int, section: dict, color: str) -> ft.Control:
        rows = [
            ft.Row(spacing=8, vertical_alignment=ft.CrossAxisAlignment.START,
                   controls=[
                       ft.Text("•", size=12, color=color),
                       ft.Text(item, size=11, color=TEXT, expand=True),
                   ])
            for item in section.get("items", [])
        ]
        return ft.Container(
            bgcolor=SURFACE, border=ft.Border.all(1, BORDER),
            border_radius=18, padding=15,
            content=ft.Column(spacing=8, controls=[
                ft.Row(spacing=8, controls=[
                    ft.Container(
                        width=25, height=25, border_radius=8,
                        bgcolor=_w(0.14, color), alignment=ft.Alignment.CENTER,
                        content=ft.Text(f"{index:02d}", size=8.5,
                                        weight=ft.FontWeight.W_800, color=color)),
                    ft.Text(section.get("title", ""), size=12.5,
                            weight=ft.FontWeight.W_700, color=TEXT, expand=True),
                ]),
                *rows,
            ]),
        )

    def _rule_links(self, links: list[dict]) -> ft.Control:
        def button(link: dict) -> ft.Control:
            async def open_link(e, url=link["url"]):
                try:
                    await self.launcher.launch_url(url)
                except Exception as exc:
                    self._toast(f"Не удалось открыть ссылку: {type(exc).__name__}")

            return ft.TextButton(
                content=ft.Text(link["title"], size=11),
                icon=ft.Icons.OPEN_IN_NEW, icon_color=ACCENT,
                on_click=open_link, style=ft.ButtonStyle(color=TEXT))

        return ft.Container(
            bgcolor=SURFACE, border=ft.Border.all(1, BORDER),
            border_radius=18, padding=13,
            content=ft.Column(spacing=2, controls=[
                ft.Text("Официальные документы", size=11,
                        weight=ft.FontWeight.W_600, color=MUTED),
                *[button(link) for link in links],
            ]),
        )

    # ------------------------------------------------------------- гонка/шэринг
    def _open_race(self, race: Race):
        color = color_for(race.series)
        country = f"{flag(race.country)} {race.country}".strip()

        async def add_to_calendar(e):
            self.page.pop_dialog()
            await self._share_races(
                [race], f"race-{race.key}.ics", race.name)

        async def share_text(e):
            self.page.pop_dialog()
            text = (f"{race.series} · {race.name}\n{full_when(race)}\n"
                    f"{race.circuit or ''}\n\nКалендарь гонок")
            try:
                await self.share.share_text(
                    text.strip(), title="Поделиться гонкой")
            except Exception as exc:
                self._toast(f"Не удалось поделиться: {type(exc).__name__}")

        sheet = ft.BottomSheet(
            bgcolor=SURFACE,
            show_drag_handle=True,
            dismissible=True,
            content=ft.Container(
                padding=ft.Padding.only(left=20, right=20, top=2, bottom=24),
                content=ft.Column(tight=True, spacing=11, controls=[
                    self._badge(race.series, color),
                    ft.Text(race.name, size=21, weight=ft.FontWeight.W_800, color=TEXT),
                    self._detail_row(ft.Icons.CALENDAR_MONTH, full_when(race)),
                    self._detail_row(ft.Icons.PLACE, race.circuit or "Место уточняется"),
                    self._detail_row(ft.Icons.FLAG, country, visible=bool(country)),
                    ft.Container(height=2),
                    ft.Row(spacing=8, controls=[
                        ft.FilledButton(
                            content=ft.Text("В календарь", size=11),
                            icon=ft.Icons.EVENT,
                            on_click=add_to_calendar,
                            style=ft.ButtonStyle(bgcolor=ACCENT, color="#0A0C0B")),
                        ft.OutlinedButton(
                            content=ft.Text("Поделиться", size=11),
                            icon=ft.Icons.SHARE,
                            on_click=share_text),
                    ]),
                    ft.TextButton(
                        content=ft.Text("Закрыть", size=11, color=MUTED),
                        on_click=lambda e: self.page.pop_dialog()),
                ]),
            ),
        )
        self.page.show_dialog(sheet)

    def _detail_row(self, icon, text: str, visible: bool = True) -> ft.Control:
        return ft.Row(spacing=8, visible=visible, controls=[
            ft.Icon(icon, size=15, color=MUTED),
            ft.Text(text, size=11, color=TEXT, expand=True),
        ])

    async def share_current(self, e=None):
        if self.tab == 1:
            await self.share_favorites()
            return
        races = self._month_races()
        if not races:
            self._toast("В этом месяце нет гонок для экспорта")
            return
        title = f"Календарь гонок · {MONTHS[self.month - 1]} {self.year}"
        await self._share_races(
            races, f"race-calendar-{self.year}-{self.month:02d}.ics", title)

    async def share_favorites(self, e=None):
        races = sorted(self.favorites.values(), key=lambda r: r.start)
        if not races:
            self._toast("В избранном пока нет гонок")
            return
        await self._share_races(
            races, "race-calendar-favorites.ics", "Избранные гонки")

    async def _share_races(self, races: list[Race], filename: str, title: str):
        try:
            result = await share_ics(self.share, self.paths, races, filename, title)
        except Exception as exc:
            self._toast(f"Не удалось поделиться: {type(exc).__name__}")
            return
        if result.status == ft.ShareResultStatus.UNAVAILABLE:
            self._toast("На устройстве нет приложения для отправки файлов")

    def _toast(self, message: str):
        self.page.show_dialog(ft.SnackBar(
            content=ft.Text(message, size=11, color=TEXT),
            bgcolor=SURFACE_3,
            behavior=ft.SnackBarBehavior.FLOATING,
            duration=2200,
            shape=ft.RoundedRectangleBorder(radius=12),
        ))

    # --------------------------------------------------------------- таймер
    async def _countdown_loop(self):
        while True:
            await asyncio.sleep(1)
            race = self.hero_target
            if race is None or not self.cd_labels or self.tab != 0:
                continue
            parts = countdown_parts(race.start)
            for label, value in zip(self.cd_labels, parts):
                if label.value != value:
                    label.value = value
                    try:
                        label.update()
                    except Exception:
                        pass


async def main(page: ft.Page):
    page.title = "Календарь гонок"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = BG
    page.padding = 0
    theme = build_theme()
    page.theme = theme
    page.dark_theme = theme

    prefs = ft.SharedPreferences()
    share = ft.Share()
    paths = ft.StoragePaths()
    launcher = ft.UrlLauncher()
    app = RaceCalendarApp(page, prefs, share, paths, launcher)

    page.add(ft.Container(
        expand=True, bgcolor=BG,
        content=ft.SafeArea(expand=True, content=app.root)))
    await app.start()


if __name__ == "__main__":
    ft.run(main)
