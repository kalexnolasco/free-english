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
