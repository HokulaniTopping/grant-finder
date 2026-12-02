# Python version matches .python-version.
FROM python:3.14-slim

# uv, pinned to the version used locally.
COPY --from=ghcr.io/astral-sh/uv:0.12.7 /uv /uvx /bin/

WORKDIR /app

# Compile bytecode once at build time; copy files out of uv's cache so it can stay
# a build-only cache mount; run from the project's virtual environment.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

# Install dependencies first, from the lockfile only. This layer is reused
# until pyproject.toml or uv.lock changes, so code edits rebuild quickly.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project

# Then the app code.
COPY app ./app

# No secrets here: DATABASE_URL, OPENAI_API_KEY, LLM_GATEWAY_URL, and
# LOGFIRE_TOKEN are passed in at run time (Secret Manager on Cloud Run).
RUN useradd --create-home appuser
USER appuser

EXPOSE 8080
CMD ["fastapi", "run", "app/main.py", "--host", "0.0.0.0", "--port", "8080"]
