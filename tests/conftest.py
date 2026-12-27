"""Tests use their own temporary database, never the real one."""

import os
import tempfile
from pathlib import Path

folder = Path(tempfile.mkdtemp())
os.environ["DATABASE_URL"] = f"sqlite:///{(folder / 'test.db').as_posix()}"
os.environ["SECRET_KEY"] = "only-for-tests-and-long-enough-to-sign"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from scripts.seed import seed  # noqa: E402

PROFILE = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}


@pytest.fixture(scope="session")
def client():
    seed()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def login(client):
    """login(diet="jain") makes a new user and returns their headers."""

    def make_user(**changes):
        response = client.post("/api/eval/token", json=PROFILE | changes)
        assert response.status_code == 200
        return {"Authorization": f"Bearer {response.json()['token']}"}

    return make_user
