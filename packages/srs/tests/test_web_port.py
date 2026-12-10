"""The web reviews offline with a TypeScript port of this scheduler (apps/web/src/scripts/fsrs.ts): both must agree."""

import itertools
import json
import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from free_english_srs import Card, Scheduler

PORT = Path(__file__).resolve().parents[3] / "apps/web/src/scripts/fsrs.ts"
NOW = datetime(2026, 1, 1, 9, 0, tzinfo=UTC)
GAPS = (0.007, 0.5, 1, 3.4, 40)  # days between reviews: minutes, the same day, on time, late

SCRIPT = """
import { readFileSync } from "node:fs";
const { review } = await import(process.argv[1]);
const runs = JSON.parse(readFileSync(0, "utf8")).map((steps) => {
  let card = { due: 0, reps: 0, lapses: 0 };
  for (const [rating, at] of steps) card = review(card, rating, at);
  return card;
});
console.log(JSON.stringify(runs));
"""


def test_the_web_port_agrees_with_the_python_scheduler():
    node = shutil.which("node")
    if node is None:
        pytest.skip("needs Node to run the TypeScript port")
    scheduler = Scheduler()
    runs, expected = [], []
    for ratings in itertools.product((1, 2, 3, 4), repeat=4):
        for gap in GAPS:
            moments = [NOW + timedelta(days=gap * i) for i in range(len(ratings))]
            card = Card()
            for rating, moment in zip(ratings, moments, strict=True):
                card = scheduler.review(card, rating, moment)
            runs.append([[r, round(m.timestamp() * 1000)] for r, m in zip(ratings, moments, strict=True)])
            expected.append(card)
    command = [node, "--experimental-strip-types", "--no-warnings", "--input-type=module", "-e", SCRIPT, PORT.as_uri()]
    found = json.loads(subprocess.run(command, input=json.dumps(runs), capture_output=True, text=True, check=True).stdout)
    for steps, web, card in zip(runs, found, expected, strict=True):
        assert web["stability"] == pytest.approx(card.stability), steps
        assert web["difficulty"] == pytest.approx(card.difficulty), steps
        assert web["due"] == pytest.approx(card.due.timestamp() * 1000, abs=2), steps
        assert (web["reps"], web["lapses"]) == (card.reps, card.lapses), steps
