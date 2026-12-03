// The course plan in the side column, month by month, from the API. Only written lessons are links.
import { getCurriculum, h, lessonUrl, unavailable, type Entry } from "./course";
import { count } from "./progress";

const levelOf = (entry: Entry) => entry.level ?? entry.lesson?.split("-")[0]?.toUpperCase() ?? "";

export async function renderSyllabus(where: HTMLElement, current?: string): Promise<void> {
  let entries: Entry[];
  try {
    entries = await getCurriculum();
  } catch {
    return unavailable(where, "el temario");
  }
  const months = [...new Set(entries.map((entry) => entry.month))].sort((a, b) => a - b);
  const ready = entries.filter((entry) => entry.written).length;
  where.replaceChildren(
    h("p", { class: "label count" }, `Temario · ${ready} de ${entries.length} lecciones escritas`),
    ...months.map((month) => {
      const items = entries.filter((entry) => entry.month === month);
      return h(
        "section",
        { class: "month" },
        h("h2", { class: "label" }, h("span", { class: "chip", "aria-hidden": "true" }), ` ${levelOf(items[0])} · Mes ${month} · ${items[0].month_title}`),
        h(
          "ol",
          {},
          ...items.map((entry) => {
            const inner = [
              h("span", { class: "label fig" }, `Fig. ${entry.id}`),
              h("span", { class: "name", lang: "en" }, entry.title),
            ];
            return h(
              "li",
              {},
              entry.written && entry.lesson
                ? h(
                    "a",
                    { href: lessonUrl(entry.lesson), "aria-current": entry.lesson === current ? "page" : undefined },
                    ...inner,
                    h("span", { class: "sub", "data-lesson-state": entry.lesson, "data-base": entry.title_es }, entry.title_es),
                  )
                : h("div", { class: "pending" }, ...inner, h("span", { class: "sub" }, `${entry.title_es} · sin escribir`)),
            );
          }),
        ),
      );
    }),
  );
  paint(where);
}

export function paint(where: ParentNode = document): void {
  where.querySelectorAll<HTMLElement>("[data-lesson-state]").forEach((node) => {
    const heard = count("heard", node.dataset.lessonState ?? "");
    const base = node.dataset.base ?? "";
    node.textContent = heard > 0 ? `${base} · ${heard} ${heard === 1 ? "pieza oída" : "piezas oídas"}` : base;
  });
}
