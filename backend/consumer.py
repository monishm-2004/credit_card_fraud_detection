import json
import sys
from pathlib import Path

# Allow running this file directly: python3 backend/consumer.py
if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parent.parent))

from confluent_kafka import Consumer, KafkaError

from backend.database import SessionLocal
from backend.kafka_config import (
    CONSUMER_GROUP,
    KAFKA_BOOTSTRAP_SERVERS,
    TRANSACTIONS_TOPIC
)
from backend.validation_and_prediction import predict, validate_features
from backend.saving_trans import save_transaction


def main():
    consumer = Consumer({
        "bootstrap.servers": KAFKA_BOOTSTRAP_SERVERS,
        "group.id": CONSUMER_GROUP,
        "auto.offset.reset": "earliest"
    })
    consumer.subscribe([TRANSACTIONS_TOPIC])

    print(f"Consuming from topic '{TRANSACTIONS_TOPIC}'...", flush=True)

    db = SessionLocal()

    try:
        while True:
            message = consumer.poll(1.0)

            if message is None:
                continue

            if message.error():
                if message.error().code() == KafkaError._PARTITION_EOF:
                    continue
                print("Consumer error:", message.error(), flush=True)
                continue

            try:
                payload = json.loads(message.value().decode("utf-8"))
                features = payload["features"]

                missing, extra = validate_features(features)
                if missing or extra:
                    print("Skipping invalid message:", missing, extra, flush=True)
                    continue

                probability, decision = predict(features)
                record = save_transaction(
                    db,
                    features["Amount"],
                    probability,
                    decision
                )

                true_label = payload.get("true_label")
                actual = ""
                if true_label is not None:
                    actual = " | actual: " + (
                        "FRAUD" if true_label == 1 else "legit"
                    )

                print(
                    f"Transaction {record.id}: {decision} "
                    f"(probability={probability:.4f}){actual}",
                    flush=True
                )

            except Exception as e:
                db.rollback()
                print("Failed to process message:", e, flush=True)

    except KeyboardInterrupt:
        print("\nStopping consumer...", flush=True)

    finally:
        consumer.close()
        db.close()


if __name__ == "__main__":
    main()
