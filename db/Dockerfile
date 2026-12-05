# The PalGIS database: the same PostGIS image as before (postgis/postgis:17-3.6) plus pgRouting,
# which finds the fastest route on the OpenStreetMap roads (geo/routing.py).
# We add the package instead of using the pgrouting/pgrouting image because that image has
# PostGIS 3.5, which cannot open our existing database volume (made with PostGIS 3.6).
FROM postgis/postgis:17-3.6

RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-17-pgrouting \
 && rm -rf /var/lib/apt/lists/*

# Saved OpenStreetMap data (locality boundaries, facilities, buildings, roads of the pilot area), so a
# fresh clone works without downloading anything. PostgreSQL runs files in this folder ONLY the first
# time, when the database volume is empty; an existing database is never changed.
# Make a new snapshot (from the project folder, with the database running):
#   docker compose exec -T db pg_dump -U palgis -d palgis --no-owner --no-privileges -t boundaries -t osm_fetch
#     -t facilities -t feature_fetch -t buildings -t roads | gzip -9 > db/seed/20_palgis_osm_cache.sql.gz
COPY seed/ /docker-entrypoint-initdb.d/
