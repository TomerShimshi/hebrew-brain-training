"""Screens size themselves to the window, so all of a game is in view."""

import types

import pytest

import simon.app_state as app_state_module
from simon.app_state import AppState
from simon.kv_store import InMemoryKeyValueStore
from simon.screens.hebrew_keyboard import MIN_KEY_HEIGHT, fit_keyboard, hebrew_keyboard
from simon.screens.home import build_home_view
from simon.screens.memory_game import build_memory_game_view

MAC, PHONE = (1440, 780), (390, 664)


class FakePage:
    def __init__(self, size) -> None:
        self.route = "/"
        self.views: list = []
        self.window = types.SimpleNamespace(width=None, height=None)
        self.on_resize = None
        self.width, self.height = size

    def update(self) -> None:
        pass

    def resize(self, size) -> None:
        self.width, self.height = size
        self.on_resize(None)


@pytest.fixture
def state(monkeypatch):
    monkeypatch.setattr(app_state_module, "get_default_store", lambda: InMemoryKeyValueStore())
    monkeypatch.setenv("APP_MODE", "public")
    state = AppState(subword_bank={}, subword_clues={}, scramble_categories={}, change_word_pairs={})
    state.activate_guest()
    return state


def _board_shape(view):
    board = view.controls[0].controls[-1].content
    return len(board.controls), len(board.controls[0].controls)


def test_memory_board_takes_the_windows_shape_and_keeps_every_card(state):
    page = FakePage(PHONE)
    view = build_memory_game_view(page, state)
    assert _board_shape(view) == (5, 4)
    cards = [c for row in view.controls[0].controls[-1].content.controls for c in row.controls]
    page.resize(MAC)
    assert _board_shape(view) == (4, 5)
    assert [c for row in view.controls[0].controls[-1].content.controls for c in row.controls] == cards
    assert all(c.expand for c in cards)  # share the space instead of overflowing it


def _tile_rows(view):
    rows = []
    for control in view.controls[0].controls:
        if str(control.data).startswith("section:"):
            rows += [c for c in control.content.controls if c.data == "tile-row"]
    return rows


@pytest.mark.parametrize("size,columns", [(MAC, 3), (PHONE, 2)])
def test_home_tiles_leave_room_for_the_rest(state, size, columns):
    # a phone may first report a wrong size and correct it: the last one counts
    page = FakePage((155, 264))
    view = build_home_view(page, state)
    page.resize(size)
    rows = _tile_rows(view)
    assert max(len(row.controls) for row in rows) == columns
    assert sum(len(row.controls) for row in rows) == 8
    assert sum(row.controls[0].height for row in rows) < size[1] - 300


def test_keys_shrink_with_the_space_but_stay_tappable():
    keyboard = hebrew_keyboard(lambda _: None, lambda: None, "#000000", 300)
    key = keyboard.content.controls[0].controls[0]
    fit_keyboard(keyboard, 366, 1000)
    assert (keyboard.width, key.height) == (366, 58)
    fit_keyboard(keyboard, 366, 50)
    assert key.height == MIN_KEY_HEIGHT
