import redis

STATS_KEY = "fraud_detection:stats"

redis_client = redis.Redis(
    host="localhost",
    port=6379,
    db=0,
    decode_responses=True,
    socket_connect_timeout=1, #api fails fast if redis is down, so we don't want to wait too long   
    socket_timeout=1
)


def update_transaction_stats(decision):

    pipe = redis_client.pipeline()

    pipe.hincrby(STATS_KEY, "total", 1)
    pipe.hincrby(STATS_KEY, decision, 1)

    pipe.execute()


def set_transaction_stats(total, approve, review):

    redis_client.hset(
        STATS_KEY,
        mapping={
            "total": total,
            "approve": approve,
            "review": review
        }
    )
