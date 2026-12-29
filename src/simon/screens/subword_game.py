import flet as ft

from simon.app_state import AppState
from simon.subword_session import CheckResult, SubWordSession
from simon.ui_helpers import (
    COMPACT_HEIGHT,
    GAME_THEMES,
    chip_button,
    game_header,
    keep_fitted,
    primary_button,
    rtl_text,
    screen_size,
    soft_shadow,
)

THEME = GAME_THEMES["subword"]
TILE_COLOR = THEME["accent"]
TILE_USED_COLOR = "#F6C8A6"

FEEDBACK_TEXT = {
    CheckResult.FOUND: "מצוין! מצאת מילה",
    CheckResult.ALREADY_FOUND: "כבר מצאת את המילה הזאת",
    CheckResult.NOT_A_WORD: "זאת לא מילה תקנית, בואו ננסה שוב",
    CheckResult.TOO_SHORT: "צריך לבחור לפחות שתי אותיות",
}


def build_subword_game_view(page: ft.Page, state: AppState) -> ft.View:
    session = state.subword_session
    if session is None:
        session = SubWordSession(
            state.subword_bank, state.subword_clues, seen_history=state.subword_progress.seen_history()
        )
        state.subword_session = session


    base_word_label = rtl_text("", size=32, weight=ft.FontWeight.BOLD)
    attempt_label = rtl_text("", size=28)
    feedback_label = rtl_text("", size=18)
    found_words_label = rtl_text("", size=18)
    tiles: dict[int, ft.Container] = {}

    def render_tile(index: int) -> None:
        tile = tiles[index]
        tile.bgcolor = TILE_USED_COLOR if index in session.current_attempt else TILE_COLOR

    def render_all() -> None:
        base_word_label.value = session.base_word
        for i in tiles:
            render_tile(i)
        attempt_label.value = session.current_attempt_display()
        found_words_label.value = (
            "מילים שמצאת במילה הזאת: " + ", ".join(session.found_words)
            if session.found_words
            else "עדיין לא מצאת מילים במילה הזאת -- נסו לגעת באותיות!"
        )

    def build_tile(index: int) -> ft.Container:
        async def on_click(_: ft.ControlEvent) -> None:
            session.tap_tile(index)
            render_all()
            page.update()

        tile = ft.Container(
            content=rtl_text(session.tiles[index], size=30, color="#FFFFFF"),
            bgcolor=TILE_COLOR,
            border_radius=14,
            width=64,
            height=64,
            alignment=ft.Alignment(0, 0),
            on_click=on_click,
            animate=ft.Animation(150, ft.AnimationCurve.EASE_OUT),
            shadow=soft_shadow(TILE_COLOR, opacity=0.3, blur=8),
        )
        tiles[index] = tile
        return tile

    tile_row = ft.Row(
        [build_tile(i) for i in range(len(session.tiles))],
        wrap=True,
        alignment=ft.MainAxisAlignment.CENTER,
        spacing=10,
        run_spacing=10,
    )

    def rebuild_tiles() -> None:
        tiles.clear()
        tile_row.controls = [build_tile(i) for i in range(len(session.tiles))]
        fit(*screen_size(page))

    async def check(_: ft.ControlEvent) -> None:
        result = session.check_attempt()
        feedback_label.value = FEEDBACK_TEXT[result]
        if result == CheckResult.FOUND:
            save_progress()
        render_all()
        page.update()

    async def undo(_: ft.ControlEvent) -> None:
        session.undo_last()
        render_all()
        page.update()

    async def clear(_: ft.ControlEvent) -> None:
        session.clear_attempt()
        render_all()
        page.update()

    async def show_clue(_: ft.ControlEvent) -> None:
        clue = session.get_clue()
        feedback_label.value = f'רמז: "{clue}"' if clue else "כבר מצאת את כל המילים!"
        render_all()
        page.update()

    async def reveal(_: ft.ControlEvent) -> None:
        revealed = session.reveal_word()
        if revealed:
            save_progress()
        feedback_label.value = f'המילה הייתה: "{revealed}"' if revealed else "כבר מצאת את כל המילים!"
        render_all()
        page.update()

    async def new_word(_: ft.ControlEvent) -> None:
        session.new_base_word()
        rebuild_tiles()
        feedback_label.value = ""
        render_all()
        page.update()

    def save_progress() -> None:
        state.subword_progress.save_session(
            session.log_id,
            base_words=session.base_words_shown,
            words_found_count=session.total_found_count,
            hints_used=session.hints_used,
        )

    async def finish_session(_: ft.ControlEvent) -> None:
        save_progress()
        await page.push_route("/subword/summary")

    async def exit_to_home(_: ft.ControlEvent) -> None:
        state.subword_session = None
        await page.push_route("/")

    render_all()
    tile_area = ft.Container(content=tile_row, padding=16)
    check_button = primary_button("בדוק", check, THEME["accent"])

    def fit(width: float, height: float) -> None:
        compact = height < COMPACT_HEIGHT
        for tile in tiles.values():
            tile.width = tile.height = 54 if compact else 64
        tile_area.padding = 4 if compact else 16
        # narrow enough to share a phone's row with the two small buttons
        check_button.width = 170 if width < 480 else 280
        check_button.height = 56 if compact else 76

    keep_fitted(page, fit)

    return ft.View(
        route="/subword",
        controls=[
            ft.Column(
                [
                    game_header(f"בניית מילים {THEME['icon']}", THEME["accent"], "חזרה לתפריט", exit_to_home, finish_session),
                    rtl_text("בנו מילים מהאותיות", size=18),
                    base_word_label,
                    tile_area,
                    attempt_label,
                    ft.Row(
                        [
                            check_button,
                            chip_button("נקה", clear, THEME["accent"]),
                            chip_button("ביטול", undo, THEME["accent"]),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        wrap=True,
                    ),
                    ft.Row(
                        [
                            chip_button("רמז", show_clue, THEME["accent"]),
                            chip_button("גלה מילה", reveal, THEME["accent"]),
                            chip_button("מילה חדשה", new_word, THEME["accent"]),
                        ],
                        alignment=ft.MainAxisAlignment.CENTER,
                        wrap=True,
                    ),
                    feedback_label,
                    found_words_label,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=12,
                scroll=ft.ScrollMode.AUTO,
                expand=True,
            )
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        vertical_alignment=ft.MainAxisAlignment.CENTER,
    )
