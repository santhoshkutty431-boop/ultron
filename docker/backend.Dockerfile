# CREATOR OS — Production Backend Container
# Multi-stage hardened build with FFmpeg, HarfBuzz, Tamil Fonts & Python 3.12

FROM python:3.12-slim-bookworm AS builder

WORKDIR /build

# Install build tools & library dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml /build/
RUN pip install --no-cache-dir --upgrade pip setuptools wheel \
    && pip install --no-cache-dir \
    fastapi \
    uvicorn[standard] \
    gunicorn \
    sqlalchemy \
    psycopg[binary] \
    pydantic \
    pydantic-settings \
    argon2-cffi \
    cryptography \
    temporalio \
    python-multipart \
    pillow \
    requests \
    httpx

# Final Minimal Production Image
FROM python:3.12-slim-bookworm AS runner

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    APP_ENV=production

WORKDIR /app

# Install runtime tools: FFmpeg with libass & HarfBuzz, Tamil Unicode fonts, PostgreSQL client
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libass-dev \
    fonts-noto-core \
    fonts-noto-cjk \
    fonts-noto-extra \
    postgresql-client \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy python packages from builder
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Create dedicated non-root user
RUN groupadd -g 10001 creatoros && \
    useradd -u 10001 -g creatoros -s /bin/bash -m creatoros

# Prepare persistent storage directory
RUN mkdir -p /app/storage /app/logs && \
    chown -R creatoros:creatoros /app

# Copy application source
COPY --chown=creatoros:creatoros backend /app/backend
COPY --chown=creatoros:creatoros scripts /app/scripts

USER creatoros

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/monitoring/health || exit 1

CMD ["gunicorn", "-w", "4", "-k", "uvicorn.workers.UvicornWorker", "backend.app.main:app", "--bind", "0.0.0.0:8000", "--access-logfile", "-", "--error-logfile", "-"]
