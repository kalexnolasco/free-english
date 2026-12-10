"""One version for the whole app: the release workflow tags vX.Y.Z and every manifest must agree, with a CHANGELOG section."""

import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GRADLE = (ROOT / "apps/android/android/app/build.gradle").read_text(encoding="utf-8")
VERSION = re.search(r'versionName "([^"]+)"', GRADLE)[1]


def test_every_manifest_has_the_same_version():
    found = {
        "pyproject.toml": tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"],
        "apps/api/pyproject.toml": tomllib.loads((ROOT / "apps/api/pyproject.toml").read_text(encoding="utf-8"))["project"]["version"],
        "apps/web/package.json": json.loads((ROOT / "apps/web/package.json").read_text(encoding="utf-8"))["version"],
        "apps/android/package.json": json.loads((ROOT / "apps/android/package.json").read_text(encoding="utf-8"))["version"],
    }
    assert found == dict.fromkeys(found, VERSION), f"build.gradle says {VERSION}"


def test_version_is_semver_and_code_is_positive():
    assert re.fullmatch(r"\d+\.\d+\.\d+", VERSION)
    assert int(re.search(r"versionCode (\d+)", GRADLE)[1]) >= 1


def test_changelog_has_a_section_for_the_version():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [Unreleased]" in changelog
    assert f"## [{VERSION}]" in changelog


def test_play_store_listing_fits_google_s_rules():
    listing = ROOT / "apps/android/store/es-ES"
    for name, limit in {"title": 30, "short_description": 80, "full_description": 4000}.items():
        text = (listing / f"{name}.txt").read_text(encoding="utf-8").strip()
        assert 0 < len(text) <= limit, name
        # Google refuses price words in the name and the short text
        assert name == "full_description" or not re.search(r"\b(free|gratis)\b", text, re.IGNORECASE), name
    code = re.search(r"versionCode (\d+)", GRADLE)[1]
    assert 0 < len((listing / f"changelogs/{code}.txt").read_text(encoding="utf-8").strip()) <= 500


def test_the_app_has_the_name_of_its_listing():
    title = (ROOT / "apps/android/store/es-ES/title.txt").read_text(encoding="utf-8").strip()
    strings = (ROOT / "apps/android/android/app/src/main/res/values/strings.xml").read_text(encoding="utf-8")
    assert f'name="app_name">{title}<' in strings
    assert json.loads((ROOT / "apps/android/capacitor.config.json").read_text(encoding="utf-8"))["appName"] == title


def test_the_app_asks_nothing_of_google_fonts():
    pages = [*(ROOT / "apps/web/public").rglob("*.html"), ROOT / "tools/slides/build.py"]
    assert [p.name for p in pages if "fonts.g" in p.read_text(encoding="utf-8")] == []
