// The last lesson opened in this browser, for "seguir" on the home page. Storage can be blocked: never throw.
const KEY = "free-english:last:v1";

export function remember(lesson: string): void {
  try {
    localStorage.setItem(KEY, lesson);
  } catch {
    // Not remembered, nothing else breaks.
  }
}

export function lastLesson(): string | null {
  try {
    return localStorage.getItem(KEY);
  } catch {
    return null;
  }
}
