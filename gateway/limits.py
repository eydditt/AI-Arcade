import time
import uuid
# Redis is loaded only in developer mode.

from datetime import datetime, timezone
from fastapi import HTTPException
from shared.arcade import setting
from gateway import config

from gateway.memory_limits import MemoryLimits
memory = MemoryLimits() if setting("REDIS_URL")=="memory://" else None
if memory:client=None
else:
    import redis
    client=redis.Redis.from_url(setting("REDIS_URL"),decode_responses=True)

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

    member = uuid.uuid4().hex
    wait = memory.take(rule,who,member) if memory else client.eval(
        SLIDING_WINDOW,
        1,
        f"arcade:limit:{rule}:{who}",
        time.time(),
        window,
        cap,
        member
    )

    if wait:
        messages = {
            'new_game': 'New-game limit reached (10 per hour). Existing games remain playable.',
            'action': 'Game action limit reached (30 per minute).',
            'poll': 'Game status refresh limit reached.',
            'leaderboard': 'Leaderboard refresh limit reached.'
        }
        raise too_many(wait, messages.get(rule, 'Too many requests. Please wait.'))
    return member

def release(rule, who, member):
    if memory:memory.release(rule,who,member)
    else:client.zrem(f"arcade:limit:{rule}:{who}", member)

def take_daily_model_action(player_id):
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    key = f"arcade:daily:{player_id}:{date}"

    if memory:count=memory.increment_daily(player_id,date)
    else:
        with client.pipeline(transaction=True) as pipe:
            pipe.incr(key)
            pipe.expire(key,86400)
            count,_=pipe.execute()

    if count > config.DAILY_MODEL_ACTIONS:
        raise too_many(3600, "Daily model action budget reached.")
