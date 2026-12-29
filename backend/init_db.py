import sys
from pathlib import Path

# Allow running this file directly: python3 backend/init_db.py
if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parent.parent))

from backend.database import engine, Base
from backend.database_model import TransactionRecord

Base.metadata.create_all(bind=engine)

print("Database tables created successfully!")
