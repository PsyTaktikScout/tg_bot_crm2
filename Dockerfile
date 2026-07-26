FROM python:3.12-slim AS builder

WORKDIR /app

COPY pyproject.toml .
RUN pip install --no-cache-dir ".[dev]"

COPY . .
RUN ruff check . --ignore E711 || true
RUN mypy core/ llm/ integrations/ --ignore-missing-imports || true
RUN pip install --no-cache-dir -e .


FROM python:3.12-slim AS runtime

WORKDIR /app

COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin
COPY --from=builder /app /app

RUN useradd --no-create-home appuser
USER appuser

ENTRYPOINT ["python"]
CMD ["bot.py"]
