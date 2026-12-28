from pathlib import Path

from streamlit.testing.v1 import AppTest

DASHBOARD_PATH = Path(__file__).resolve().parent.parent / "dashboard" / "app.py"


def test_dashboard_renders():

    at = AppTest.from_file(str(DASHBOARD_PATH), default_timeout=30)
    at.run()

    # The app should render without exceptions or API errors
    assert not at.exception
    assert not at.error

    labels = [metric.label for metric in at.metric]

    assert "Total Transactions" in labels
    assert "Approved" in labels
    assert "Sent to Review" in labels
    assert "Review Rate" in labels

    # With data the table is rendered; with an empty DB the empty-state message is shown
    assert len(at.dataframe) == 1 or len(at.info) == 1
