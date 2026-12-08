# PalGIS Assistant – one image: the React app (frontend/) is built with Node, then served by the
# FastAPI backend (backend/), which also starts the four MCP servers (stdio).
# The PostGIS database is the separate "db" service in docker-compose.yml.

# ---------------------------------------------------------------- 1. build the React app
FROM node:24-alpine AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---------------------------------------------------------------- 2. the Python backend
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/models \
    MPLCONFIGDIR=/tmp/matplotlib \
    FRONTEND_DIST=/srv/frontend

# DejaVu fonts contain Arabic letters (used for the report images and tests)
RUN apt-get update \
 && apt-get install -y --no-install-recommends fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
# CPU-only PyTorch keeps the image much smaller than the default CUDA build
RUN pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu \
 && pip install -r requirements.txt

# osmium cuts the Geofabrik OpenStreetMap extract for scripts/load_osm.py (geo/osm_extract.py).
# A separate step after pip, so adding it does not reinstall the Python packages.
RUN apt-get update  && apt-get install -y --no-install-recommends osmium-tool  && rm -rf /var/lib/apt/lists/*

COPY . .
# The built React app lives outside /app, because docker-compose mounts the project folder on /app
COPY --from=frontend /frontend/dist /srv/frontend
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"
CMD ["python", "scripts/start.py"]
