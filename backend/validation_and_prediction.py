import json

import pandas as pd
from xgboost import XGBClassifier

MODEL_PATH = "models/xgboost_fraud_model.json"
FEATURE_NAMES_PATH = "models/feature_names.json"
THRESHOLD = 0.7

model = XGBClassifier()
model.load_model(MODEL_PATH)

with open(FEATURE_NAMES_PATH, "r") as f:
    feature_names = json.load(f)


def validate_features(features):
    missing = set(feature_names) - set(features)
    extra = set(features) - set(feature_names)
    return missing, extra


def predict(features):
    input_data = pd.DataFrame(
        [[features[name] for name in feature_names]],
        columns=feature_names
    )

    probability = float(model.predict_proba(input_data)[0][1])
    decision = "review" if probability >= THRESHOLD else "approve"

    return probability, decision
