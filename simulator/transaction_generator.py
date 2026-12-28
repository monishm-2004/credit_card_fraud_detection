import argparse
import json
import random
import sys
import time
from pathlib import Path

# Allow running this file directly: python3 simulator/transaction_generator.py
if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parent.parent))

import pandas as pd
import requests
from confluent_kafka import Producer

from backend.kafka_config import KAFKA_BOOTSTRAP_SERVERS, TRANSACTIONS_TOPIC

DEFAULT_API_URL = "http://127.0.0.1:8000/predict"
DEFAULT_DATA_PATH = "data/data/creditcard.csv"

# The model expects these 30 features. "Class" is the label, not a feature.
FEATURE_COLUMNS = ["Time"] + [f"V{i}" for i in range(1, 29)] + ["Amount"]


def send_transaction(api_url, features, true_label): #http path to post when working without kafka
    payload = {"features": features}

    try:
        response = requests.post(api_url, json=payload, timeout=10)

        if response.status_code == 200:
            result = response.json()
            actual = "FRAUD" if true_label == 1 else "legit"

            print("\nTransaction processed!")
            print("Transaction ID:", result["transaction_id"])
            print("Amount:", round(features["Amount"], 2))
            print("Fraud Probability:", result["fraud_probability"])
            print("Decision:", result["decision"])
            print("Actual label:", actual)

        else:
            print("API Error:", response.status_code, response.text)

    except requests.exceptions.RequestException as e:
        print("Connection Error:", e)


def delivery_report(err, msg):
    if err is not None:
        print("Kafka delivery failed:", err)


def produce_transaction(producer, topic, features, true_label):
    payload = {
        "features": features,
        "true_label": true_label
    }
    #Producer appends the transaction to the topic 
    producer.produce(
        topic,
        value=json.dumps(payload).encode("utf-8"),
        callback=delivery_report
    )
    producer.poll(0)

    actual = "FRAUD" if true_label == 1 else "legit"
    print(
        f"Published to Kafka | Amount: {features['Amount']:.2f} "
        f"| Actual: {actual}"
    )


def build_features(row):
    return {name: float(row[name]) for name in FEATURE_COLUMNS}


def run_sequential(df, args, send):
    """Replay the dataset in order, looping back to the start."""
    sent = 0
    start = args.start

    while True:
        for index in range(start, len(df)):
            if args.limit is not None and sent >= args.limit:
                return

            row = df.iloc[index]
            send(build_features(row), int(row["Class"]))
            sent += 1
            time.sleep(args.interval)

        start = 0


def run_mixed(df, args, send):
    """Send blocks of N transactions with exactly one random fraud per block."""
    fraud_df = df[df["Class"] == 1].reset_index(drop=True)
    legit_df = df[df["Class"] == 0].reset_index(drop=True)

    if fraud_df.empty or legit_df.empty:
        print("Dataset needs both fraud and legit rows for --fraud-every mode.")
        return

    sent = 0

    while True:
        fraud_position = random.randrange(args.fraud_every)

        for position in range(args.fraud_every):
            if args.limit is not None and sent >= args.limit:
                return

            if position == fraud_position:
                row = fraud_df.iloc[random.randrange(len(fraud_df))]
            else:
                row = legit_df.iloc[random.randrange(len(legit_df))]

            send(build_features(row), int(row["Class"]))
            sent += 1
            time.sleep(args.interval)


def main():
    parser = argparse.ArgumentParser(
        description="Replay real transactions from the ULB credit card dataset."
    )
    parser.add_argument(
        "--csv", default=DEFAULT_DATA_PATH, help="Path to creditcard.csv"
    )
    parser.add_argument(
        "--api-url", default=DEFAULT_API_URL, help="Prediction endpoint"
    )
    parser.add_argument(
        "--interval", type=float, default=2.0,
        help="Seconds between transactions"
    )
    parser.add_argument(
        "--start", type=int, default=0, help="Row index to start from"
    )
    parser.add_argument(
        "--limit", type=int, default=None,
        help="Stop after N transactions (default: run forever)"
    )
    parser.add_argument(
        "--shuffle", action="store_true", help="Shuffle rows before replaying"
    )
    parser.add_argument(
        "--fraud-every", type=int, default=None,
        help="Send 1 random fraud every N transactions (e.g. 5)"
    )
    parser.add_argument(
        "--kafka", action="store_true",
        help="Publish to Kafka instead of calling the API"
    )
    parser.add_argument(
        "--kafka-bootstrap", default=KAFKA_BOOTSTRAP_SERVERS,
        help="Kafka bootstrap servers"
    )
    parser.add_argument(
        "--kafka-topic", default=TRANSACTIONS_TOPIC,
        help="Kafka topic"
    )
    args = parser.parse_args()

    try:
        df = pd.read_csv(args.csv)
    except FileNotFoundError:
        print(f"Dataset not found at {args.csv}")
        return

    if args.shuffle:
        df = df.sample(frac=1, random_state=42).reset_index(drop=True)

    print(f"Loaded {len(df)} transactions from {args.csv}")
    print(f"Fraud rate: {df['Class'].mean() * 100:.4f}%")

    producer = None

    if args.kafka:
        producer = Producer({"bootstrap.servers": args.kafka_bootstrap})

        def send(features, true_label):
            produce_transaction(
                producer, args.kafka_topic, features, true_label
            )

        print(
            f"Publishing to Kafka topic '{args.kafka_topic}' "
            f"at {args.kafka_bootstrap}"
        )
    else:
        def send(features, true_label):
            send_transaction(args.api_url, features, true_label)

        print(f"Sending to {args.api_url} every {args.interval} seconds")

    try:
        if args.fraud_every is not None:
            if args.fraud_every < 1:
                print("--fraud-every must be at least 1")
                return
            print(f"Mode: 1 random fraud every {args.fraud_every} transactions")
            run_mixed(df, args, send)
        else:
            print("Mode: sequential replay")
            run_sequential(df, args, send)
    except KeyboardInterrupt:
        print("\nStopping simulator...")
    finally:
        if producer is not None:
            producer.flush()


if __name__ == "__main__":
    main()
