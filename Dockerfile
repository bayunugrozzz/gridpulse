FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        git \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY src/ ./src/

RUN pip install --upgrade pip \
    && pip install -e ".[dev]"

COPY configs/ ./configs/

RUN mkdir -p \
    /app/data/bronze \
    /app/data/silver \
    /app/data/gold \
    /app/data/metadata \
    /app/logs \
    /app/reports

CMD ["gridpulse", "--help"]
