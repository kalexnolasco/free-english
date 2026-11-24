"""A minimal FSRS-5 scheduler (Free Spaced Repetition Scheduler).

The formulas follow the FSRS-5 algorithm as published by the open-spaced-repetition project
(https://github.com/open-spaced-repetition/fsrs4anki/wiki/The-Algorithm), with its default weights. It keeps to the
day-based core: a lapse goes back to a short relearning step, and the minute-level learning steps of full FSRS
clients are left out on purpose.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from enum import IntEnum

DECAY = -0.5
FACTOR = 0.9 ** (1 / DECAY) - 1  # 19/81: makes R(t=S) == 0.9

# FSRS-5 default parameters w0..w18.
DEFAULT_WEIGHTS: tuple[float, ...] = (
    0.40255,
    1.18385,
    3.173,
    15.69105,
    7.1949,
    0.5345,
    1.4604,
    0.0046,
    1.54575,
    0.1192,
    1.01925,
    1.9395,
    0.11,
    0.29605,
    2.2698,
    0.2315,
    2.9898,
    0.51655,
    0.6621,
)

MIN_DIFFICULTY = 1.0
MAX_DIFFICULTY = 10.0
MIN_STABILITY = 0.01
RELEARNING_STEP = timedelta(minutes=10)


class Rating(IntEnum):
    """How well the learner recalled the card."""

    AGAIN = 1
    HARD = 2
    GOOD = 3
    EASY = 4


@dataclass(frozen=True, slots=True)
class Card:
    """The memory state of one item. A new card has no stability or difficulty yet."""

    stability: float | None = None
    difficulty: float | None = None
    due: datetime | None = None
    last_review: datetime | None = None
    reps: int = 0
    lapses: int = 0

    @property
    def is_new(self) -> bool:
        return self.stability is None or self.difficulty is None


def forgetting_curve(elapsed_days: float, stability: float) -> float:
    """Probability of recall after `elapsed_days` for a memory of the given stability."""
    return (1 + FACTOR * elapsed_days / stability) ** DECAY


def _clamp_difficulty(value: float) -> float:
    return min(max(value, MIN_DIFFICULTY), MAX_DIFFICULTY)


def _require_aware(moment: datetime) -> None:
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("datetimes must be timezone-aware (use UTC)")


@dataclass(frozen=True, slots=True)
class Scheduler:
    """Computes the next memory state and due date of a card after a review."""

    weights: tuple[float, ...] = field(default=DEFAULT_WEIGHTS)
    desired_retention: float = 0.9
    maximum_interval: int = 36500

    def __post_init__(self) -> None:
        if len(self.weights) != 19:
            raise ValueError(f"FSRS-5 needs 19 weights, got {len(self.weights)}")
        if not 0 < self.desired_retention < 1:
            raise ValueError("desired_retention must be between 0 and 1")
        if self.maximum_interval < 1:
            raise ValueError("maximum_interval must be at least 1 day")

    # --- the model ---------------------------------------------------------------------------------------------

    def initial_stability(self, rating: Rating) -> float:
        return max(self.weights[rating - 1], MIN_STABILITY)

    def initial_difficulty(self, rating: Rating) -> float:
        w = self.weights
        return _clamp_difficulty(w[4] - math.exp(w[5] * (rating - 1)) + 1)

    def next_difficulty(self, difficulty: float, rating: Rating) -> float:
        w = self.weights
        delta = -w[6] * (rating - 3)
        damped = difficulty + delta * (10 - difficulty) / 9
        reverted = w[7] * self.initial_difficulty(Rating.EASY) + (1 - w[7]) * damped
        return _clamp_difficulty(reverted)

    def recall_stability(self, difficulty: float, stability: float, retrievability: float, rating: Rating) -> float:
        w = self.weights
        hard_penalty = w[15] if rating == Rating.HARD else 1.0
        easy_bonus = w[16] if rating == Rating.EASY else 1.0
        growth = math.exp(w[8]) * (11 - difficulty) * stability ** -w[9] * (math.exp(w[10] * (1 - retrievability)) - 1)
        return stability * (1 + growth * hard_penalty * easy_bonus)

    def forget_stability(self, difficulty: float, stability: float, retrievability: float) -> float:
        w = self.weights
        new = w[11] * difficulty ** -w[12] * ((stability + 1) ** w[13] - 1) * math.exp(w[14] * (1 - retrievability))
        return max(min(new, stability), MIN_STABILITY)

    def short_term_stability(self, stability: float, rating: Rating) -> float:
        w = self.weights
        return max(stability * math.exp(w[17] * (rating - 3 + w[18])), MIN_STABILITY)

    def next_interval(self, stability: float) -> int:
        """Days until recall probability falls to `desired_retention`."""
        days = stability / FACTOR * (self.desired_retention ** (1 / DECAY) - 1)
        return min(max(round(days), 1), self.maximum_interval)

    # --- the public API ----------------------------------------------------------------------------------------

    def retrievability(self, card: Card, now: datetime) -> float:
        """Current probability of recall; 0 for a card never reviewed."""
        _require_aware(now)
        if card.is_new or card.last_review is None:
            return 0.0
        elapsed = max((now - card.last_review).total_seconds() / 86400, 0.0)
        return forgetting_curve(elapsed, card.stability)  # type: ignore[arg-type]

    def review(self, card: Card, rating: Rating, now: datetime) -> Card:
        """Return the card's new state after a review with `rating` at `now`."""
        _require_aware(now)
        rating = Rating(rating)
        lapses = card.lapses
        if card.is_new or card.last_review is None:
            stability = self.initial_stability(rating)
            difficulty = self.initial_difficulty(rating)
        else:
            assert card.stability is not None and card.difficulty is not None
            elapsed = (now - card.last_review).total_seconds() / 86400
            if elapsed < 1:
                stability = self.short_term_stability(card.stability, rating)
            else:
                retrievability = forgetting_curve(elapsed, card.stability)
                if rating == Rating.AGAIN:
                    stability = self.forget_stability(card.difficulty, card.stability, retrievability)
                    lapses += 1
                else:
                    stability = self.recall_stability(card.difficulty, card.stability, retrievability, rating)
            difficulty = self.next_difficulty(card.difficulty, rating)

        due = now + RELEARNING_STEP if rating == Rating.AGAIN else now + timedelta(days=self.next_interval(stability))
        return replace(card, stability=stability, difficulty=difficulty, due=due, last_review=now, reps=card.reps + 1, lapses=lapses)
