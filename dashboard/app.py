import os
from datetime import datetime

import pandas as pd
import requests
import streamlit as st

DEFAULT_API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

st.set_page_config(
    page_title="Fraud Detection Dashboard",
    page_icon="💳",
    layout="wide",
)

st.title("Real-Time Credit Card Fraud Detection")
st.caption("Live view of transactions processed by the FastAPI inference service")

with st.sidebar:
    st.header("Settings")
    api_url = st.text_input("API URL", value=DEFAULT_API_URL)
    refresh_seconds = st.slider(
        "Auto-refresh (seconds)", min_value=2, max_value=60, value=5
    )
    limit = st.slider(
        "Transactions to show", min_value=10, max_value=200, value=50
    )
    st.divider()
    st.caption("Data source: GET /stats and GET /transactions")


def fetch_stats(base_url):
    response = requests.get(f"{base_url}/stats", timeout=5)
    response.raise_for_status()
    return response.json()


def fetch_recent_transactions(base_url, limit, total):
    # The API returns transactions oldest-first, so start at the end.
    offset = max(0, total - limit)
    response = requests.get(
        f"{base_url}/transactions",
        params={"limit": limit, "offset": offset},
        timeout=5,
    )
    response.raise_for_status()
    transactions = response.json()
    return list(reversed(transactions))


@st.fragment(run_every=refresh_seconds)
def live_dashboard():
    try:
        stats = fetch_stats(api_url)
        transactions = fetch_recent_transactions(
            api_url, limit, stats["total_transactions"]
        )
    except requests.exceptions.RequestException as e:
        st.error(f"Could not reach the API at {api_url}: {e}")
        return

    total = stats["total_transactions"]
    approved = stats["approved_transactions"]
    review = stats["review_transactions"]
    review_rate = (review / total * 100) if total else 0.0

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Transactions", total, border=True)
    col2.metric("Approved", approved, border=True)
    col3.metric("Sent to Review", review, border=True)
    col4.metric("Review Rate", f"{review_rate:.1f}%", border=True)

    st.subheader("Decision Breakdown")
    chart_data = pd.DataFrame(
        {"Decision": ["Approve", "Review"], "Count": [approved, review]}
    ).set_index("Decision")
    st.bar_chart(chart_data,horizontal=True)

    st.subheader("Recent Transactions")
    if transactions:
        df = pd.DataFrame(transactions)
        df = df[["id", "amount", "fraud_probability", "decision"]]
        df.columns = ["ID", "Amount", "Fraud Probability", "Decision"]
        st.dataframe(
            df,
            hide_index=True,
            column_config={
                "Amount": st.column_config.NumberColumn(format="$%.2f"),
                "Fraud Probability": st.column_config.ProgressColumn(
                    min_value=0.0, max_value=1.0, format="%.4f"
                ),
            },
        )
    else:
        st.info("No transactions yet.")

    st.caption(f"Last updated: {datetime.now().strftime('%H:%M:%S')}")


live_dashboard()
