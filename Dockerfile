# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM node:24-bookworm-slim AS node
FROM --platform=$BUILDPLATFORM python:3.12-slim-bookworm AS builder
COPY --from=node /usr/local/ /opt/node/
ENV PATH="/opt/node/bin:${PATH}" NPM_CONFIG_AUDIT=false NPM_CONFIG_FUND=false
WORKDIR /src
COPY requirements.txt pyproject.toml MANIFEST.in LICENSE README.md costleak_build.py ./
COPY scripts/build_frontend.py scripts/
COPY frontend/ frontend/
COPY costleak/ costleak/
RUN --mount=type=cache,target=/root/.npm python scripts/build_frontend.py
# The internal wheel carries only the dashboard requirements. Native pip
# distributions continue to use the complete requirements.txt.
COPY docker/runtime.txt requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip python -m pip wheel --no-deps -w /wheel .

FROM python:3.12-slim-bookworm AS runtime
LABEL org.opencontainers.image.source="https://github.com/Sofiyaan12/CostLeak" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.title="CostLeak"
ENV HOME=/tmp/home TMPDIR=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    POLARS_MAX_THREADS=2 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
    COSTLEAK_WAREHOUSE=/var/lib/costleak/workspace/warehouse \
    COSTLEAK_WORKFLOW_DIR=/var/lib/costleak/workspace/workflow \
    COSTLEAK_AUDIT_DIR=/var/lib/costleak/workspace/audit
WORKDIR /opt/costleak
COPY docker/runtime.txt /opt/costleak/runtime.txt
RUN --mount=type=bind,source=requirements.txt,target=/tmp/requirements.txt \
    --mount=type=cache,target=/root/.cache/pip \
    python -m pip install --only-binary=:all: --no-compile -c /tmp/requirements.txt -r runtime.txt
RUN --mount=type=bind,from=builder,source=/wheel,target=/wheel \
    python -m pip install --no-index --no-compile --no-deps /wheel/*.whl && python -m pip check
RUN groupadd -g 10001 costleak && useradd -M -g 10001 -u 10001 -s /usr/sbin/nologin costleak \
    && install -d -m 0700 -o 10001 -g 10001 /var/lib/costleak/workspace
COPY docker/entrypoint.py docker/health.py ./
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --start-interval=2s --retries=3 CMD ["python", "-I", "-B", "/opt/costleak/health.py"]
ENTRYPOINT ["python", "-I", "-B", "-u", "/opt/costleak/entrypoint.py"]
