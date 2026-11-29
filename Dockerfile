FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Torch CPU-only primeiro: evita baixar ~2 GB de CUDA que a VPS não usa.
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch

# requirements.txt = intenção (faixas); requirements.lock = versões exatas resolvidas
# com `uv pip compile`. Instalar do lock evita o backtracking do resolvedor do pip
# e garante que o benchmark seja reproduzível.
COPY requirements.lock .
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.lock

CMD ["python", "scripts/inspect_db.py"]
