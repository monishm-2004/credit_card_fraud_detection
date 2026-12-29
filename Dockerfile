FROM python:3.12-slim

WORKDIR /app

# libgomp1 is needed by XGBoost; curl is used for healthchecks.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend
COPY simulator ./simulator
COPY dashboard ./dashboard
COPY models ./models

ENV PYTHONUNBUFFERED=1

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
