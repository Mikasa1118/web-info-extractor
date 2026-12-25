FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv

WORKDIR /app

COPY pyproject.toml uv.lock .python-version README.md ./
COPY src/ ./src/
RUN uv sync --locked --group dev --no-cache

COPY tests/ ./tests/
CMD ["uv", "run", "--no-sync", "pytest", "-q"]
