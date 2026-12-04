"""Shared test setup.

Tests that do geometry need the PostGIS database. Ask for the `postgis` fixture:
    def test_something(postgis): ...
In Docker (`docker compose run --rm app pytest`) the database is started for you.
Without Docker, start it first with `docker compose up -d db`; otherwise these tests are skipped.
"""
import pytest

from geo import db


@pytest.fixture(scope="session")
def postgis():
    try:
        db.query("SELECT 1")
    except db.DatabaseUnavailable as e:
        pytest.skip(str(e))
