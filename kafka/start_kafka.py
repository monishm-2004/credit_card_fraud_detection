import socket
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
KAFKA_DIR = PROJECT_ROOT / ".kafka" / "kafka_2.13-4.4.0"
CONFIG_PATH = PROJECT_ROOT / "kafka" / "server.properties"


def is_kafka_running(host="localhost", port=9092):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1)
        return sock.connect_ex((host, port)) == 0


def main():
    if is_kafka_running():
        print("Kafka is already running on localhost:9092.")
        return

    if not KAFKA_DIR.exists():
        print(f"Kafka not found at {KAFKA_DIR}")
        print("Download Kafka 4.4.0 and extract it there first.")
        return

    try:
        subprocess.run(
            [str(KAFKA_DIR / "bin" / "kafka-server-start.sh"), str(CONFIG_PATH)],
            check=True
        )
    except subprocess.CalledProcessError as e:
        print(f"Kafka failed to start (exit code {e.returncode}).")
        print("Check that ports 9092/9093 are free and the log directory is not locked.")


if __name__ == "__main__":
    main()
