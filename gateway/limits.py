import time
import uuid
import redis

from datetime import datetime, timezone
from fastapi import HTTPException
from shared.arcade import setting
from gateway import config

client = redis.Redis.from_url(
    setting("REDIS_URL"),
    decode_responses=True
)

SLIDING_WINDOW = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local cap = tonumber(ARGV[3])

redis.call('ZREMRANGEBYSCORE', key, 0, now-window)

if redis.call('ZCARD', key) >= cap then
    local first = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    return math.max(
        1,
        math.ceil(window-now+tonumber(first[2]))
    )
end

redis.call('ZADD', key, now, ARGV[4])
redis.call('EXPIRE', key, window)

return 0
"""

def too_many(wait, message="Too many requests. Please wait."):
    return HTTPException(
        429,
        message,
        headers={"Retry-After": str(max(1, int(wait)))}
    )

def take(rule, who):
    cap, window = config.LIMITS[rule]

    wait = client.eval(
        SLIDING_WINDOW,
        1,
        f"arcade:limit:{rule}:{who}",
        time.time(),
        window,
        cap,
        uuid.uuid4().hex
    )

    if wait:
        raise too_many(wait)

def take_daily_model_action(player_id):
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    key = f"arcade:daily:{player_id}:{date}"

    with client.pipeline(transaction=True) as pipe:
        pipe.incr(key)
        pipe.expire(key, 86400)
        count, _ = pipe.execute()

    if count > config.DAILY_MODEL_ACTIONS:
        raise too_many(3600, "Daily model action budget reached.")
