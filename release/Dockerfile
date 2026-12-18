FROM python:3.12-slim
WORKDIR /srv/strata
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 STRATA_DB=/srv/strata/var/strata.sqlite3
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r requirements.txt && pip check && useradd --uid 10001 --system -M strata && mkdir -p var protected && chown strata var
COPY . .
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=6s --start-period=45s --retries=3 CMD ["python", "health.py"]
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers", "--limit-concurrency", "64", "--no-access-log"]
