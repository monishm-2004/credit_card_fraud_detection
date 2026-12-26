from sqlalchemy import Column, Integer, Float, String
from backend.database import Base

class TransactionRecord(Base):

    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)

    amount = Column(Float)
    fraud_probability = Column(Float)
    decision = Column(String)
