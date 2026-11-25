"""Text-to-speech through OpenRouter (one key for every model): POST /api/v1/audio/speech, OpenAI-compatible.

The key is read from the OPENROUTER_API_KEY environment variable or from a file (default
~/.config/openrouter/key, override with FREE_ENGLISH_OPENROUTER_KEY_FILE). It is never printed, logged or put in argv.
Prices are per character of input text, taken from OpenRouter's model list on 2026-11-25; check
https://openrouter.ai/models?output_modalities=speech before a big run.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

ENDPOINT = "https://openrouter.ai/api/v1/audio/speech"
KEY_FILE = Path.home() / ".config" / "openrouter" / "key"


@dataclass(frozen=True, slots=True)
class SpeechModel:
    id: str
    usd_per_char: float
    voices: dict[str, str]  # accent -> voice name


# Cheapest first. The default is ElevenLabs Multilingual v2: clear, steady narration (about 0.24 USD per accent for
# the whole A1 course). Kokoro is the budget option. Voice names checked against OpenRouter's list on 2026-11-25.
MODELS = {
    "kokoro": SpeechModel("hexgrad/kokoro-82m", 0.00000099, {"us": "af_heart", "uk": "bf_emma"}),
    "mai-flash": SpeechModel("microsoft/mai-voice-2.1-flash", 0.000015, {"us": "en-US-Harper:MAI-Voice-2.1-Flash", "uk": "en-GB-Emily:MAI-Voice-2.1-Flash"}),
    "eleven-turbo": SpeechModel("elevenlabs/eleven-turbo-v2.5", 0.00004, {"us": "sarah", "uk": "alice"}),
    "eleven": SpeechModel("elevenlabs/eleven-multilingual-v2", 0.00008, {"us": "sarah", "uk": "alice"}),
}
MODEL_DEFAULT = "eleven"


class MissingKey(RuntimeError):
    """No OpenRouter key in the environment or the key file."""


def read_key(env: dict[str, str] | None = None) -> str:
    env = os.environ if env is None else env
    if env.get("OPENROUTER_API_KEY"):
        return env["OPENROUTER_API_KEY"].strip()
    path = Path(env.get("FREE_ENGLISH_OPENROUTER_KEY_FILE") or KEY_FILE)
    try:
        key = path.read_text(encoding="utf-8").strip()
    except OSError:
        key = ""
    if not key:
        raise MissingKey(f"no OpenRouter key: set OPENROUTER_API_KEY or write it to {path} (mode 0600)")
    return key


def voice_id(model: str, accent: str) -> str:
    """The clip voice used in object-store keys: changing model or voice gives new files."""
    spec = MODELS[model]
    return f"{spec.id}:{spec.voices[accent]}"


def estimate(characters: int, model: str) -> float:
    return characters * MODELS[model].usd_per_char


class OpenRouterProvider:
    """Synthesizes MP3 through OpenRouter. `voice` is a `voice_id()` string."""

    name = "openrouter"

    def __init__(self, key: str | None = None, *, timeout: float = 60, opener: Callable = urllib.request.urlopen) -> None:
        self._key = key if key is not None else read_key()
        self._timeout = timeout
        self._open = opener

    def __repr__(self) -> str:  # never show the key
        return "OpenRouterProvider()"

    def synthesize(self, text: str, *, voice: str) -> bytes:
        model, _, name = voice.partition(":")
        body = json.dumps({"model": model, "input": text, "voice": name, "response_format": "mp3"}).encode()
        request = urllib.request.Request(
            ENDPOINT,
            data=body,
            method="POST",
            headers={"Authorization": f"Bearer {self._key}", "Content-Type": "application/json"},
        )
        try:
            with self._open(request, timeout=self._timeout) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(f"OpenRouter TTS failed ({error.code}) for {text!r}: {detail}") from None
