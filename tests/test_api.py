
import json
import requests

BASE_URL = "http://127.0.0.1:8000"

# Load the feature names expected by the API
with open("models/feature_names.json", "r") as f:
    feature_names = json.load(f)


def test_valid_transaction():

    # Create a sample transaction with all required features
    #features = {name: 0.0 for name in feature_names}
    with open("tests/sample_transaction.json", "r") as f:
            data = json.load(f)
    features = data["features"]
    payload = {
        "features": features
    }

    # Send POST request to FastAPI
    response = requests.post(
        f"{BASE_URL}/predict",
        json=payload
    )
    # print("Status:", response.status_code)
    # print("Response:", response.text)
    # print("Payload:", json.dumps(payload, indent=2))
    # # Check whether the API successfully processed the request
    assert response.status_code == 200

    result = response.json()

    # Check the response structure
    assert "fraud_probability" in result
    assert "decision" in result

    # Check that probability is between 0 and 1
    assert 0 <= result["fraud_probability"] <= 1

    # Check that decision is valid
    assert result["decision"] in ["approve", "review"]

    print("Transaction prediction:", result)


def test_missing_feature():

    # Intentionally remove one feature
    features = {name: 0.0 for name in feature_names}
    features.pop(feature_names[0])

    payload = {
        "features": features
    }

    response = requests.post(
        f"{BASE_URL}/predict",
        json=payload
    )

    # Our API should reject incomplete transactions
    assert response.status_code == 400

def test_extra_feature():

    features = {name: 0.0 for name in feature_names}

    # Add a feature that the model doesn't recognize
    features["RandomFeature"] = 100.0

    payload = {"features": features}

    response = requests.post(
        f"{BASE_URL}/predict",
        json=payload
    )

    assert response.status_code == 400


def test_stats_endpoint():

    response = requests.get(f"{BASE_URL}/stats")

    assert response.status_code == 200

    result = response.json()

    assert "total_transactions" in result
    assert "approved_transactions" in result
    assert "review_transactions" in result

    # Every transaction is either approved or sent to review
    assert result["total_transactions"] == (
        result["approved_transactions"] + result["review_transactions"]
    )
