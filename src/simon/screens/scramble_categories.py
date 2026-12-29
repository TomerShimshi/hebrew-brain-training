import math

import flet as ft

from simon.app_state import AppState
from simon.scramble_session import ScrambleSession
from simon.ui_helpers import GAME_THEMES, TEXT_SECONDARY, chip_button, keep_fitted, rtl_text, soft_shadow
from simon.word_levels import LABELS as LEVEL_LABELS
from simon.word_levels import topic_words

THEME = GAME_THEMES["scramble"]
CARD_SPACING = 8
AROUND_CARDS = 160  # height of the back button, the titles and the margins


def build_scramble_categories_view(page: ft.Page, state: AppState) -> ft.View:
    level = state.word_level

    def category_card(name: str, info: dict) -> ft.Container:
        async def on_click(_: ft.ControlEvent) -> None:
            state.scramble_session = ScrambleSession(
                name,
                topic_words(info, level),
                seen_history=state.scramble_progress.seen_history(),
                level=level,
            )
            await page.push_route("/scramble/play")

        return ft.Container(
            content=ft.Column(
                [
                    rtl_text(info["icon"], size=40),
                    rtl_text(name, size=20, weight=ft.FontWeight.BOLD),
                    rtl_text(f"{len(topic_words(info, level))} מילים", size=13, color=TEXT_SECONDARY),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=2,
            ),
            bgcolor="#FFFFFF",
            border=ft.Border.all(2, THEME["light"]),
            border_radius=20,
            padding=2,
            shadow=soft_shadow(),
            on_click=on_click,
            ink=True,
        )

    async def go_home(_: ft.ControlEvent) -> None:
        await page.push_route("/")

    cards = [
        category_card(name, info) for name, info in state.scramble_categories.items() if topic_words(info, level)
    ]
    card_grid = ft.Row(
        cards, wrap=True, alignment=ft.MainAxisAlignment.CENTER, spacing=CARD_SPACING, run_spacing=CARD_SPACING
    )

    def fit(width: float, height: float) -> None:
        """All the topics in view at once: 3 to a row on a phone, as many as
        there's room for (up to 7) on a computer."""
        area = min(width - 24, 1150)
        columns = max(3, min(7, int(area // 158)))
        rows = max(1, math.ceil(len(cards) / columns))
        card_width = min(170, (area - CARD_SPACING * (columns - 1)) / columns - 1)
        card_height = max(58, min(140, (height - AROUND_CARDS) / rows - CARD_SPACING))
        low = card_height < 110
        for card in cards:
            card.width, card.height = card_width, card_height
            icon, name, count = card.content.controls
            icon.size = (17 if card_height < 62 else 20) if low else 38
            name.size = 15 if low else 19
            count.visible = not low
        card_grid.width = area

    keep_fitted(page, fit)

    return ft.View(
        route="/scramble",
        controls=[
            ft.Column(
                [
                    ft.Row(
                        [chip_button("חזרה לתפריט", go_home, THEME["accent"])],
                        alignment=ft.MainAxisAlignment.CENTER,
                    ),
                    rtl_text(f"מילים מבולגנות {THEME['icon']}", size=26, weight=ft.FontWeight.BOLD),
                    rtl_text(f"בחרו נושא · רמה: {LEVEL_LABELS[level]}", size=16, color=TEXT_SECONDARY),
                    card_grid,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=6,
                scroll=ft.ScrollMode.AUTO,
                expand=True,
            )
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        vertical_alignment=ft.MainAxisAlignment.CENTER,
    )
