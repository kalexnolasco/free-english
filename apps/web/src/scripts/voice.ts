// The voice for a phrase with no recorded clip: the phone's own one in the Android app (VoicePlugin.java, because
// Android's WebView has no Web Speech API) and the browser's everywhere else.
import { h } from "./course";

export interface Say {
  text: string;
  lang: string; // "en-US" or "en-GB"
  slow?: boolean;
  onstart?: () => void;
  /** The character being said, when the voice reports it. */
  onat?: (index: number) => void;
  onend?: () => void;
  /** No English voice, or it failed. Never called because another phrase cut this one. */
  onfail?: () => void;
}

interface NativeVoice {
  speak(options: { id: string; text: string; lang: string; rate: number }): Promise<void>;
  stop(): Promise<void>;
  settings(): Promise<void>;
  addListener(event: "start" | "range", listener: (data: { id: string; start?: number }) => void): unknown;
}

const native = (window as unknown as { Capacitor?: { Plugins?: { Voice?: NativeVoice } } }).Capacitor?.Plugins?.Voice;
const synth = "speechSynthesis" in window ? window.speechSynthesis : null;
let turn = 0;
let saying: { id: string; what: Say } | null = null;

native?.addListener("start", ({ id }) => saying?.id === id && saying.what.onstart?.());
native?.addListener("range", ({ id, start }) => saying?.id === id && saying.what.onat?.(start ?? 0));

/** Stop whatever is being said; its callbacks never fire again. */
export function hush(): void {
  turn += 1;
  saying = null;
  void native?.stop().catch(() => {});
  synth?.cancel();
}

export function say(what: Say): void {
  hush();
  const mine = turn;
  const now = (act?: () => void) => () => {
    if (mine === turn) act?.();
  };
  if (native) {
    const id = `${Date.now()}-${mine}`;
    saying = { id, what };
    native.speak({ id, text: what.text, lang: what.lang, rate: what.slow ? 0.6 : 0.95 }).then(now(what.onend), now(what.onfail));
    return;
  }
  if (!synth) return what.onfail?.();
  const utterance = new SpeechSynthesisUtterance(what.text);
  const voices = synth.getVoices();
  const voice = voices.find((v) => v.lang.replace("_", "-") === what.lang) ?? voices.find((v) => v.lang.startsWith("en"));
  if (voice) utterance.voice = voice;
  utterance.lang = what.lang;
  utterance.rate = what.slow ? 0.6 : 0.95;
  utterance.onstart = now(what.onstart);
  utterance.onboundary = (event) => now(() => what.onat?.(event.charIndex))();
  utterance.onend = now(what.onend);
  utterance.onerror = now(what.onfail);
  synth.speak(utterance);
}

/** What to show where a phrase could not be said: in the app, with the way to install a voice. */
export function noVoice(): HTMLElement {
  const note = h("p", { class: "no-voice", role: "status" }, native ? "Tu móvil no tiene voz en inglés. " : "Este navegador no tiene voz en inglés.");
  if (native) {
    const button = h("button", { type: "button", class: "pill" }, "Instalar la voz");
    button.addEventListener("click", () => {
      native.settings().catch(() => (note.textContent = "Busca «síntesis de voz» en los ajustes de tu móvil e instala el inglés."));
    });
    note.append(button);
  }
  return note;
}
