from collections.abc import Callable

import flet as ft

BACKGROUND = "#F4F6FB"
TEXT_PRIMARY = "#1A1A1A"
TEXT_SECONDARY = "#5B6472"
ACCENT = ft.Colors.BLUE_600

# Each game gets its own identity (accent color + soft tint for
# backgrounds/chips + an emoji icon) so the games are instantly
# distinguishable at a glance on the home hub and inside each game's own
# screens -- useful recognition support independent of reading the title.
GAME_THEMES = {
    "simon": {"accent": "#3B5BDB", "light": "#E7EBFC", "icon": "\U0001f3ae"},
    "memory": {"accent": "#0F9D74", "light": "#E1F6EE", "icon": "\U0001f0cf"},
    "subword": {"accent": "#E8590C", "light": "#FDECE1", "icon": "\U0001f524"},
    "scramble": {"accent": "#7048E8", "light": "#EFEAFD", "icon": "\U0001f500"},
    "change_word": {"accent": "#D6336C", "light": "#FCE4EC", "icon": "\U0001f504"},
    "synonym": {"accent": "#1098AD", "light": "#E3F7FA", "icon": "\U0001f91d"},
    "opposite": {"accent": "#F08C00", "light": "#FFF4E0", "icon": "↔️"},
    "definition": {"accent": "#5C940D", "light": "#EEF7E0", "icon": "\U0001f4d6"},
}

# Unlit / lit pairs per pad -- the lit shade is a brightened version of the
# same hue so the flash reads clearly even to a viewer with reduced contrast
# sensitivity, without changing which color is which.
PAD_COLORS = {
    "red": "#C62828",
    "blue": "#1565C0",
    "green": "#2E7D32",
    "yellow": "#F9A825",
}
PAD_COLORS_LIT = {
    "red": "#FF6E63",
    "blue": "#66A3FF",
    "green": "#66BB6A",
    "yellow": "#FFE066",
}


def soft_shadow(color: str = "#1A1A1A", opacity: float = 0.12, blur: float = 16) -> ft.BoxShadow:
    return ft.BoxShadow(
        blur_radius=blur,
        spread_radius=0,
        color=ft.Colors.with_opacity(opacity, color),
        offset=ft.Offset(0, 4),
    )


def rtl_text(
    value: str,
    size: int = 20,
    weight: ft.FontWeight | None = None,
    color: str | None = None,
) -> ft.Text:
    return ft.Text(
        value,
        rtl=True,
        size=size,
        weight=weight,
        color=color or TEXT_PRIMARY,
        text_align=ft.TextAlign.CENTER,
    )


def primary_button(label: str, on_click, color: str | None = None) -> ft.ElevatedButton:
    return ft.ElevatedButton(
        content=rtl_text(label, size=26, color="#FFFFFF"),
        on_click=on_click,
        bgcolor=color or ACCENT,
        height=76,
        width=280,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=18), elevation=4),
    )


def bar_chart(values: list[float], color: str, max_bar_height: float = 90, bar_width: float = 22) -> ft.Container:
    """A minimal bottom-aligned bar chart -- no charting library, just
    height-scaled Containers, to match the rest of the app's plain-Flet
    visual style and avoid adding another versioned extension package
    dependency (flet-audio and flet-web both caused real friction earlier
    in this project). `values` is oldest-to-newest, left-to-right within
    the row regardless of page RTL (each bar has no inherent reading
    direction, so this reads fine either way)."""
    peak = max(values) if values else 0
    bars = [
        ft.Container(
            width=bar_width,
            height=max(6, (v / peak) * max_bar_height) if peak else 6,
            bgcolor=color,
            border_radius=6,
        )
        for v in values
    ]
    return ft.Container(
        content=ft.Row(
            bars,
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.END,
            spacing=6,
        ),
        height=max_bar_height,
    )


def content_width(page: ft.Page, max_width: float = 400) -> float:
    """Width for a full-width block (keyboard, riddle card): the screen's
    width minus the page margins, capped so it doesn't stretch across a
    wide desktop browser. Fixed widths wider than a small phone (~360px)
    used to push parts of the screen out of view."""
    return max(260, min(max_width, screen_size(page)[0] - 24))


COMPACT_HEIGHT = 720  # below this (any phone's browser), screens tighten up


def screen_size(page: ft.Page) -> tuple[float, float]:
    """The browser window's (or the desktop window's) width and height."""
    width = page.width or page.window.width or 400
    height = getattr(page, "height", None) or getattr(page.window, "height", None) or 780
    return width, height


def keep_fitted(page: ft.Page, fit: Callable[[float, float], None]) -> None:
    """Calls fit(width, height) now and whenever the window changes, so a
    screen can size itself to be seen whole, without scrolling. "Now" isn't
    enough even if nobody resizes anything: a phone's browser may report a
    wrong size while the page loads and correct it a moment later. (main.py
    drops the handler when another screen opens.)"""

    def on_resize(_) -> None:
        fit(*screen_size(page))
        page.update()

    page.on_resize = on_resize
    fit(*screen_size(page))


def game_header(title: str, color: str, back_label: str, on_back, on_finish=None) -> ft.Row:
    """The top bar of a game screen: back button, title, and an optional
    "finish" button. The title takes whatever width is left between the
    buttons (wrapping onto a second line if it must), so on a narrow phone
    nothing is pushed off-screen -- a fixed-width SPACE_BETWEEN row used
    to clip the back button."""
    controls: list[ft.Control] = [
        chip_button(back_label, on_back, color),
        ft.Container(
            content=rtl_text(title, size=18, weight=ft.FontWeight.BOLD),
            expand=True,
            alignment=ft.Alignment(0, 0),
        ),
    ]
    if on_finish is not None:
        controls.append(chip_button("סיום", on_finish, color))
    return ft.Row(controls, spacing=6, vertical_alignment=ft.CrossAxisAlignment.CENTER)


def chip_button(label: str, on_click, color: str = ACCENT) -> ft.TextButton:
    """A small pill-shaped secondary action (clear/undo/hint-style buttons)
    tinted with the current game's accent color, instead of a plain
    unstyled text link -- keeps secondary actions visually tied to the
    game's identity without competing with the primary button."""
    return ft.TextButton(
        content=rtl_text(label, size=15, weight=ft.FontWeight.W_600, color=color),
        on_click=on_click,
        style=ft.ButtonStyle(
            bgcolor=ft.Colors.with_opacity(0.10, color),
            shape=ft.RoundedRectangleBorder(radius=20),
            padding=ft.Padding(12, 10, 12, 10),
        ),
    )
