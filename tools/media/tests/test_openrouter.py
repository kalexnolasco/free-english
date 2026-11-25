import io
import json
from pathlib import Path

import pytest

from free_english_media.cli import main
from free_english_media.openrouter import MODELS, MissingKey, OpenRouterProvider, estimate, read_key, voice_id
from free_english_media.tts import Clip, render

GREETINGS = Path(__file__).resolve().parents[3] / "content" / "lessons" / "a1" / "greetings.md"


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_provider_posts_an_openai_style_request():
    seen = {}

    def opener(request, timeout):
        seen["url"] = request.full_url
        seen["body"] = json.loads(request.data)
        seen["auth"] = request.get_header("Authorization")
        return FakeResponse(b"ID3audio")

    provider = OpenRouterProvider("test-key", opener=opener)
    audio = provider.synthesize("Hello!", voice=voice_id("kokoro", "uk"))
    assert audio == b"ID3audio"
    assert seen["url"].endswith("/api/v1/audio/speech")
    assert seen["body"] == {"model": "hexgrad/kokoro-82m", "input": "Hello!", "voice": "bf_emma", "response_format": "mp3"}
    assert seen["auth"] == "Bearer test-key"
    assert "test-key" not in repr(provider)


def test_key_comes_from_env_or_file(tmp_path):
    assert read_key({"OPENROUTER_API_KEY": " k1 "}) == "k1"
    key_file = tmp_path / "key"
    key_file.write_text("k2\n")
    assert read_key({"FREE_ENGLISH_OPENROUTER_KEY_FILE": str(key_file)}) == "k2"
    with pytest.raises(MissingKey):
        read_key({"FREE_ENGLISH_OPENROUTER_KEY_FILE": str(tmp_path / "missing")})


def test_render_never_pays_twice(tmp_path):
    calls = []

    class Counting:
        name = "counting"

        def synthesize(self, text, *, voice):
            calls.append(text)
            return b"x"

    clip = Clip("a1-greetings", "hi", "v")
    render([clip], Counting(), tmp_path)
    render([clip], Counting(), tmp_path)
    assert calls == ["hi"]


def test_estimate_is_per_character():
    assert estimate(1000, "kokoro") == pytest.approx(1000 * MODELS["kokoro"].usd_per_char)


def test_cli_estimate_calls_nothing(capsys):
    assert main([str(GREETINGS), "--estimate"]) == 0
    out = capsys.readouterr().out
    assert "characters" in out and "kokoro" in out


def test_cli_paid_render_needs_yes(tmp_path):
    with pytest.raises(SystemExit):
        main([str(GREETINGS), "--provider", "openrouter", "--out", str(tmp_path)])
