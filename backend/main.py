from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from redis.exceptions import RedisError

from backend.database import get_db, SessionLocal
from backend.database_model import TransactionRecord
from backend.validation_and_prediction import predict, validate_features
from backend.redis_client import STATS_KEY, redis_client
from backend.stats import reconcile_stats
from backend.saving_trans import save_transaction


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Rebuild Redis counters from Postgres whenever the API starts.
    db = SessionLocal()
    try:
        reconcile_stats(db)
    except RedisError as e:
        print("Redis reconciliation failed:", e)
    finally:
        db.close()
    yield


# Initialize FastAPI
app = FastAPI(title="Real-Time Fraud Detection API", lifespan=lifespan)


# Define request structure
class Transaction(BaseModel):
    features: dict[str, float]


# Home endpoint
@app.get("/")
def home():
    return {"message": "Fraud Detection API is running!"}


# Prediction endpoint
@app.post("/predict")
def predict_endpoint(transaction: Transaction, db: Session = Depends(get_db)):

    # Check that all required features are present
    missing, extra = validate_features(transaction.features)

    if missing or extra:
        raise HTTPException(
            status_code=400,
            detail={
                "missing_features": list(missing),
                "unexpected_features": list(extra)
            }
        )

    probability, decision = predict(transaction.features)

    record = save_transaction(
        db,
        transaction.features["Amount"],
        probability,
        decision
    )

    return {
        "transaction_id": record.id,
        "fraud_probability": round(probability, 4),
        "decision": decision
    }


@app.get("/transactions")
def get_transactions(
    db: Session = Depends(get_db),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0)
):

    transactions = (
        db.query(TransactionRecord)
        .order_by(TransactionRecord.id)
        .offset(offset)
        .limit(limit)
        .all()
    )

    return transactions


@app.get("/stats")
def get_stats(db: Session = Depends(get_db)):

    try:
        stats = redis_client.hgetall(STATS_KEY)

        # If Redis was restarted and the hash is missing, rebuild it from Postgres.
        if not stats:
            reconcile_stats(db)
            stats = redis_client.hgetall(STATS_KEY)

        return {
            "total_transactions": int(stats.get("total", 0)),
            "approved_transactions": int(stats.get("approve", 0)),
            "review_transactions": int(stats.get("review", 0))
        }

    except RedisError:
        raise HTTPException(
            status_code=503,
            detail="Redis is currently unavailable"
        )
