# Real-Time Credit Card Fraud Detection System

An end-to-end ML system that scores credit card transactions in real time, stores results in PostgreSQL, tracks live counters in Redis, streams transactions through Kafka, and visualizes everything in a Streamlit dashboard. The whole stack runs with Docker Compose.

## Architecture

```mermaid
flowchart LR
    S[Simulator] -->|HTTP POST /predict| API[FastAPI]
    S -->|produce| K[Kafka topic transactions]
    K --> C[Consumer worker]
    C --> P[Prediction service]
    API --> P
    P --> DB[(PostgreSQL)]
    P --> R[(Redis)]
    API -->|reads| DB
    API -->|reads| R
    D[Streamlit dashboard] -->|GET /stats and /transactions| API
```

There are two ingestion paths that share the same prediction and storage code:

- **Synchronous HTTP**: `POST /predict` returns an immediate decision.
- **Asynchronous Kafka**: the simulator publishes to a topic; a consumer worker processes messages at its own pace.

## Tech stack

| Layer | Tools |
|---|---|
| ML | Python 3.12, Pandas, Scikit-learn, XGBoost |
| API | FastAPI, Pydantic, Uvicorn |
| Storage | PostgreSQL, SQLAlchemy, Redis |
| Streaming | Apache Kafka 4.4 (KRaft), confluent-kafka |
| Dashboard | Streamlit |
| Ops | Docker, Docker Compose, pytest |

## Model

Dataset: [ULB Credit Card Fraud Detection](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud) — 284,807 transactions, 492 frauds (0.1727%).

Features: `Time`, `V1`–`V28` (PCA components), `Amount`.

| Model | Average Precision | Precision @ 0.7 | Recall @ 0.7 | F1 @ 0.7 |
|---|---|---|---|---|
| XGBoost (production) | 0.8172 | 0.89 | 0.76 | 0.82 |
| Logistic Regression (baseline) | 0.7875 | 0.93 | 0.53 | 0.68 |

The API uses the XGBoost model with a threshold of `0.7`:

- `probability >= 0.7` → `review`
- otherwise → `approve`

Model artifacts:

- `models/xgboost_fraud_model.json`
- `models/feature_names.json`
- `models/log_reg_fraud_model.json` (baseline)

Training and evaluation are in `credit-card-fraud-noteboo.ipynb`.

## Project structure

```
backend/
  main.py                 FastAPI app: /predict, /transactions, /stats
  prediction.py           Model loading, feature validation, prediction
  transaction_service.py  Save a transaction to Postgres + update Redis
  consumer.py             Kafka consumer worker
  kafka_config.py         Kafka settings from environment variables
  database.py             SQLAlchemy engine/session
  database_model.py       TransactionRecord table
  init_db.py              Create the transactions table
  redis_client.py         Redis connection + counter helpers
  stats.py                Rebuild Redis counters from Postgres
simulator/
  transaction_generator.py  Replay real rows from the CSV (HTTP or Kafka)
dashboard/
  app.py                  Streamlit dashboard
kafka/
  server.properties       Local KRaft broker config
  start_kafka.py          Start the local broker
  create_topic.py         Create the transactions topic
models/                   Trained model + feature names
tests/                    API and dashboard tests
Dockerfile
docker-compose.yml
requirements.txt
```

## Quick start (Docker Compose)

Prerequisites:

- Docker + Docker Compose
- The dataset at `data/data/creditcard.csv` (download from Kaggle)

```bash
# 1. Start the stack
docker compose up -d

# 2. Run the simulator from the host
python3 simulator/transaction_generator.py \
  --kafka --kafka-bootstrap localhost:29092 --fraud-every 5

# 3. Open the dashboard
# http://localhost:8501
```

Services:

| Service | Host port | Description |
|---|---|---|
| `api` | 8000 | FastAPI |
| `dashboard` | 8501 | Streamlit |
| `db` | 5433 → 5432 | PostgreSQL 16 |
| `redis` | 6380 → 6379 | Redis 7 (AOF enabled) |
| `kafka` | 29092 | Kafka 4.4 KRaft |
| `consumer` | — | Kafka consumer worker |

`init-db` and `kafka-init` are one-shot services that create the table and topic.

The simulator is under the `simulator` profile because it needs the dataset mounted from the host. Run it from the host (recommended), or add the project path to Docker Desktop's file sharing and use:

```bash
docker compose --profile simulator up -d
```

Useful commands:

```bash
docker compose ps
docker compose logs -f consumer
docker compose logs -f api
docker compose down          # stop, keep data volumes
docker compose down -v       # stop and delete volumes (fresh DB/Redis/Kafka)
docker compose up --build -d # rebuild after code changes
```

## Local development (without Docker)

Prerequisites: Python 3.12, PostgreSQL, Redis, and Kafka 4.4 (Java 21) if you want the streaming path.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a PostgreSQL database and user matching the default `DATABASE_URL` in `backend/database.py` (or set `DATABASE_URL` to your own), then:

```bash
python3 backend/init_db.py
```

Start the services in separate terminals:

```bash
# API
uvicorn backend.main:app --reload

# Dashboard
streamlit run dashboard/app.py

# Kafka (optional, for the streaming path)
python3 kafka/start_kafka.py
python3 kafka/create_topic.py
python3 backend/consumer.py
```

Run the simulator:

```bash
# HTTP path (synchronous)
python3 simulator/transaction_generator.py --fraud-every 5

# Kafka path (asynchronous)
python3 simulator/transaction_generator.py --kafka --fraud-every 5
```

The local Kafka setup expects Kafka 4.4.0 extracted at `.kafka/kafka_2.13-4.4.0` and Java 21.

## API

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Health message |
| POST | `/predict` | Score one transaction |
| GET | `/transactions?limit=100&offset=0` | List stored transactions |
| GET | `/stats` | Live counters from Redis |

Example:

```bash
curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d @tests/sample_transaction.json
```

Response:

```json
{
  "transaction_id": 1,
  "fraud_probability": 0.9904,
  "decision": "review"
}
```

`/predict` returns `400` if features are missing or unexpected, and `/stats` returns `503` if Redis is unavailable.

## Simulator

`simulator/transaction_generator.py` replays real rows from the CSV.

| Option | Description |
|---|---|
| `--kafka` | Publish to Kafka instead of calling the API |
| `--kafka-bootstrap` | Kafka bootstrap servers (default `localhost:9092`) |
| `--kafka-topic` | Topic name (default `transactions`) |
| `--fraud-every N` | Send 1 random fraud every N transactions |
| `--interval` | Seconds between transactions (default 2.0) |
| `--start` | Row index to start from |
| `--limit` | Stop after N transactions |
| `--shuffle` | Shuffle rows before replaying |
| `--csv` | Path to the CSV |
| `--api-url` | Prediction endpoint for HTTP mode |

By default it replays the dataset in order at the real fraud rate. `--fraud-every 5` is a demo mode that oversamples frauds (1 in 5) so the dashboard shows reviews regularly. The `Class` column is used only to print the true label; it is not sent to the API.

## Testing

```bash
pytest
```

The tests are integration tests: they expect the API at `http://127.0.0.1:8000` and the dashboard app to be runnable. They cover:

- valid prediction
- missing feature → 400
- extra feature → 400
- `/stats` response
- dashboard renders without errors

## Configuration

Environment variables (all have local defaults in code):

| Variable | Default | Used by |
|---|---|---|
| `DATABASE_URL` | local Postgres URL | backend |
| `REDIS_HOST` / `REDIS_PORT` / `REDIS_DB` | `localhost` / `6379` / `0` | backend |
| `KAFKA_BOOTSTRAP_SERVERS` | `localhost:9092` | consumer, simulator |
| `KAFKA_TOPIC` | `transactions` | consumer, simulator |
| `KAFKA_CONSUMER_GROUP` | `fraud-detection-consumer` | consumer |
| `API_URL` | `http://127.0.0.1:8000` | dashboard |

Docker Compose sets the container-specific values (`db`, `redis`, `kafka`, `api`). `.env` is optional and gitignored; `.env.example` is the template.

## How it works

- **Kafka path**: simulator → topic `transactions` → consumer → `prediction.py` → `transaction_service.py` → Postgres + Redis → API → dashboard.
- **HTTP path**: simulator → `POST /predict` → `prediction.py` → `transaction_service.py` → Postgres + Redis → dashboard.
- **Redis counters**: Postgres is the source of truth. Counters are rebuilt on API startup and whenever the Redis hash is missing.
- **Consumer group**: `fraud-detection-consumer`; offsets are auto-committed, so restarting the consumer resumes where it left off.

## Future improvements

- Deploy to an OCI VM.
- Add CI (GitHub Actions) to run tests on push.
- Add authentication/API keys.
- Add monitoring (Prometheus/Grafana).
- Add model retraining / experiment tracking.
- Use `xgboost-cpu` to slim the Docker image.
