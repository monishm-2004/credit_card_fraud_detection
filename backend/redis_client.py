import redis

redis_client = redis.Redis(
    host="localhost",
    port=6379,
    db=0,
    decode_responses=True
)


def update_transaction_stats(decision):

    pipe = redis_client.pipeline()

    pipe.hincrby("fraud_detection:stats", "total", 1)
    pipe.hincrby("fraud_detection:stats", decision, 1)

    pipe.execute()