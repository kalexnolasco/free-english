// One test, checked in the browser. A pass is remembered in this browser (see progress.ts). Styles: styles/lesson.css.
import { h, type Exercise } from "./course";
import { has, mark } from "./progress";

const KINDS = { multiple_choice: "Elige", fill_in: "Completa", translate: "Traduce al inglés" };

export function renderExercise(exercise: Exercise, lesson: string, number: number): HTMLFormElement {
  const accepted = exercise.type === "multiple_choice" ? [exercise.answer] : [exercise.answer, ...exercise.accept];
  const promptId = `${exercise.id}-prompt`;
  const field =
    exercise.type === "multiple_choice"
      ? h(
          "div",
          { class: "options", role: "radiogroup", "aria-labelledby": promptId },
          ...exercise.options.map((option) =>
            h("label", {}, h("input", { type: "radio", name: exercise.id, value: option, required: true }), h("span", { lang: "en" }, option)),
          ),
        )
      : h("input", {
          type: "text",
          name: exercise.id,
          lang: "en",
          autocomplete: "off",
          autocapitalize: "off",
          spellcheck: "false",
          required: true,
          placeholder: "Escribe en inglés",
          "aria-labelledby": promptId,
        });
  const output = h("output", { "aria-live": "polite" });
  const reveal = h("button", { type: "button", class: "pill", hidden: true }, "Ver la respuesta");
  const form = h(
    "form",
    { class: "test" },
    h("p", { class: "label" }, h("span", { class: "lamp", "aria-hidden": "true" }), ` Prueba ${number} · ${KINDS[exercise.type]}`),
    h("p", { class: "prompt", id: promptId }, exercise.prompt),
    field,
    h("div", { class: "actions" }, h("button", { type: "submit", class: "pill primary" }, "Comprobar"), reveal, output),
  );

  const normal = (text: string) => text.toLowerCase().trim().replace(/\s+/g, " ").replace(/[’‘`´]/g, "'");
  const answers = accepted.map(normal);
  const say = (text: string, result: string) => {
    output.textContent = text;
    form.dataset.result = result;
  };
  if (has("passed", lesson, exercise.id)) say("Superada.", "pass");
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (answers.includes(normal(String(new FormData(form).get(exercise.id) ?? "")))) {
      say("Correcto.", "pass");
      reveal.hidden = true;
      mark("passed", lesson, exercise.id);
      if (field instanceof HTMLInputElement) field.blur(); // puts the phone's keyboard away
    } else {
      say("Todavía no. Prueba otra vez.", "fail");
      reveal.hidden = false;
    }
  });
  reveal.addEventListener("click", () => say(`La respuesta es: ${exercise.answer}`, "shown"));
  return form;
}
