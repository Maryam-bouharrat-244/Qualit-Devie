FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/workspace

RUN apt-get update \
    && apt-get install --yes --no-install-recommends ca-certificates gdal-bin postgresql-client p7zip-full \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY data ./data

CMD ["python", "-m", "data.ingestion.geography.all"]