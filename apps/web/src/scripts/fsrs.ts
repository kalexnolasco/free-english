// FSRS-5 in the browser, so reviewing works with no connection and no account. A port of packages/srs (the
// reference); packages/srs/tests/test_web_port.py runs both on the same reviews and they must agree.

const W = [
  0.40255, 1.18385, 3.173, 15.69105, 7.1949, 0.5345, 1.4604, 0.0046, 1.54575, 0.1192, 1.01925, 1.9395, 0.11, 0.29605, 2.2698, 0.2315, 2.9898, 0.51655, 0.6621,
];
const DECAY = -0.5;
const FACTOR = 19 / 81;
const RETENTION = 0.9;
const MAX_DAYS = 36500;
const DAY = 86_400_000;
const RELEARN = 600_000;

/** 1 again, 2 hard, 3 good, 4 easy. */
export type Rating = 1 | 2 | 3 | 4;

/** A card's memory. Times are milliseconds since 1970 (UTC). A new card has no `last`. */
export interface Card {
  stability?: number;
  difficulty?: number;
  due: number;
  last?: number;
  reps: number;
  lapses: number;
}

const clamp = (d: number) => Math.min(Math.max(d, 1), 10);
const firstDifficulty = (r: Rating) => clamp(W[4] - Math.exp(W[5] * (r - 1)) + 1);

function nextDifficulty(d: number, r: Rating): number {
  const damped = d + (-W[6] * (r - 3) * (10 - d)) / 9;
  return clamp(W[7] * firstDifficulty(4) + (1 - W[7]) * damped);
}

function nextStability(s: number, d: number, days: number, r: Rating): number {
  if (days < 1) return Math.max(s * Math.exp(W[17] * (r - 3 + W[18])), 0.01);
  const recall = (1 + (FACTOR * days) / s) ** DECAY;
  if (r === 1) {
    const forgot = W[11] * d ** -W[12] * ((s + 1) ** W[13] - 1) * Math.exp(W[14] * (1 - recall));
    return Math.max(Math.min(forgot, s), 0.01);
  }
  const growth = Math.exp(W[8]) * (11 - d) * s ** -W[9] * (Math.exp(W[10] * (1 - recall)) - 1);
  return s * (1 + growth * (r === 2 ? W[15] : 1) * (r === 4 ? W[16] : 1));
}

/** Days until the chance of remembering falls to 90%. */
function interval(s: number): number {
  return Math.min(Math.max(Math.round((s / FACTOR) * (RETENTION ** (1 / DECAY) - 1)), 1), MAX_DAYS);
}

export function review(card: Card, r: Rating, now: number): Card {
  let { lapses } = card;
  let stability: number;
  let difficulty: number;
  if (card.stability === undefined || card.difficulty === undefined || card.last === undefined) {
    stability = W[r - 1];
    difficulty = firstDifficulty(r);
  } else {
    const days = (now - card.last) / DAY;
    stability = nextStability(card.stability, card.difficulty, days, r);
    difficulty = nextDifficulty(card.difficulty, r);
    if (r === 1 && days >= 1) lapses += 1;
  }
  return { stability, difficulty, due: r === 1 ? now + RELEARN : now + interval(stability) * DAY, last: now, reps: card.reps + 1, lapses };
}
