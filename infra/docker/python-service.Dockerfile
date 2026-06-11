# Shared base for all Python services. Build with --build-arg SERVICE=<name>
# and --build-arg ENTRY=<module> (e.g. SERVICE=risk_manager ENTRY=risk_manager.main).
FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/packages:/app/services

WORKDIR /app

# System deps (build tools for any wheels that need compiling).
RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
COPY packages ./packages
COPY services ./services
COPY apps/api ./apps/api

RUN pip install --upgrade pip && pip install -e ".[all]"

# Non-root user.
RUN useradd -m appuser && chown -R appuser /app
USER appuser

ARG ENTRY=risk_manager.main
ENV ENTRY=${ENTRY}

# Each service exposes async main(); run it.
CMD ["sh", "-c", "python -c \"import asyncio, importlib; m=importlib.import_module('${ENTRY}'); asyncio.run(m.main())\""]
