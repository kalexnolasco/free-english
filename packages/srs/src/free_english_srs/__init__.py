"""Spaced repetition for free-english: a minimal, dependency-free FSRS-5 scheduler."""

from free_english_srs.fsrs import DEFAULT_WEIGHTS, Card, Rating, Scheduler, forgetting_curve

__all__ = ["DEFAULT_WEIGHTS", "Card", "Rating", "Scheduler", "forgetting_curve"]
