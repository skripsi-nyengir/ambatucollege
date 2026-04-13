FROM python:3.11-slim as builder

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
RUN pip install --no-cache-dir --user .

FROM python:3.11-slim

WORKDIR /app

RUN useradd --uid 1000 --create-home --shell /bin/bash bot

COPY --from=builder /root/.local /home/bot/.local

COPY src/ ./src/

ENV PATH=/home/bot/.local/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

RUN mkdir -p /app/data && chown -R bot:bot /app

USER bot

CMD ["python", "-m", "planebot"]
