import os
from pathlib import Path
from uuid import uuid4

import pytest

# Use a workspace-local test database and artifacts, never the live application store.
TEMP = Path("work").resolve() / ("test-" + uuid4().hex)
TEMP.mkdir(parents=True)
os.environ["DATABASE_URL"] = f"sqlite:///{(TEMP / 'test.sqlite3').as_posix()}"


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient
    from backend.app.main import app
    from backend.app.ml import forecast
    from seed_database import seed

    forecast.MODEL_ROOT = TEMP / "trained"
    forecast.METRICS_PATH = TEMP / "metrics.json"
    seed(False)
    seed(False)
    with TestClient(app) as test:
        yield test
