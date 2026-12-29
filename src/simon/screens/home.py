import math

import flet as ft

from simon.app_state import AppState
from simon.choice_games import CHOICE_GAMES, ChoiceGame
from simon.ui_helpers import (
    ACCENT,
    COMPACT_HEIGHT,
    GAME_THEMES,
    TEXT_SECONDARY,
    chip_button,
    keep_fitted,
    rtl_text,
    soft_shadow,
)
from simon.word_levels import LABELS as LEVEL_LABELS
from simon.word_levels import LEVELS

SOURCE_URL = "https://github.com/TomerShimshi/hebrew-brain-training"
DOT_FILLED = ACCENT
DOT_EMPTY = "#E3E7F0"


NOT_PLAYED = "עדיין לא שיחקת"
TILE_WIDTH = 159
TILE_SPACING = 12  # two tiles and the gap between them fill the 330px column
TILE_MAX_HEIGHT = 150
WIDE_SCREEN = 700  # from here (a tablet, a computer) the word games go 3 to a row
AROUND_TILES = 370  # height of everything but the tiles, in the public app
AROUND_TILES_COMPACT = 316


def _last_time(last: dict | None, text) -> str:
    return NOT_PLAYED if last is None else text(last)


def _simon_caption(state: AppState) -> str:
    return _last_time(state.progress.last_session(), lambda last: f"רצף {last['best_length']}")


def _memory_caption(state: AppState) -> str:
    return _last_time(state.memory_progress.last_session(), lambda last: f"{last['moves']} צעדים")


def _subword_caption(state: AppState) -> str:
    return _last_time(state.subword_progress.last_session(), lambda last: f"{last['words_found_count']} מילים")


def _scramble_caption(state: AppState) -> str:
    return _last_time(state.scramble_progress.last_session(), lambda last: f"{last['words_solved_count']} מילים")


def _change_word_caption(state: AppState) -> str:
    return _last_time(state.change_word_progress.last_session(), lambda last: f"{last['changes_solved']} מילים")


def _choice_caption(game: ChoiceGame):
    def caption(state: AppState) -> str:
        return _last_time(
            state.choice_progress[game.key].last_session(),
            lambda last: f"{last['first_try_correct']} מתוך {last['answered']}",
        )

    return caption


def _game_tile(game_key: str, theme_key: str, title: str, caption: str | None, on_click) -> ft.Container:
    """A square-ish tile: the game's icon in a round bubble, its name, and
    (family app only) a short line about last time. The whole tile is the
    button."""
    theme = GAME_THEMES[theme_key]
    icon_bubble = ft.Container(
        content=rtl_text(theme["icon"], size=32),
        width=60,
        height=60,
        border_radius=30,
        bgcolor=theme["light"],
        alignment=ft.Alignment(0, 0),
    )
    caption_line = ft.Text(
        caption,
        rtl=True,
        size=13,
        color=theme["accent"],
        text_align=ft.TextAlign.CENTER,
        data=f"caption:{game_key}",
    )
    return ft.Container(
        content=ft.Column(
            [icon_bubble, rtl_text(title, size=19, weight=ft.FontWeight.BOLD), *([caption_line] if caption else [])],
            spacing=6,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
        ),
        bgcolor="#FFFFFF",
        border=ft.Border.all(2, theme["light"]),
        border_radius=20,
        padding=ft.Padding(6, 4, 6, 4),
        width=TILE_WIDTH,
        height=TILE_MAX_HEIGHT,
        shadow=soft_shadow(),
        on_click=on_click,
        ink=True,
        data=f"game:{game_key}",
    )


def _tile_grid(tiles: list[ft.Container], columns: int) -> list[ft.Row]:
    return [
        ft.Row(tiles[i : i + columns], spacing=TILE_SPACING, alignment=ft.MainAxisAlignment.CENTER, data="tile-row")
        for i in range(0, len(tiles), columns)
    ]


def _fit_tile(tile: ft.Container, height: float) -> None:
    """Resizes a tile and, when it's low, its icon and text with it."""
    low = height < 125
    tile.height = height
    bubble, title = tile.content.controls[:2]
    bubble.width = bubble.height = (34 if height < 78 else 40) if low else 60
    bubble.content.size = (18 if height < 78 else 21) if low else 32
    title.size = 17 if low else 19
    tile.content.spacing = 2 if low else 6


def _section(key: str, title: str, *above_tiles: ft.Control) -> ft.Container:
    """A titled group of games; the tiles are added by build_home_view's fit()."""
    return ft.Container(
        content=ft.Column(
            [rtl_text(title, size=21, weight=ft.FontWeight.BOLD), *above_tiles],
            spacing=TILE_SPACING,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        data=f"section:{key}",
    )


def _week_dots(state: AppState) -> ft.Row:
    days = state.engagement.last_n_days(7)
    return ft.Row(
        [
            ft.Container(
                width=16,
                height=16,
                border_radius=8,
                bgcolor=DOT_FILLED if visited else DOT_EMPTY,
            )
            for _day, visited in days
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        spacing=8,
    )


def _engagement_banner(state: AppState) -> ft.Container:
    total_days = state.engagement.total_days_played()
    streak = state.engagement.current_streak()

    if streak >= 2:
        headline = f"\U0001f525 {streak} ימים ברצף!"
    elif total_days <= 1:
        headline = "ברוכים הבאים!"
    else:
        headline = "כיף לראות אותך היום!"

    return ft.Container(
        content=ft.Column(
            [
                rtl_text(headline, size=20, weight=ft.FontWeight.BOLD, color=ACCENT),
                ft.Container(height=8),
                _week_dots(state),
                ft.Container(height=4),
                rtl_text(f"סה״כ ימי תרגול: {total_days}", size=13, color=TEXT_SECONDARY),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=0,
        ),
        bgcolor="#FFFFFF",
        border_radius=20,
        padding=14,
        width=330,
        shadow=soft_shadow(),
    )


def _level_switch(page: ft.Page, state: AppState) -> ft.Row:
    """"רמת המילים: רגיל | מתקדם" -- the word level for the word games,
    remembered per profile. The selected level is filled in."""
    pills: dict[str, ft.Container] = {}

    def paint() -> None:
        for level, pill in pills.items():
            selected = level == state.word_level
            pill.bgcolor = ACCENT if selected else ft.Colors.with_opacity(0.10, ACCENT)
            pill.content.color = "#FFFFFF" if selected else ACCENT

    def pill(level: str) -> ft.Container:
        async def on_click(_: ft.ControlEvent) -> None:
            state.settings.word_level = level
            paint()
            page.update()

        pills[level] = ft.Container(
            content=rtl_text(LEVEL_LABELS[level], size=16, weight=ft.FontWeight.W_600),
            border_radius=20,
            padding=ft.Padding(18, 8, 18, 8),
            on_click=on_click,
            ink=True,
        )
        return pills[level]

    row = ft.Row(
        [rtl_text("רמת המילים:", size=15, color=TEXT_SECONDARY), *[pill(level) for level in LEVELS]],
        alignment=ft.MainAxisAlignment.CENTER,
        spacing=8,
        data="level-switch",
    )
    paint()
    return row


def build_home_view(page: ft.Page, state: AppState) -> ft.View:
    async def start_simon(_: ft.ControlEvent) -> None:
        state.session = None  # let /simon build a fresh session starting at length 1
        await page.push_route("/simon")

    async def start_memory(_: ft.ControlEvent) -> None:
        state.memory_session = None  # let /memory build a fresh grid
        await page.push_route("/memory")

    async def start_subword(_: ft.ControlEvent) -> None:
        state.subword_session = None  # let /subword build a fresh session
        await page.push_route("/subword")

    async def start_scramble(_: ft.ControlEvent) -> None:
        state.scramble_session = None  # /scramble opens on the category picker
        await page.push_route("/scramble")

    async def start_change_word(_: ft.ControlEvent) -> None:
        state.change_word_session = None  # let /change build a fresh session
        await page.push_route("/change")

    def start_choice(game: ChoiceGame):
        async def start(_: ft.ControlEvent) -> None:
            state.choice_sessions[game.key] = None  # let the game build a fresh session
            await page.push_route(game.route)

        return start

    async def go_progress(_: ft.ControlEvent) -> None:
        await page.push_route("/progress")

    def caption(last_time) -> str | None:
        # the public app keeps no history, so there's no "last time" to show
        return None if state.public else last_time(state)

    if state.public:
        top_card = rtl_text("ללא הרשמה · שום מידע אישי לא נשמר", size=14, color=TEXT_SECONDARY)
        footer: list[ft.Control] = []
    else:
        top_card = _engagement_banner(state)
        footer = [ft.Container(height=20), chip_button("\U0001f4ca ההתקדמות שלי", go_progress, ACCENT)]

    memory_tiles = [
        _game_tile("simon", "simon", "סיימון", caption(_simon_caption), start_simon),
        _game_tile("memory", "memory", "זיכרון קלפים", caption(_memory_caption), start_memory),
    ]
    word_tiles = [
        _game_tile("subword", "subword", "בניית מילים", caption(_subword_caption), start_subword),
        _game_tile("scramble", "scramble", "מילים מבולגנות", caption(_scramble_caption), start_scramble),
        _game_tile("change_word", "change_word", "שינוי מילים", caption(_change_word_caption), start_change_word),
        *[
            _game_tile(game.key, game.theme_key, game.title, caption(_choice_caption(game)), start_choice(game))
            for game in CHOICE_GAMES.values()
        ],
    ]
    memory_section = _section("memory", "\U0001f9e0 משחקי זיכרון")
    words_section = _section("words", "\U0001f524 משחקי מילים", _level_switch(page, state))
    title = rtl_text("משחקי אימון", size=34, weight=ft.FontWeight.BOLD)
    gaps = [ft.Container() for _ in range(4)]

    def fit(width: float, height: float) -> None:
        """Sizes the tiles so the public app's whole menu is in view. (The
        family app's has more on it, so on a phone it still scrolls.)"""
        columns = 3 if width >= WIDE_SCREEN else 2
        compact = height < COMPACT_HEIGHT
        spacing = 8 if compact else TILE_SPACING
        rows = 1 + math.ceil(len(word_tiles) / columns)
        around = AROUND_TILES_COMPACT if compact else AROUND_TILES
        lowest = 72 if state.public else 96  # room for the "last time" line
        tile_height = max(lowest, min(TILE_MAX_HEIGHT, (height - around) / rows - spacing))
        for tile in [*memory_tiles, *word_tiles]:
            _fit_tile(tile, tile_height)
        for section, tiles in ((memory_section, memory_tiles), (words_section, word_tiles)):
            section.content.spacing = spacing
            others = [c for c in section.content.controls if c.data != "tile-row"]
            section.content.controls = [*others, *_tile_grid(tiles, columns)]
        title.size = 28 if compact else 34
        for gap in gaps:
            gap.height = 6 if compact else 14

    keep_fitted(page, fit)

    return ft.View(
        route="/",
        controls=[
            ft.Column(
                [
                    ft.Text("Made by Tomer Shimshi", size=12, color=TEXT_SECONDARY),
                    title,
                    rtl_text("בחר משחק לתרגול", size=16, color=TEXT_SECONDARY),
                    gaps[0],
                    top_card,
                    gaps[1],
                    memory_section,
                    gaps[2],
                    words_section,
                    *footer,
                    gaps[3],
                    # The code is AGPL-3.0, which asks that users of the app
                    # (including over the web) can get its source -- hence
                    # the link. Some word-game clues are adapted from
                    # ויקימילון definitions (CC BY-SA), which needs credit.
                    rtl_text("קוד פתוח ברישיון AGPL-3.0:", size=11, color=TEXT_SECONDARY),
                    # the URL is left-to-right, on its own line so mixing it
                    # with Hebrew doesn't scramble the word order
                    ft.Text(
                        spans=[
                            ft.TextSpan(
                                SOURCE_URL.removeprefix("https://"),
                                url=SOURCE_URL,
                                style=ft.TextStyle(color=ACCENT, decoration=ft.TextDecoration.UNDERLINE),
                            )
                        ],
                        size=11,
                        rtl=False,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    rtl_text("חלק מההגדרות מבוססות על ויקימילון (CC BY-SA)", size=11, color=TEXT_SECONDARY),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=0,
                expand=True,
                scroll=ft.ScrollMode.AUTO,
            )
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        vertical_alignment=ft.MainAxisAlignment.CENTER,
    )
