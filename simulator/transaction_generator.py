import requests
import random
import time

# API endpoint
API_URL = "http://127.0.0.1:8000/predict"

# Generate one synthetic transaction
def generate_transaction():

    features = {}

    # Generate Time
    features["Time"] = random.uniform(0, 172800)

    # Generate V1 to V28
    for i in range(1, 29):
        features[f"V{i}"] = random.gauss(0, 1)

    # Generate transaction amount
    features["Amount"] = random.uniform(1, 2000)

    return features


# Send transaction to FastAPI
def send_transaction(features):

    payload = {"features": features}

    try:
        response = requests.post(API_URL, json=payload, timeout=10)

        if response.status_code == 200:

            result = response.json()

            print("\nTransaction processed!")
            print("Transaction ID:", result["transaction_id"])
            print("Amount:", features["Amount"])
            print("Fraud Probability:", result["fraud_probability"])
            print("Decision:", result["decision"])

        else:
            print("API Error:", response.status_code, response.text)

    except requests.exceptions.RequestException as e:
        print("Connection Error:", e)


# Continuously generate transactions
if __name__ == "__main__":

    while True:

        transaction = generate_transaction()

        send_transaction(transaction)

        time.sleep(2)