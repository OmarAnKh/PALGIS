"""Shared test setup.

Tests that do geometry need the PostGIS database. Ask for the `postgis` fixture:
    def test_something(postgis): ...
In Docker (`docker compose run --rm app pytest`) the database is started for you.
Without Docker, start it first with `docker compose up -d db`; otherwise these tests are skipped.
"""
import os

import pytest

from geo import db

# saved answers / saved steps (agent/answer_cache.py, agent/step_cache.py) would carry results from one
# test to the next; the cache tests switch them on again with monkeypatch.setenv("SAVED_RESULTS", "1")
os.environ["SAVED_RESULTS"] = "0"
# tests never call the real GeoMOLG (no internet, no login, no token): its tests use a fake ArcGIS server.
# Set before anything loads .env (load_dotenv does not replace a variable that is already set).
# GEOMOLG_PUBLIC=0 turns off the public-viewer token fallback so has_access() stays offline (returns False).
for name in ("GEOMOLG_TOKEN", "GEOMOLG_USERNAME", "GEOMOLG_PASSWORD"):
    os.environ[name] = ""
os.environ["GEOMOLG_PUBLIC"] = "0"


@pytest.fixture(scope="session")
def postgis():
    try:
        db.query("SELECT 1")
    except db.DatabaseUnavailable as e:
        pytest.skip(str(e))
