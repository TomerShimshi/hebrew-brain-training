import asyncio
import math

import flet as ft

from simon.app_state import AppState
from simon.memory_session import DEFAULT_PAIR_COUNT, MemoryGameSession
from simon.ui_helpers import GAME_THEMES, game_header, keep_fitted, rtl_text, soft_shadow

THEME = GAME_THEMES["memory"]

MISMATCH_PAUSE_S = 0.9
MATCH_PAUSE_S = 0.6
FINISH_PAUSE_S = 1.0
FACE_DOWN_COLOR = THEME["accent"]
FACE_UP_COLOR = "#FFFFFF"
MATCHED_COLOR = "#BFEBD9"


BOARD_MAX_WIDTH = 900
BOARD_SPACING = 10
AROUND_BOARD = 150  # height of the header, the two labels and the margins


def _grid_columns(total_cards: int, wide: bool) -> int:
    """4 columns on a phone; one more on a wide screen, so fewer rows have to
    share its height."""
    return min(5 if wide else 4, max(2, math.ceil(math.sqrt(total_cards))))


def build_memory_game_view(page: ft.Page, state: AppState) -> ft.View:
    session = state.memory_session
    if session is None:
        session = MemoryGameSession(pair_count=DEFAULT_PAIR_COUNT)
        state.memory_session = session

    lock = {"busy": False}

    status_label = rtl_text("מצא את הזוגות התואמים", size=22, weight=ft.FontWeight.BOLD)
    moves_label = rtl_text("צעדים: 0", size=16)
    cards: dict[int, ft.Container] = {}

    def render_card(index: int) -> None:
        card = cards[index]
        if index in session.matched:
            card.bgcolor = MATCHED_COLOR
            card.content.value = session.cards[index]
        elif index in session.revealed:
            card.bgcolor = FACE_UP_COLOR
            card.content.value = session.cards[index]
        else:
            card.bgcolor = FACE_DOWN_COLOR
            card.content.value = ""

    def render_all() -> None:
        for i in cards:
            render_card(i)
        moves_label.value = f"צעדים: {session.moves}"

    def save_progress() -> None:
        state.memory_progress.save_session(
            session.log_id,
            pair_count=session.pair_count,
            moves=session.moves,
            mismatches=session.mismatches,
            completed=session.is_complete,
        )

    async def finish_session() -> None:
        save_progress()
        await page.push_route("/memory/summary")

    async def handle_card_tap(index: int) -> None:
        if lock["busy"]:
            return

        just_completed_pair = session.reveal(index)
        render_card(index)
        page.update()
        if not just_completed_pair:
            return

        lock["busy"] = True
        matched = session.resolve()
        if matched:
            save_progress()
        await asyncio.sleep(MATCH_PAUSE_S if matched else MISMATCH_PAUSE_S)
        render_all()
        page.update()

        if session.is_complete:
            status_label.value = "כל הכבוד, מצאת את כל הזוגות!"
            page.update()
            await asyncio.sleep(FINISH_PAUSE_S)
            await finish_session()
            return

        lock["busy"] = False

    def build_card(index: int) -> ft.Container:
        async def on_click(_: ft.ControlEvent) -> None:
            await handle_card_tap(index)

        card = ft.Container(
            content=rtl_text("", size=32),
            bgcolor=FACE_DOWN_COLOR,
            border_radius=14,
            expand=True,
            alignment=ft.Alignment(0, 0),
            on_click=on_click,
            animate=ft.Animation(150, ft.AnimationCurve.EASE_OUT),
            shadow=soft_shadow(FACE_DOWN_COLOR, opacity=0.25, blur=8),
        )
        cards[index] = card
        return card

    # rows that share the height and cards that share each row, so the whole
    # board is always in view, whatever the window's shape
    total = len(session.cards)
    all_cards = [build_card(i) for i in range(total)]
    board = ft.Column(spacing=BOARD_SPACING, expand=True)
    board_area = ft.Container(content=board, expand=True, padding=8)

    def fit(width: float, height: float) -> None:
        columns = _grid_columns(total, wide=width > height)
        rows = math.ceil(total / columns)
        if len(board.controls) != rows:
            board.controls = []
            for start in range(0, total, columns):
                row = all_cards[start : start + columns]
                # an incomplete last row keeps its cards the same size
                blanks = [ft.Container(expand=True) for _ in range(columns - len(row))]
                board.controls.append(
                    ft.Row(
                        [*row, *blanks],
                        spacing=BOARD_SPACING,
                        expand=True,
                        vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                    )
                )
        board_area.width = min(BOARD_MAX_WIDTH, width - 20)
        card_height = (height - AROUND_BOARD) / rows
        for card in all_cards:
            card.content.size = max(26, min(52, card_height * 0.45))

    keep_fitted(page, fit)
    render_all()

    async def exit_to_home(_: ft.ControlEvent) -> None:
        state.memory_session = None
        await page.push_route("/")

    return ft.View(
        route="/memory",
        controls=[
            ft.Column(
                [
                    game_header(f"זיכרון קלפים {THEME['icon']}", THEME["accent"], "חזרה לתפריט", exit_to_home),
                    status_label,
                    moves_label,
                    board_area,
                ],
                expand=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            )
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        vertical_alignment=ft.MainAxisAlignment.CENTER,
    )
