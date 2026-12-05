# Multi-stage production Dockerfile for SentinelAI Backend
FROM python:3.12-slim AS builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml constraints.txt .
COPY sentinel ./sentinel
RUN pip install --no-cache-dir -c constraints.txt --prefix=/install ".[whisper]"

# Final runtime image
FROM python:3.12-slim AS runtime

WORKDIR /app

# Runtime libraries: libpq, tesseract-ocr (+ Hindi), ffmpeg
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    tesseract-ocr \
    tesseract-ocr-hin \
    ffmpeg \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy installed packages from builder
COPY --from=builder /install /usr/local

# Create non-root user for security compliance
RUN useradd -m -u 1000 appuser && \
    mkdir -p /app/uploads /models/hf && \
    chown -R appuser:appuser /app /models

COPY . /app
RUN chown -R appuser:appuser /app

USER appuser

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000 \
    UPLOAD_DIR=/app/uploads \
    HF_HOME=/models/hf

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "sentinel.main:app", "--host", "0.0.0.0", "--port", "8000"]
