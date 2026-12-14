FROM python:3.12-slim

ARG APP_VERSION=dev
ARG GIT_COMMIT=unknown

# Identitas rilis ditanam di dalam image, sehingga image yang sama
# selalu melaporkan versi dan commit yang sama di environment mana pun.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_VERSION=${APP_VERSION} \
    GIT_COMMIT=${GIT_COMMIT} \
    DB_PATH=/data/app.db

LABEL org.opencontainers.image.title="perpus-app" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${GIT_COMMIT}"

# Jalankan sebagai non-root
RUN useradd --uid 10001 --create-home appuser \
    && mkdir /data && chown appuser:appuser /data

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY run.py .

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" || exit 1

# --preload: aplikasi (dan seed database) diinisialisasi sekali sebelum worker dibuat
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--preload", "run:app"]
