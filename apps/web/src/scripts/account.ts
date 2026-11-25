// The optional account. The API's address is fixed at build time (PUBLIC_API_URL); without it the site has no
// account at all and everything stays in this browser. The session is an HttpOnly cookie the API sets.
import { readProgress, replaceProgress, type Kind, type Progress } from "./progress";

export const API = (import.meta.env.PUBLIC_API_URL ?? "").replace(/\/$/, "");

export interface Account {
  email: string;
  name: string;
  providers: string[];
  created_at: string;
}

export function api(path: string, init: RequestInit = {}): Promise<Response> {
  return fetch(`${API}${path}`, { credentials: "include", ...init });
}

export function postJson(path: string, body: unknown): Promise<Response> {
  return api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}

let current: Promise<Account | null> | undefined;

/** Who is signed in, asked once per page. Offline or without an API: nobody. */
export function whoami(): Promise<Account | null> {
  if (!API) return Promise.resolve(null);
  current ??= api("/me")
    .then((r) => (r.ok ? (r.json() as Promise<Account>) : null))
    .catch(() => null);
  return current;
}

/** Send what this browser has, keep the union the account returns. Nothing is ever removed. */
export async function syncProgress(): Promise<void> {
  const reply = await postJson("/me/progress", readProgress()).catch(() => null);
  if (reply?.ok) replaceProgress((await reply.json()) as Progress);
}

/** Runs on every page: sync on load, then send each new step as it happens. */
export async function startSync(): Promise<void> {
  if (!(await whoami())) return;
  await syncProgress();
  document.addEventListener("free-english:progress", (event) => {
    const detail = (event as CustomEvent<{ kind: Kind; lesson: string; id: string } | null>).detail;
    if (!detail) return;
    postJson("/me/progress", { [detail.kind]: { [detail.lesson]: [detail.id] } }).catch(() => {
      // Offline: the step is in this browser and goes up with the next sync.
    });
  });
}
