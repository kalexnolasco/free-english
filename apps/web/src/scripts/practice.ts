// Free practice with a lesson's phrases, as many times as you like: a dictation (hear it, write it) and the phrase in
// pieces to put in order. It counts for nothing; the lesson's tests (exercise.ts) are what count. Styles: lesson.css.
import { h, type Lesson } from "./course";
import { hush, noVoice, say } from "./voice";

interface Phrase {
  en: string;
  es: string;
  pieces: string[];
}

/** The lesson's example sentences, the ones the bench takes apart. */
function phrases(lesson: Lesson): Phrase[] {
  return lesson.vocabulary
    .filter((item) => item.example && item.example.trim().split(/\s+/).length >= 3)
    .map((item) => {
      const en = item.example!.trim();
      const parts = item.breakdown.map((part) => part.en.trim()).filter(Boolean);
      // The bench's pieces when they make up the phrase; its words otherwise.
      const pieces = parts.length >= 3 && parts.join(" ") === en ? parts : en.split(/\s+/);
      return { en, es: item.example_translations.es ?? "", pieces };
    });
}

/** Words as a learner would type them: no capitals, no punctuation, one kind of apostrophe. */
const words = (text: string) =>
  text
    .toLowerCase()
    .replace(/[’‘`´]/g, "'")
    .replace(/[^\p{L}\p{N}' -]/gu, " ")
    .split(/[\s-]+/)
    .filter(Boolean);

function shuffled<T>(list: T[]): T[] {
  const copy = [...list];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

/** A random order of the phrases that starts over, reshuffled, when it runs out. */
function deck(list: Phrase[]): () => Phrase {
  let left: Phrase[] = [];
  return () => {
    if (left.length === 0) left = shuffled(list);
    return left.pop()!;
  };
}

/** Recorded voice when the lesson has it, the device's voice otherwise. */
function speaker(lesson: Lesson, where: HTMLElement) {
  let player: HTMLAudioElement | null = null;
  const fail = () => {
    if (!where.querySelector(".no-voice")) where.append(noVoice());
  };
  const stop = () => {
    hush();
    player?.pause();
    player = null;
  };
  const voice = (text: string, slow: boolean) =>
    say({ text, lang: "en-US", slow, onstart: () => where.querySelector(".no-voice")?.remove(), onfail: fail });
  return {
    stop,
    play(text: string, slow = false) {
      stop();
      const src = lesson.audio.us?.[text];
      if (!src) return voice(text, slow);
      const clip = new Audio(`/${src}`);
      player = clip;
      clip.preservesPitch = true;
      clip.playbackRate = slow ? 0.7 : 1;
      clip.onerror = () => player === clip && voice(text, slow);
      clip.play().catch(() => {});
    },
  };
}

function dictation(lesson: Lesson, list: Phrase[]): HTMLElement {
  const next = deck(list);
  let phrase = next();
  const field = h("input", {
    type: "text",
    lang: "en",
    autocomplete: "off",
    autocapitalize: "off",
    spellcheck: "false",
    placeholder: "Escribe lo que oyes",
    "aria-label": "Lo que oyes, en inglés",
  });
  const result = h("div", { class: "result", "aria-live": "polite" });
  const form = h(
    "form",
    { class: "drill dictation" },
    h("p", { class: "label" }, "Dictado"),
    h("p", { class: "how" }, "Escucha la frase y escríbela. Puedes oírla las veces que quieras."),
    h(
      "div",
      { class: "actions" },
      h("button", { type: "button", class: "pill primary", "data-act": "hear" }, "Escuchar"),
      h("button", { type: "button", class: "pill", "data-act": "slow" }, "Despacio"),
    ),
    field,
    h(
      "div",
      { class: "actions" },
      h("button", { type: "submit", class: "pill primary" }, "Comprobar"),
      h("button", { type: "button", class: "pill", "data-act": "show" }, "Ver la frase"),
      h("button", { type: "button", class: "pill", "data-act": "next" }, "Otra frase"),
    ),
    result,
  );
  const voice = speaker(lesson, result);

  /** The right phrase, word by word: what you wrote right, wrong or left out. */
  function compare(written: string) {
    const wrote = words(written);
    const right = phrase.en.split(/\s+/);
    let good = 0;
    const marked = right.map((word, index) => {
      const ok = words(word).join(" ") === (wrote[index] ?? "");
      if (ok) good += 1;
      return h("span", { class: ok ? "ok" : "miss" }, word);
    });
    const all = good === right.length && wrote.length === right.length;
    form.dataset.result = all ? "pass" : "fail";
    result.replaceChildren(
      h("p", { class: "verdict" }, all ? "¡Perfecto!" : `${good} de ${right.length} palabras en su sitio.`),
      h("p", { class: "answer", lang: "en" }, ...marked.flatMap((word, i) => (i ? [" ", word] : [word]))),
      h("p", { class: "es" }, phrase.es),
    );
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (field.value.trim()) compare(field.value);
    field.blur();
  });
  form.addEventListener("click", (event) => {
    const act = (event.target as HTMLElement).closest<HTMLButtonElement>("button")?.dataset.act;
    if (act === "hear" || act === "slow") voice.play(phrase.en, act === "slow");
    if (act === "show") compare(field.value);
    if (act === "next") {
      phrase = next();
      field.value = "";
      delete form.dataset.result;
      result.replaceChildren();
      voice.play(phrase.en);
    }
  });
  return form;
}

function ordering(lesson: Lesson, list: Phrase[]): HTMLElement {
  const next = deck(list);
  const hint = h("p", { class: "es" });
  const line = h("div", { class: "line", "aria-label": "Tu frase" });
  const bank = h("div", { class: "bank", "aria-label": "Piezas por colocar" });
  const result = h("div", { class: "result", "aria-live": "polite" });
  const box = h(
    "div",
    { class: "drill ordering" },
    h("p", { class: "label" }, "Ordena las piezas"),
    h("p", { class: "how" }, "Toca las piezas en orden para formar la frase. Toca una pieza colocada para quitarla."),
    hint,
    line,
    bank,
    h(
      "div",
      { class: "actions" },
      h("button", { type: "button", class: "pill", "data-act": "clear" }, "Empezar de nuevo"),
      h("button", { type: "button", class: "pill", "data-act": "next" }, "Otra frase"),
    ),
    result,
  );
  const voice = speaker(lesson, result);
  let phrase = next();

  const chip = (text: string) => h("button", { type: "button", class: "chip", lang: "en" }, text);

  function deal() {
    let order = shuffled(phrase.pieces);
    for (let tries = 0; tries < 5 && order.join(" ") === phrase.pieces.join(" "); tries++) order = shuffled(phrase.pieces);
    hint.textContent = phrase.es;
    line.replaceChildren();
    bank.replaceChildren(...order.map(chip));
    result.replaceChildren();
    delete box.dataset.result;
  }

  function check() {
    if (bank.children.length > 0) return;
    const built = [...line.children].map((piece) => piece.textContent).join(" ");
    const all = words(built).join(" ") === words(phrase.en).join(" ");
    box.dataset.result = all ? "pass" : "fail";
    result.replaceChildren(h("p", { class: "verdict" }, all ? "¡Correcto!" : "Casi. Toca una pieza para quitarla y prueba otra vez."));
    if (all) voice.play(phrase.en);
  }

  box.addEventListener("click", (event) => {
    const target = (event.target as HTMLElement).closest<HTMLButtonElement>("button");
    if (!target) return;
    if (target.classList.contains("chip")) {
      if (box.dataset.result === "pass") return;
      (target.parentElement === bank ? line : bank).append(target);
      result.replaceChildren();
      delete box.dataset.result;
      return check();
    }
    if (target.dataset.act === "clear") {
      bank.append(...line.children);
      result.replaceChildren();
      delete box.dataset.result;
    }
    if (target.dataset.act === "next") {
      phrase = next();
      deal();
    }
  });
  deal();
  return box;
}

/** The practice section of a lesson, or nothing when the lesson has no example sentences. */
export function renderPractice(lesson: Lesson): HTMLElement | null {
  const list = phrases(lesson);
  if (list.length === 0) return null;
  return h(
    "section",
    { class: "practice" },
    h("h2", {}, "Práctica libre"),
    h("p", { class: "muted" }, "Con las frases de esta lección, tantas veces como quieras. No cuenta para las pruebas."),
    dictation(lesson, list),
    ordering(lesson, list),
  );
}
