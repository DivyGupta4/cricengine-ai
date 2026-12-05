FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8505 \
    HOST=0.0.0.0 \
    CRICENGINE_DATA_DIR=/app/data/datalake

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && \
    rm -rf /var/lib/apt/lists/*

COPY ["TRAINING/GRU + GATCN/requirements-dashboard.txt", "/tmp/requirements-dashboard.txt"]

RUN pip install --upgrade pip && \
    pip install --index-url https://download.pytorch.org/whl/cpu torch && \
    pip install -r /tmp/requirements-dashboard.txt

COPY data/datalake/curated/ /app/data/datalake/curated/
COPY data/datalake/enrichment_v3b/ /app/data/datalake/enrichment_v3b/
COPY data/datalake/feature_store_v3b/ /app/data/datalake/feature_store_v3b/
COPY data/datalake/rating_store_v4/ /app/data/datalake/rating_store_v4/
COPY data/datalake/predictive_store_v4c/ /app/data/datalake/predictive_store_v4c/

COPY ["TRAINING/GRU + GATCN/dashboard/", "/app/TRAINING/GRU + GATCN/dashboard/"]
COPY ["TRAINING/GRU + GATCN/experiments/06_cricengine_v6/src/", "/app/TRAINING/GRU + GATCN/experiments/06_cricengine_v6/src/"]
COPY ["TRAINING/GRU + GATCN/experiments/06_cricengine_v6/data_v6/", "/app/TRAINING/GRU + GATCN/experiments/06_cricengine_v6/data_v6/"]
COPY ["TRAINING/GRU + GATCN/experiments/06_cricengine_v6/results/", "/app/TRAINING/GRU + GATCN/experiments/06_cricengine_v6/results/"]
COPY ["TRAINING/GRU + GATCN/experiments/06_cricengine_v6/checkpoints/FINAL_EXP6_seed_42.pt", "/app/TRAINING/GRU + GATCN/experiments/06_cricengine_v6/checkpoints/"]
COPY ["TRAINING/GRU + GATCN/experiments/06_cricengine_v6/checkpoints/FINAL_EXP6_seed_101.pt", "/app/TRAINING/GRU + GATCN/experiments/06_cricengine_v6/checkpoints/"]
COPY ["TRAINING/GRU + GATCN/experiments/06_cricengine_v6/checkpoints/FINAL_EXP6_seed_2026.pt", "/app/TRAINING/GRU + GATCN/experiments/06_cricengine_v6/checkpoints/"]

RUN ln -sfn /app/data/datalake "/app/TRAINING/GRU + GATCN/data" && \
    DB="/app/data/datalake/curated/cricengine.duckdb" && \
    SIZE=$(stat -c%s "$DB" 2>/dev/null || echo 0) && \
    echo "Initial cricengine.duckdb size: $SIZE bytes" && \
    if [ "$SIZE" -lt 1000000 ]; then \
      echo "Fetching full 383MB cricengine.duckdb..." && \
      (curl -fL --retry 3 "https://media.githubusercontent.com/media/DivyGupta4/cricengine-ai/main/data/datalake/curated/cricengine.duckdb" -o "$DB.tmp" || \
       curl -fL --retry 3 "https://huggingface.co/datasets/divii1304/cricengine-ai-dataset/resolve/v1.0.0/canonical_database/cricengine.duckdb" -o "$DB.tmp" || \
       curl -fL --retry 3 "https://huggingface.co/datasets/divii1304/cricengine-ai-dataset/resolve/main/canonical_database/cricengine.duckdb" -o "$DB.tmp") && \
      mv "$DB.tmp" "$DB"; \
    fi && \
    python -c "import duckdb; c=duckdb.connect('$DB', read_only=True); n=c.execute('SELECT COUNT(*) FROM dim_match').fetchone()[0]; assert n > 1000, n; print('Verified DuckDB dim_match rows:', n)"

EXPOSE 8505

CMD ["python", "/app/TRAINING/GRU + GATCN/dashboard/app.py"]
