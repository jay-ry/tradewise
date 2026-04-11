import os
import tempfile
import pytest
from fastapi.testclient import TestClient

# Override DB path BEFORE importing app so lifespan uses temp db
@pytest.fixture(scope="session")
def tmp_db(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("db") / "test_tradewise.db"
    os.environ["TRADEWISE_DB_PATH"] = str(db_file)
    return db_file

@pytest.fixture(scope="session")
def client(tmp_db):
    from main import app
    with TestClient(app) as c:
        yield c
