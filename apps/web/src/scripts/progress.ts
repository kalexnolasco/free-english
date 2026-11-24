// Progress lives in this browser only (localStorage) until the API stores it. Storage can be blocked: never throw.
const KEY = "free-english:progress:v1";

export type Kind = "heard" | "passed";
type Progress = Record<Kind, Record<string, string[]>>;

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
  try {
    localStorage.setItem(KEY, JSON.stringify(progress));
  } catch {
    // Private window or blocked storage: the session still works, it just is not remembered.
  }
  document.dispatchEvent(new CustomEvent("free-english:progress"));
}
