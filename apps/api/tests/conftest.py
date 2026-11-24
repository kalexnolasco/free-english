from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from open_english_api.main import app, get_settings
from open_english_api.settings import Settings

REPO_CONTENT = Path(__file__).resolve().parents[3] / "content"


@pytest.fixture
def client() -> TestClient:
    app.dependency_overrides[get_settings] = lambda: Settings(content_dir=REPO_CONTENT)
    yield TestClient(app)
    app.dependency_overrides.clear()
