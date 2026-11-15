import random

from simon import level_suggestions
from simon.choice_bank import ChoiceItem
from simon.freshness import freshness_order
from simon.letter_puzzle import GuessResult
from simon.storage import new_session_id
from simon.typed_puzzle import TypedPuzzle
from simon.word_levels import REGULAR

OPTION_COUNT = 4


class _Question:
    def __init__(self, item: ChoiceItem, options: list[str]) -> None:
        self.item = item
        self.puzzle = TypedPuzzle(item.answer)
        self.options = options
        self.options_shown = False
        self.picks: list[str] = []

    @property
    def picked_answer(self) -> bool:
        return self.item.answer in self.picks

    @property
    def done(self) -> bool:
        return self.puzzle.done or self.picked_answer

    def outcome(self) -> level_suggestions.Outcome:
        """Typed with no help is CLEAN. Each kind of help counts once --
        a letter hint, showing the options, each wrong option picked --
        so one help is OK and two or more, or giving up, a STRUGGLE."""
        if self.puzzle.revealed:
            return level_suggestions.Outcome.STRUGGLE
        wrong_picks = len(self.picks) - (1 if self.picked_answer else 0)
        helps = self.puzzle.hints_used + (1 if self.options_shown else 0) + wrong_picks
        if helps == 0:
            return level_suggestions.Outcome.CLEAN
        return level_suggestions.Outcome.OK if helps == 1 else level_suggestions.Outcome.STRUGGLE


class ChoiceSession:
    """Drives one game of the synonym / opposite / definition word games:
    `question_count` questions, unseen answers first (see freshness_order).

    The answer is recalled and typed on a full keyboard into one slot per
    letter (a TypedPuzzle, like the change-a-word game's first stage), as
    the player's speech therapist asked. If they're stuck, they can ask to
    see four options and tap the right one instead; a wrong pick is greyed
    out and the question stays open. Letter hints and revealing work as in
    the change-a-word game.

    UI-independent and seedable so question order and options are
    deterministically testable.
    """

    def __init__(
        self,
        items: list[ChoiceItem],
        rng: random.Random | None = None,
        question_count: int = 10,
        seen_history: list[list[str]] | None = None,
        level: str = REGULAR,
    ) -> None:
        # stable id for the saved progress record (see storage.upsert_session)
        self.log_id = new_session_id()
        self.level = level
        self._items = items
        self._rng = rng or random.Random()
        by_answer: dict[str, list[ChoiceItem]] = {}
        for item in items:
            by_answer.setdefault(item.answer, []).append(item)
        # one question per answer, so a game never asks for the same word twice
        order = freshness_order(list(by_answer), seen_history or [], self._rng)[:question_count]
        self._queue = [self._rng.choice(by_answer[answer]) for answer in order]
        self._questions: list[_Question] = []
        self.suggestion_dismissed = False
        self._advance()

    def _advance(self) -> None:
        item = self._queue[len(self._questions)]
        options = self._distractors(item) + [item.answer]
        self._rng.shuffle(options)
        self._questions.append(_Question(item, options))

    def _distractors(self, item: ChoiceItem) -> list[str]:
        excluded = {item.prompt, item.answer} | item.related

        def pool(candidates) -> list[str]:
            return sorted({other.answer for other in candidates} - excluded)

        same_group = pool(o for o in self._items if item.group and o.group == item.group)
        picked = self._rng.sample(same_group, min(OPTION_COUNT - 1, len(same_group)))
        rest = [w for w in pool(self._items) if w not in picked]
        return picked + self._rng.sample(rest, min(OPTION_COUNT - 1 - len(picked), len(rest)))

    @property
    def _current(self) -> _Question:
        return self._questions[-1]

    @property
    def item(self) -> ChoiceItem:
        return self._current.item

    @property
    def puzzle(self) -> TypedPuzzle:
        return self._current.puzzle

    @property
    def options(self) -> list[str]:
        return self._current.options

    @property
    def options_shown(self) -> bool:
        return self._current.options_shown

    def show_options(self) -> None:
        """Shows the four options to tap -- a help, so it counts against a
        clean answer."""
        if not self.done:
            self._current.options_shown = True

    @property
    def picked(self) -> set[str]:
        return set(self._current.picks)

    @property
    def done(self) -> bool:
        return self._current.done

    @property
    def solved_by_pick(self) -> bool:
        """Answered by tapping the right option rather than typing it."""
        return self._current.picked_answer

    def slot_letters(self) -> list[str]:
        """What the answer slots show: the typed letters, or the whole
        answer once it was picked from the options."""
        if self.solved_by_pick and not self.puzzle.done:
            return list(self.item.answer)
        return self.puzzle.slot_letters()

    def type_letter(self, letter: str) -> GuessResult:
        if self.done:
            return GuessResult.CORRECT
        self.puzzle.type_letter(letter)
        return self.puzzle.check_attempt()

    def pick(self, option: str) -> bool:
        """True when `option` is the answer. Picks before the options are
        shown, or after the question is answered, are ignored."""
        if self.done or not self.options_shown:
            return False
        if option not in self._current.picks:
            self._current.picks.append(option)
        return option == self.item.answer

    @property
    def total(self) -> int:
        return len(self._queue)

    @property
    def position(self) -> int:
        """1-based index of the current question."""
        return len(self._questions)

    @property
    def has_next(self) -> bool:
        return len(self._questions) < len(self._queue)

    def next_question(self) -> None:
        if self.has_next:
            self._advance()

    @property
    def answers_shown(self) -> list[str]:
        return [q.item.answer for q in self._questions]

    @property
    def outcomes(self) -> list[level_suggestions.Outcome]:
        """How each answered question went (see _Question.outcome)."""
        return [q.outcome() for q in self._questions if q.done]

    @property
    def answered(self) -> int:
        return len(self.outcomes)

    @property
    def first_try_correct(self) -> int:
        """Answers typed with no help at all. (The saved field keeps its
        name from the tap-only version, so old progress still reads.)"""
        return self.outcomes.count(level_suggestions.Outcome.CLEAN)

    @property
    def clean_streak(self) -> int:
        return level_suggestions.clean_streak(self.outcomes)

    def level_suggestion(self) -> level_suggestions.Suggestion | None:
        """Whether to offer a change of level now -- nothing once the player
        said "not now" in this game."""
        if self.suggestion_dismissed:
            return None
        return level_suggestions.suggest(self.level, self.outcomes, level_suggestions.CHOICE)
