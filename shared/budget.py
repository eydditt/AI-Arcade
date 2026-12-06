"""Per-player daily and per-game token budgets for real model calls.

Reservations happen before the provider call. Actual provider token usage settles
the reservation afterward. If usage is unavailable, the reservation is retained
until its TTL expires, failing closed rather than silently allowing extra spend.
"""
import json
import math
import os
import threading
from datetime import datetime, timezone

from shared.arcade import setting
from shared.game_logging import context

_LOCK = threading.RLock()
_MEMORY = {}
_CLIENT = None
_LUA_RESERVE = """
local current = tonumber(redis.call('GET', KEYS[1]) or '0')
local amount = tonumber(ARGV[1])
local cap = tonumber(ARGV[2])
if current + amount > cap then return 0 end
redis.call('INCRBY', KEYS[1], amount)
redis.call('EXPIRE', KEYS[1], tonumber(ARGV[3]))
return 1
"""

def _client():
    global _CLIENT
    url = setting('REDIS_URL', 'memory://')
    if url == 'memory://':
        return None
    if _CLIENT is None:
        import redis
        _CLIENT = redis.Redis.from_url(url, decode_responses=True)
    return _CLIENT

def _limits():
    try:
        game = int(setting('ARCADE_GAME_TOKEN_BUDGET', '60000'))
        daily = int(setting('ARCADE_DAILY_TOKEN_BUDGET', '200000'))
        monthly = int(setting('ARCADE_MONTHLY_TOKEN_BUDGET', '2000000'))
    except ValueError:
        raise RuntimeError('Token budget settings must be integers.') from None
    if game < 1 or daily < game or monthly < daily:
        raise RuntimeError('Token budgets must satisfy monthly >= daily >= per-game > 0.')
    return game, daily, monthly

def _estimate(params):
    payload = json.dumps(
        {'messages': params.get('messages'), 'tools': params.get('tools')},
        default=str, ensure_ascii=False
    ).encode('utf-8')
    prompt = math.ceil(len(payload) / 3) + 64
    output = max(
        int(params.get('max_tokens') or 0),
        int(params.get('max_completion_tokens') or 0),
        1024 if not params.get('max_tokens') and not params.get('max_completion_tokens') else 0
    )
    return prompt + output

def reserve_budget(params):
    """Reserve estimated input + maximum output tokens before calling a provider."""
    fields = context.get()
    player = fields.get('player_id')
    if not isinstance(player, str) or not player:
        return None
    game = fields.get('game')
    game_id = fields.get('game_id')
    game_limit, daily_limit, monthly_limit = _limits()
    amount = _estimate(params)
    now = datetime.now(timezone.utc)
    date = now.strftime('%Y-%m-%d')
    month = now.strftime('%Y-%m')
    reservations = [
        (f'arcade:tokens:monthly:{player}:{month}', monthly_limit, 5356800),
        (f'arcade:tokens:daily:{player}:{date}', daily_limit, 172800)
    ]
    if isinstance(game, str) and isinstance(game_id, str) and game_id:
        reservations.insert(0, (f'arcade:tokens:game:{player}:{game}:{game_id}', game_limit, 86400))
    client = _client()
    completed = []
    try:
        for key, cap, ttl in reservations:
            if client is None:
                with _LOCK:
                    current = _MEMORY.get(key, 0)
                    if current + amount > cap:
                        raise RuntimeError('Token budget reached. Review your current game and usage before trying again.')
                    _MEMORY[key] = current + amount
            else:
                if not client.eval(_LUA_RESERVE, 1, key, amount, cap, ttl):
                    raise RuntimeError('Token budget reached. Start another game tomorrow or review your usage.')
            completed.append((key, ttl))
    except Exception:
        for key, _ in completed:
            if client is None:
                with _LOCK:
                    _MEMORY[key] = max(0, _MEMORY.get(key, 0) - amount)
            else:
                client.decrby(key, amount)
        raise
    return {'amount': amount, 'keys': completed}

def settle_budget(reservation, usage):
    """Replace the conservative reservation with actual provider-reported tokens."""
    if reservation is None or not usage or any(x is None for x in usage):
        return
    actual = sum(int(x) for x in usage)
    if actual < 0:
        return
    delta = actual - reservation['amount']
    if not delta:
        return
    client = _client()
    for key, _ in reservation['keys']:
        if client is None:
            with _LOCK:
                _MEMORY[key] = max(0, _MEMORY.get(key, 0) + delta)
        else:
            client.incrby(key, delta)
