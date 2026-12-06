// The course comes from the API (apps/api, course.py): the plan, each lesson and its drawings. A lesson added on the
// server shows up here with no rebuild. The service worker keeps the last answers, so a page seen once opens offline.
// The Android app (apps/android) is built with PUBLIC_COURSE_URL set to a snapshot of those answers shipped inside it
// (tools/app/snapshot.py), so the whole course works with no connection and no server.
import { API } from "./account";

const SNAPSHOT = (import.meta.env.PUBLIC_COURSE_URL ?? "").replace(/\/$/, "");
/** Where a course answer lives: the API, or the snapshot's file for the same path (/lessons/x -> /lessons/x.json). */
function courseUrl(path: string): string | null {
  if (SNAPSHOT) return `${SNAPSHOT}${path}${path.endsWith(".svg") ? "" : ".json"}`;
  return API ? `${API}${path}` : null;
}

export interface Part {
  en: string;
  es: string;
}
export interface Item {
  term: string;
  translations: Record<string, string>;
  example?: string | null;
  example_translations: Record<string, string>;
  breakdown: Part[];
  image?: string | null;
}
export type Exercise =
  | { id: string; type: "multiple_choice"; prompt: string; options: string[]; answer: string }
  | { id: string; type: "fill_in" | "translate"; prompt: string; answer: string; accept: string[] };
export interface Summary {
  id: string;
  title: string;
  level: string;
  order: number;
  summary: string;
}
export interface Lesson extends Summary {
  objectives: string[];
  vocabulary: Item[];
  exercises: Exercise[];
  license: string;
  authors: string[];
  body_html: string;
  audio: Record<string, Record<string, string>>;
  next: Summary | null;
}
export interface Entry {
  id: string;
  month: number;
  month_title: string;
  title: string;
  title_es: string;
  lesson?: string | null;
  level?: string | null;
  written: boolean;
}
export type Catalogue = Record<string, { en: string; es: string; group: string }>;

async function get<T>(path: string): Promise<T> {
  const url = courseUrl(path);
  if (!url) throw new Error("no API");
  const reply = await fetch(url);
  if (!reply.ok) throw new Error(`${reply.status}`);
  return reply.json() as Promise<T>;
}

export const getLesson = (id: string) => get<Lesson>(`/lessons/${encodeURIComponent(id)}`);
export const getLessons = () => get<Summary[]>("/lessons");
export const getCatalogue = () => get<Catalogue>("/pictograms");
let plan: Promise<Entry[]> | undefined;
export const getCurriculum = () => (plan ??= get<Entry[]>("/curriculum"));

export const lessonUrl = (id: string) => `/leccion/?id=${encodeURIComponent(id)}`;
export const fig = (order: number) => String(order).padStart(2, "0");

/** Build an element: text children are always text, never HTML. */
export function h<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  attrs: Record<string, string | number | boolean | undefined | null> = {},
  ...children: (Node | string | null | undefined | false)[]
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs)) {
    if (value === undefined || value === null || value === false) continue;
    if (name === "class") node.className = String(value);
    else node.setAttribute(name, value === true ? "" : String(value));
  }
  for (const child of children) if (child !== null && child !== undefined && child !== false) node.append(child);
  return node;
}

/** A drawing inlined so it takes the theme's colours (its own <style> is dropped; classes pg-* live in Base.astro). */
export function picto(name: string): HTMLElement {
  const holder = h("span", { class: "picto", "aria-hidden": "true" });
  const url = courseUrl(`/pictograms/${encodeURIComponent(name)}.svg`);
  if (url)
    fetch(url)
      .then((reply) => (reply.ok ? reply.text() : ""))
      .then((svg) => {
        const doc = new DOMParser().parseFromString(svg, "image/svg+xml");
        const root = doc.documentElement;
        if (root.nodeName !== "svg") return holder.remove();
        root.querySelectorAll("style, script, foreignObject").forEach((node) => node.remove());
        holder.append(document.importNode(root, true));
      })
      .catch(() => holder.remove());
  return holder;
}

/** What to show when the API does not answer (no network and nothing cached yet). */
export function unavailable(where: HTMLElement, what = "la lección"): void {
  where.replaceChildren(
    h(
      "div",
      { class: "load-error" },
      h("p", {}, `No he podido cargar ${what}.`),
      h("p", { class: "muted" }, "Comprueba la conexión y vuelve a intentarlo. Lo que ya abriste antes se ve sin conexión."),
    ),
  );
}
