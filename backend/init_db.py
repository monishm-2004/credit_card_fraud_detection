from backend.database import engine, Base
from backend.database_model import TransactionRecord

Base.metadata.create_all(bind=engine)

print("Database tables created successfully!")