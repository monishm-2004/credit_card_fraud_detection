import os

KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
TRANSACTIONS_TOPIC = os.getenv("KAFKA_TOPIC", "transactions")
CONSUMER_GROUP = os.getenv("KAFKA_CONSUMER_GROUP", "fraud-detection-consumer")
