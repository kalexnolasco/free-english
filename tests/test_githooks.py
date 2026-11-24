"""The pre-commit hook stops secrets: run it in a throwaway repo with fake, assembled-at-runtime values."""

import shutil
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / ".githooks" / "pre-commit"

pytestmark = pytest.mark.skipif(shutil.which("git") is None or shutil.which("bash") is None, reason="needs git and bash")


def run_hook(tmp_path: Path, files: dict[str, str]) -> subprocess.CompletedProcess:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "-f", *files], check=True)
    return subprocess.run(["bash", str(HOOK)], cwd=tmp_path, capture_output=True, text=True, check=False)


FAKE_KEY = "-----BEGIN OPENSSH " + "PRIVATE KEY-----\nAAAA\n"
FAKE_TOKEN = "gh" + "p_" + "x" * 36
FAKE_AWS = "AKIA" + "A" * 16
FAKE_ANTHROPIC = "sk-" + "ant-" + "y" * 40


@pytest.mark.parametrize("text", [FAKE_KEY, f"token = {FAKE_TOKEN}\n", f"id={FAKE_AWS}\n", f"KEY={FAKE_ANTHROPIC}\n"])
def test_blocks_secrets(tmp_path, text):
    result = run_hook(tmp_path, {"config.txt": text})
    assert result.returncode == 1
    assert "config.txt" in result.stderr
    assert text.strip() not in result.stderr + result.stdout  # never echoes the value


def test_blocks_env_file_but_allows_example(tmp_path):
    assert run_hook(tmp_path, {".env": "A=1\n"}).returncode == 1


def test_allows_clean_files(tmp_path):
    assert run_hook(tmp_path, {"notes.md": "hello\n", ".env.example": "A=change-me\n"}).returncode == 0
