# zirdeli - HTTP/HTTPS stress and traffic amplification analysis
# Resource-limited container for authorized use only.

FROM python:3.11-slim AS builder
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir wheel && pip wheel --no-deps -w dist .

FROM python:3.11-slim
WORKDIR /app
# Resource limits (adjust per host)
ENV ZIRDELI_STRESS_MAX_RPS=500
ENV ZIRDELI_STRESS_MAX_CONCURRENT=50
ENV ZIRDELI_STRESS_DURATION_SEC=60
# Copy wheel and install
COPY --from=builder /app/dist/*.whl /tmp/
RUN pip install --no-cache-dir /tmp/*.whl && rm -rf /tmp/*.whl
# Non-root user
RUN useradd -m -u 1000 zirdeli && chown -R zirdeli:zirdeli /app
USER zirdeli
# Default: show help. Override CMD for a run.
# To write reports to host, run as host user and mount dirs:
#   docker run --rm --user "$(id -u):$(id -g)" -v "$(pwd)/reports:/app/reports" -v "$(pwd)/.zirdeli_data:/app/.zirdeli_data" zirdeli <URL> --accept-responsibility
ENTRYPOINT ["zirdeli"]
CMD ["--help"]
