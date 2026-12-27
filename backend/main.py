from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Depends, Query
from pydantic import BaseModel
from xgboost import XGBClassifier
from sqlalchemy.orm import Session
from backend.database import get_db, SessionLocal
from backend.database_model import TransactionRecord
from backend.redis_client import (
    STATS_KEY,
    redis_client,
    update_transaction_stats
)
from backend.stats import reconcile_stats
from redis.exceptions import RedisError

import pandas as pd
import json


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

# Load trained model
model = XGBClassifier()
model.load_model("models/xgboost_fraud_model.json")

# Load feature names
with open("models/feature_names.json", "r") as f:
    feature_names = json.load(f)


# Define request structure
class Transaction(BaseModel):
    features: dict[str, float]


# Home endpoint
@app.get("/")
def home():
    return {"message": "Fraud Detection API is running!"}


# Prediction endpoint
@app.post("/predict")
def predict(transaction: Transaction,db: Session = Depends(get_db)):

    # Check that all required features are present
    missing = set(feature_names) - set(transaction.features)
    extra = set(transaction.features) - set(feature_names)

    if missing or extra:
        raise HTTPException(
            status_code=400,
            detail={
                "missing_features": list(missing),
                "unexpected_features": list(extra)
            }
        )

    # Convert input into DataFrame with correct feature order
    input_data = pd.DataFrame(
        [[transaction.features[name] for name in feature_names]],
        columns=feature_names
    )

    # Predict fraud probability
    probability = float(model.predict_proba(input_data)[0][1])

    # Apply threshold
    threshold = 0.7

    decision = "review" if probability >= threshold else "approve"

    # Create a database record
    record = TransactionRecord(
        amount=transaction.features["Amount"],
        fraud_probability=probability,
        decision=decision
    )
    # Save the record
    db.add(record)
    db.commit()
    db.refresh(record)

    try:
        if redis_client.exists(STATS_KEY):
            update_transaction_stats(decision)
        else:
            # Redis was restarted and lost the counters. Rebuild from Postgres;
            # the new record is already committed, so reconcile includes it.
            reconcile_stats(db)
    except RedisError as e:
        print("Redis update failed:", e)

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
