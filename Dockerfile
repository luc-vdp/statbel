FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv && uv sync --locked --no-dev

COPY app.py ./
COPY assets ./assets
COPY data ./data

ENV PATH="/app/.venv/bin:$PATH"
CMD ["sh", "-c", "gunicorn --bind=0.0.0.0:${PORT:-8080} --timeout 600 app:server"]
