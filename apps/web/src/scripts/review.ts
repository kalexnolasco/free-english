// The words to review and their memory, in this browser (localStorage). A word comes in when the learner hears it, and
// a lesson's whole vocabulary when they pass one of its tests. Reviews stay on this device: the account does not
// copy them yet. Storage can be blocked: never throw.
import { review, type Card, type Rating } from "./fsrs";
import { readProgress } from "./progress";

const KEY = "free-english:review:v1";
/** New words per session: a learner who comes back to 100 heard words must not face them all at once. */
const NEW = 10;

type Deck = Record<string, Record<string, Card>>; // lesson -> term -> card
export interface Due {
  lesson: string;
  term: string;
  card: Card;
}

/** The stored cards plus every word heard (here or on another device, once synced). */
function read(): Deck {
  let deck: Deck = {};
  try {
    deck = JSON.parse(localStorage.getItem(KEY) ?? "{}") ?? {};
  } catch {
    // Blocked or broken storage: start from the words heard.
  }
  for (const [lesson, terms] of Object.entries(readProgress().heard)) {
    deck[lesson] ??= {};
    for (const term of terms) deck[lesson][term] ??= { due: 0, reps: 0, lapses: 0 };
  }
  return deck;
}

function save(deck: Deck): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(deck));
  } catch {
    // Private window: this session works, the next one will not remember it.
  }
  document.dispatchEvent(new CustomEvent("free-english:review"));
}

/** Put a lesson's words in the deck. */
export function enroll(lesson: string, terms: string[]): void {
  const deck = read();
  deck[lesson] ??= {};
  for (const term of terms) deck[lesson][term] ??= { due: 0, reps: 0, lapses: 0 };
  save(deck);
}

/** What to review now: the cards that are due, the most overdue first, then up to ten new words. */
export function due(now = Date.now()): Due[] {
  const all = Object.entries(read()).flatMap(([lesson, cards]) => Object.entries(cards).map(([term, card]) => ({ lesson, term, card })));
  const seen = all.filter(({ card }) => card.reps > 0 && card.due <= now).sort((a, b) => a.card.due - b.card.due);
  return [...seen, ...all.filter(({ card }) => card.reps === 0).slice(0, NEW)];
}

/** When the next card comes due, if any is waiting. */
export function nextDue(now = Date.now()): number | undefined {
  const times = Object.values(read()).flatMap((cards) => Object.values(cards).filter((c) => c.reps > 0 && c.due > now).map((c) => c.due));
  return times.length > 0 ? Math.min(...times) : undefined;
}

export const isEmpty = () => Object.values(read()).every((cards) => Object.keys(cards).length === 0);

export function rate({ lesson, term }: Due, rating: Rating): Card {
  const deck = read();
  deck[lesson] ??= {};
  const card = review(deck[lesson][term] ?? { due: 0, reps: 0, lapses: 0 }, rating, Date.now());
  deck[lesson][term] = card;
  save(deck);
  return card;
}

/** "10 min", "3 días", "2 meses": how long until a moment. */
export function until(when: number, now = Date.now()): string {
  const minutes = Math.max(1, Math.round((when - now) / 60_000));
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return hours === 1 ? "1 hora" : `${hours} horas`;
  const days = Math.round(hours / 24);
  if (days < 60) return days === 1 ? "1 día" : `${days} días`;
  const months = Math.round(days / 30);
  if (months < 24) return `${months} meses`;
  return `${Math.round(days / 365)} años`;
}
