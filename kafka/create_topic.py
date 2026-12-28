import sys
from pathlib import Path

# Allow running this file directly: python3 kafka/create_topic.py
if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parent.parent))

from confluent_kafka.admin import AdminClient, NewTopic

from backend.kafka_config import KAFKA_BOOTSTRAP_SERVERS, TRANSACTIONS_TOPIC


def main():
    admin = AdminClient({"bootstrap.servers": KAFKA_BOOTSTRAP_SERVERS})
    topic = NewTopic(
        TRANSACTIONS_TOPIC,
        num_partitions=1,
        replication_factor=1
    )

    futures = admin.create_topics([topic])

    for name, future in futures.items():
        try:
            future.result()
            print(f"Created topic '{name}'")
        except Exception as e:
            print(f"Could not create topic '{name}': {e}")


if __name__ == "__main__":
    main()
