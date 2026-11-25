// Progress lives in this browser (localStorage). With an account, scripts/account.ts copies it to the API and back.
// Storage can be blocked: never throw.
const KEY = "free-english:progress:v1";

export type Kind = "heard" | "passed";
export type Progress = Record<Kind, Record<string, string[]>>;

export function readProgress(): Progress {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) ?? "{}");
    return { heard: raw.heard ?? {}, passed: raw.passed ?? {} };
  } catch {
    return { heard: {}, passed: {} };
  }
}

export function count(kind: Kind, lesson: string): number {
  return (readProgress()[kind][lesson] ?? []).length;
}

export function has(kind: Kind, lesson: string, id: string): boolean {
  return (readProgress()[kind][lesson] ?? []).includes(id);
}

export function mark(kind: Kind, lesson: string, id: string): void {
  const progress = readProgress();
  const done = new Set(progress[kind][lesson] ?? []);
  if (done.has(id)) return;
  done.add(id);
  progress[kind][lesson] = [...done];
  save(progress);
  document.dispatchEvent(new CustomEvent("free-english:progress", { detail: { kind, lesson, id } }));
}

/** Replace the whole progress (after merging it with the account) and repaint. */
export function replaceProgress(progress: Progress): void {
  save(progress);
  document.dispatchEvent(new CustomEvent("free-english:progress"));
}

function save(progress: Progress): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(progress));
  } catch {
    // Private window or blocked storage: the session still works, it just is not remembered.
  }
}
