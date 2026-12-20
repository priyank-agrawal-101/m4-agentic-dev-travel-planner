FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    HOST=0.0.0.0 PORT=8000 DATASET_PATH=/app/data/curated \
    BACKEND_DATABASE_PATH=/data/planner.sqlite3
WORKDIR /app
COPY requirements-runtime.lock ./
RUN python -m pip install -r requirements-runtime.lock
COPY pyproject.toml README.md MANIFEST.in ./
COPY src ./src
COPY data/curated ./data/curated
RUN python -m pip install --no-deps --no-build-isolation . && mkdir /data
EXPOSE 8000
CMD ["dubai-planner-server"]
