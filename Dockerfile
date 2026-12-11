# API'et: Python, benchmarken og FastAPI
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never

# Pakkerne først, så de kun hentes igen, når uv.lock ændrer sig
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --extra web --no-install-project

COPY README.md ./
COPY injectbench ./injectbench
RUN uv sync --frozen --no-dev --extra web

RUN useradd --create-home app
USER app
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
CMD ["uvicorn", "injectbench.web.app:app", "--host", "0.0.0.0", "--port", "8000"]
