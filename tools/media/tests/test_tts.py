from pathlib import Path

from free_english_media.cli import main
from free_english_media.tts import Clip, DryRunProvider, plan, render

GREETINGS = Path(__file__).resolve().parents[3] / "content" / "lessons" / "a1" / "greetings.md"


def test_plan_lists_terms_and_examples_once():
    clips = plan(GREETINGS)
    texts = [clip.text for clip in clips]
    assert texts[0] == "hello"
    assert "Hello, I'm Sam." in texts
    assert len(texts) == len(set(texts))
    assert all(clip.lesson_id == "a1-greetings" for clip in clips)


def test_keys_are_stable_and_content_addressed():
    a = Clip("a1-greetings", "Hello!", "en-default")
    assert a.key == Clip("a1-greetings", "Hello!", "en-default").key
    assert a.key != Clip("a1-greetings", "Hello!", "en-other").key
    assert a.key.startswith("audio/a1-greetings/hello-")
    assert a.key.endswith(".mp3")


def test_dry_run_writes_nothing(tmp_path):
    keys = render(plan(GREETINGS), DryRunProvider(), tmp_path)
    assert keys
    assert not any(tmp_path.iterdir())


def test_render_writes_audio_from_a_provider(tmp_path):
    class Fake:
        name = "fake"

        def synthesize(self, text: str, *, voice: str) -> bytes:
            return text.encode()

    clip = Clip("a1-greetings", "hi", "v")
    render([clip], Fake(), tmp_path)
    assert (tmp_path / clip.key).read_bytes() == b"hi"


def test_cli_dry_run(capsys):
    assert main([str(GREETINGS)]) == 0
    out = capsys.readouterr().out
    assert "audio/a1-greetings/hello-" in out
