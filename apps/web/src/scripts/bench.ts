// The bench: one lesson's phrases as parts you can play, slow down and take apart.
// The voice is recorded audio (content/audio.json, made by tools/media through OpenRouter) when the file exists,
// and the browser's own voice (Web Speech API) otherwise. Styles: styles/lesson.css.
import { fig, h, picto, type Lesson } from "./course";
import { count, has, mark } from "./progress";

/** The bench's DOM for one lesson; call setupBench on it once it is in the page. */
export function renderBench(lesson: Lesson, heading: "h1" | "h2" = "h1"): HTMLElement {
  const items = lesson.vocabulary;
  const clip = (accent: string, text: string) => lesson.audio[accent]?.[text];
  const pieces = items.map((item, index) => {
    const example = item.example ?? item.term;
    let offset = 0;
    const parts = (item.breakdown.length > 0 ? item.breakdown : [{ en: example, es: "" }]).map((part) => {
      const start = offset;
      offset += part.en.length + 1;
      return h(
        "span",
        { class: "part", "data-start": start },
        h("span", { class: "en" }, part.en),
        part.es ? h("span", { class: "gloss es", lang: "es" }, part.es) : null,
      );
    });
    return h(
      "article",
      {
        class: "piece",
        "data-term": item.term,
        "data-example": example,
        "data-us-term": clip("us", item.term),
        "data-uk-term": clip("uk", item.term),
        "data-us-example": clip("us", example),
        "data-uk-example": clip("uk", example),
        hidden: index !== 0,
      },
      h(
        "div",
        { class: "top" },
        h(
          "div",
          {},
          h("p", { class: "label" }, `Pieza ${index + 1} de ${items.length}`),
          h("p", { class: "term", lang: "en" }, item.term),
          h("p", { class: "term-es es" }, item.translations.es ?? ""),
        ),
        item.image ? picto(item.image) : null,
      ),
      h("p", { class: "sentence", lang: "en" }, ...parts),
      item.example_translations.es ? h("p", { class: "sentence-es es" }, item.example_translations.es) : null,
    );
  });
  const button = (act: string, text: string, extra: Record<string, string> = {}) =>
    h("button", { type: "button", class: act === "say-example" ? "pill primary" : "pill", "data-act": act, ...extra }, text);
  return h(
    "section",
    { class: "bench", "data-lesson": lesson.id, "data-total": items.length, "data-tests": lesson.exercises.length },
    h(
      "header",
      { class: "head" },
      h(
        "div",
        { class: "title" },
        h(heading, { class: "name" }, h("span", { class: "label fig" }, `Fig. ${fig(lesson.order)}`), " ", h("span", { lang: "en" }, lesson.title)),
        h("p", { class: "summary" }, lesson.summary),
      ),
      h(
        "dl",
        { class: "readout" },
        h("div", {}, h("dt", { class: "label" }, "Piezas"), h("dd", {}, h("span", { "data-heard": true }, "0"), `/${items.length}`)),
        h("div", {}, h("dt", { class: "label" }, "Pruebas"), h("dd", {}, h("span", { "data-passed": true }, "0"), `/${lesson.exercises.length}`)),
        h("div", {}, h("dt", { class: "label" }, "Estado"), h("dd", { class: "state", "data-state": true, "aria-live": "polite" }, "En espera")),
      ),
    ),
    h(
      "div",
      { class: "body" },
      h(
        "div",
        { class: "controls", role: "group", "aria-label": "Herramientas del banco" },
        button("say-example", "Escuchar la frase"),
        button("say-term", "Escuchar la palabra"),
        button("slow", "Despacio", { "aria-pressed": "false" }),
        button("explode", "Despiece", { "aria-pressed": "false" }),
        button("cover", "Tapar el español", { "aria-pressed": "false" }),
        button("accent", "Acento: EE. UU.", { "aria-label": "Cambiar el acento de la voz" }),
      ),
      h("div", { class: "stage" }, ...pieces, h("div", { class: "step" }, button("prev", "Anterior"), button("next", "Siguiente"))),
    ),
    h(
      "ol",
      { class: "tray", "aria-label": "Piezas de la lección" },
      ...items.map((item, index) =>
        h(
          "li",
          {},
          h(
            "button",
            { type: "button", "data-index": index, "aria-pressed": index === 0 ? "true" : "false" },
            h("span", { class: "label" }, String(index + 1).padStart(2, "0")),
            h("span", { lang: "en" }, item.term),
            h("span", { class: "lamp", "aria-hidden": "true" }),
          ),
        ),
      ),
    ),
  );
}

const ACCENTS = [
  { key: "us", lang: "en-US", label: "Acento: EE. UU." },
  { key: "uk", lang: "en-GB", label: "Acento: Reino Unido" },
];

export function setupBench(bench: HTMLElement): void {
  const lesson = bench.dataset.lesson ?? "";
  const pieces = [...bench.querySelectorAll<HTMLElement>(".piece")];
  const tabs = [...bench.querySelectorAll<HTMLButtonElement>(".tray button")];
  const state = bench.querySelector<HTMLElement>("[data-state]");
  const synth = "speechSynthesis" in window ? window.speechSynthesis : null;
  let current = 0;
  let slow = false;
  let accent = 0;
  let player: HTMLAudioElement | null = null;

  const setState = (text: string, kind = "") => {
    if (!state) return;
    state.textContent = text;
    state.dataset.kind = kind;
  };
  const idle = () => {
    bench.querySelectorAll(".part.on").forEach((part) => part.classList.remove("on"));
    setState(bench.classList.contains("is-exploded") ? "Despiece" : "En espera");
  };

  function paint() {
    const heard = bench.querySelector("[data-heard]");
    const passed = bench.querySelector("[data-passed]");
    if (heard) heard.textContent = String(count("heard", lesson));
    if (passed) passed.textContent = String(count("passed", lesson));
    tabs.forEach((tab, index) => tab.classList.toggle("done", has("heard", lesson, pieces[index].dataset.term ?? "")));
  }

  function stop() {
    synth?.cancel();
    if (player) {
      player.pause();
      player = null;
    }
  }

  function show(index: number) {
    current = (index + pieces.length) % pieces.length;
    stop();
    pieces.forEach((piece, i) => (piece.hidden = i !== current));
    tabs.forEach((tab, i) => tab.setAttribute("aria-pressed", String(i === current)));
    idle();
  }

  // Light the part being said: recorded audio has no word timing, so it is spread by text length over the clip.
  function follow(audioEl: HTMLAudioElement, text: string, parts: HTMLElement[]) {
    audioEl.ontimeupdate = () => {
      if (!audioEl.duration || parts.length === 0) return;
      const at = (audioEl.currentTime / audioEl.duration) * text.length;
      let active: HTMLElement | undefined;
      for (const part of parts) if (Number(part.dataset.start) <= at) active = part;
      parts.forEach((part) => part.classList.toggle("on", part === active));
    };
  }

  function play(kind: "term" | "example", parts: HTMLElement[] = []) {
    const piece = pieces[current];
    const text = (kind === "term" ? piece.dataset.term : piece.dataset.example) ?? "";
    const src = piece.dataset[`${ACCENTS[accent].key}${kind === "term" ? "Term" : "Example"}`];
    stop();
    if (!src) return speak(text, parts);
    const term = piece.dataset.term ?? "";
    const clip = new Audio(`/${src}`);
    player = clip;
    clip.preservesPitch = true;
    clip.playbackRate = slow ? 0.7 : 1;
    clip.onplay = () => setState(slow ? "Sonando, despacio" : "Sonando", "live");
    follow(clip, text, parts);
    clip.onended = () => {
      mark("heard", lesson, term);
      idle();
    };
    clip.onerror = () => {
      if (player === clip) speak(text, parts); // file missing (not rendered yet): fall back to the browser voice
    };
    clip.play().catch(() => {});
  }

  function speak(text: string, parts: HTMLElement[] = []) {
    const term = pieces[current].dataset.term ?? "";
    if (!synth) return setState("Sin audio para esta pieza", "fail");
    synth.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    const lang = ACCENTS[accent].lang;
    const voices = synth.getVoices();
    const voice = voices.find((v) => v.lang.replace("_", "-") === lang) ?? voices.find((v) => v.lang.startsWith("en"));
    if (voice) utterance.voice = voice;
    utterance.lang = lang;
    utterance.rate = slow ? 0.6 : 0.95;
    utterance.onstart = () => setState(slow ? "Sonando, despacio" : "Sonando", "live");
    utterance.onboundary = (event) => {
      let active: HTMLElement | undefined;
      for (const part of parts) if (Number(part.dataset.start) <= event.charIndex) active = part;
      parts.forEach((part) => part.classList.toggle("on", part === active));
    };
    utterance.onend = () => {
      mark("heard", lesson, term);
      idle();
    };
    utterance.onerror = (event) => {
      if (event.error !== "canceled" && event.error !== "interrupted") setState("Este navegador no tiene voz en inglés", "fail");
    };
    synth.speak(utterance);
  }

  bench.addEventListener("click", (event) => {
    const target = (event.target as HTMLElement).closest<HTMLButtonElement>("button");
    if (!target) return;
    if (target.dataset.index) return show(Number(target.dataset.index));
    const piece = pieces[current];
    switch (target.dataset.act) {
      case "say-example":
        return play("example", [...piece.querySelectorAll<HTMLElement>(".part")]);
      case "say-term":
        return play("term");
      case "slow":
        slow = !slow;
        return target.setAttribute("aria-pressed", String(slow));
      case "explode":
        target.setAttribute("aria-pressed", String(bench.classList.toggle("is-exploded")));
        return idle();
      case "cover":
        return target.setAttribute("aria-pressed", String(bench.classList.toggle("is-covered")));
      case "accent":
        accent = (accent + 1) % ACCENTS.length;
        target.textContent = ACCENTS[accent].label;
        return;
      case "prev":
        return show(current - 1);
      case "next":
        return show(current + 1);
    }
  });

  paint();
  document.addEventListener("free-english:progress", paint);
}
