from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path):
    os.environ["LEARNING_ASSISTANT_DB"] = str(tmp_path / "test.db")
    from backend.app import config

    object.__setattr__(config.settings, "database_path", tmp_path / "test.db")
    from backend.app.main import app

    with TestClient(app) as test_client:
        yield test_client
