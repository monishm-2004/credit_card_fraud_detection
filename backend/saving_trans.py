from redis.exceptions import RedisError

from backend.database_model import TransactionRecord
from backend.redis_client import (
    STATS_KEY,
    redis_client,
    update_transaction_stats
)
from backend.stats import reconcile_stats

#saving predicted transaction to database and updating redis counters
def save_transaction(db, amount, probability, decision):
    record = TransactionRecord(
        amount=amount,
        fraud_probability=probability,
        decision=decision
    )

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

    return record
