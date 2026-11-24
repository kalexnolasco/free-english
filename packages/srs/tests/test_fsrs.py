from datetime import UTC, datetime, timedelta

import pytest

from open_english_srs import DEFAULT_WEIGHTS, Card, Rating, Scheduler, forgetting_curve
from open_english_srs.fsrs import FACTOR, MAX_DIFFICULTY, MIN_DIFFICULTY, RELEARNING_STEP

NOW = datetime(2026, 1, 1, 9, 0, tzinfo=UTC)


@pytest.fixture
def scheduler() -> Scheduler:
    return Scheduler()


def test_factor_is_19_over_81():
    assert FACTOR == pytest.approx(19 / 81)


def test_forgetting_curve_hits_90_percent_at_stability():
    assert forgetting_curve(0, 5.0) == pytest.approx(1.0)
    assert forgetting_curve(5.0, 5.0) == pytest.approx(0.9)
    assert forgetting_curve(10, 5.0) < forgetting_curve(5, 5.0)


def test_first_review_uses_initial_weights(scheduler):
    card = scheduler.review(Card(), Rating.GOOD, NOW)
    assert card.stability == pytest.approx(DEFAULT_WEIGHTS[2])
    assert card.difficulty == pytest.approx(scheduler.initial_difficulty(Rating.GOOD))
    assert card.reps == 1
    assert card.lapses == 0
    assert card.last_review == NOW
    assert card.due == NOW + timedelta(days=3)


def test_first_review_intervals_grow_with_rating(scheduler):
    due = {r: scheduler.review(Card(), r, NOW).due for r in Rating}
    assert due[Rating.AGAIN] == NOW + RELEARNING_STEP
    assert due[Rating.AGAIN] < due[Rating.HARD] < due[Rating.GOOD] < due[Rating.EASY]


def test_interval_equals_stability_at_90_percent_retention(scheduler):
    assert scheduler.next_interval(12.4) == 12
    assert Scheduler(desired_retention=0.8).next_interval(12.4) > 12
    assert Scheduler(maximum_interval=7).next_interval(100) == 7


def test_successful_review_on_time_increases_stability(scheduler):
    card = scheduler.review(Card(), Rating.GOOD, NOW)
    later = scheduler.review(card, Rating.GOOD, card.due)
    assert later.stability > card.stability
    assert later.due - card.due > card.due - NOW


def test_lapse_lowers_stability_and_counts(scheduler):
    card = scheduler.review(Card(), Rating.GOOD, NOW)
    card = scheduler.review(card, Rating.GOOD, card.due)
    lapsed = scheduler.review(card, Rating.AGAIN, card.due)
    assert lapsed.stability < card.stability
    assert lapsed.lapses == 1
    assert lapsed.difficulty > card.difficulty
    assert lapsed.due == card.due + RELEARNING_STEP


def test_same_day_review_uses_short_term_stability(scheduler):
    card = scheduler.review(Card(), Rating.AGAIN, NOW)
    again = scheduler.review(card, Rating.GOOD, NOW + timedelta(minutes=10))
    assert again.stability == pytest.approx(scheduler.short_term_stability(card.stability, Rating.GOOD))
    assert again.lapses == 0


@pytest.mark.parametrize("rating", [Rating.AGAIN, Rating.EASY])
def test_difficulty_stays_in_bounds(scheduler, rating):
    card, moment = Card(), NOW
    for _ in range(30):
        card = scheduler.review(card, rating, moment)
        moment += timedelta(days=2)
        assert MIN_DIFFICULTY <= card.difficulty <= MAX_DIFFICULTY


def test_retrievability(scheduler):
    assert scheduler.retrievability(Card(), NOW) == 0.0
    card = scheduler.review(Card(), Rating.GOOD, NOW)
    assert scheduler.retrievability(card, NOW) == pytest.approx(1.0)
    assert scheduler.retrievability(card, NOW + timedelta(days=card.stability)) == pytest.approx(0.9)


def test_rejects_naive_datetimes(scheduler):
    with pytest.raises(ValueError, match="timezone-aware"):
        scheduler.review(Card(), Rating.GOOD, datetime(2026, 1, 1))


@pytest.mark.parametrize(
    "kwargs",
    [{"weights": (1.0,) * 18}, {"desired_retention": 1.0}, {"desired_retention": 0}, {"maximum_interval": 0}],
)
def test_rejects_bad_parameters(kwargs):
    with pytest.raises(ValueError):
        Scheduler(**kwargs)


def test_card_is_immutable(scheduler):
    card = Card()
    scheduler.review(card, Rating.GOOD, NOW)
    assert card.is_new
