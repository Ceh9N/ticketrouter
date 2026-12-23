import os

import pytest
from fastapi.testclient import TestClient

from ticketrouter import db
from ticketrouter.api import create_app
from ticketrouter.data import load
from ticketrouter.routing import Router

# Docker Compose sets this to a PostgreSQL database. Without it the API tests use SQLite.
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "sqlite+pysqlite:///:memory:")


@pytest.fixture(scope="session")
def router():
    return Router.train(load())


@pytest.fixture
def client(router):
    engine = db.connect(TEST_DATABASE_URL)
    db.metadata.drop_all(engine)
    db.create_tables(engine)
    with TestClient(create_app(router=router, engine=engine)) as c:
        yield c
    db.metadata.drop_all(engine)
    engine.dispose()
