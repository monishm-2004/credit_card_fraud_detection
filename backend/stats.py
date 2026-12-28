import sys
from pathlib import Path

# Allow running this file directly: python3 backend/stats.py
if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parent.parent))

from sqlalchemy import func

from backend.database import SessionLocal
from backend.database_model import TransactionRecord
from backend.redis_client import set_transaction_stats


def reconcile_stats(db):
    """Rebuild the Redis counters from Postgres (the source of truth)."""

    total = db.query(func.count(TransactionRecord.id)).scalar() or 0

    approve = (
        db.query(func.count(TransactionRecord.id))
        .filter(TransactionRecord.decision == "approve")
        .scalar()
        or 0
    )

    review = (
        db.query(func.count(TransactionRecord.id))
        .filter(TransactionRecord.decision == "review")
        .scalar()
        or 0
    )

    set_transaction_stats(total, approve, review)

    return {"total": total, "approve": approve, "review": review}


def main():
    """Run this file directly to rebuild Redis counters from Postgres."""

    db = SessionLocal()
    try:
        result = reconcile_stats(db)
        print("Redis stats rebuilt from database:", result)
    finally:
        db.close()


if __name__ == "__main__":
    main()
