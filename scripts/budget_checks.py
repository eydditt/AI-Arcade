"""Offline tests for the shared per-player and per-game token budget."""
import os

os.environ['REDIS_URL'] = 'memory://'
os.environ['ARCADE_GAME_TOKEN_BUDGET'] = '300'
os.environ['ARCADE_DAILY_TOKEN_BUDGET'] = '800'
os.environ['ARCADE_MONTHLY_TOKEN_BUDGET'] = '2000'

from shared.budget import reserve_budget, settle_budget, _MEMORY
from shared.game_logging import context

PARAMS = {'model': 'openai/gpt-6-luna', 'messages': [{'role': 'user', 'content': 'hello'}], 'max_tokens': 128}

def expect(label, fn):
    try:
        assert fn()
        print(label, 'PASS', flush=True)
    except Exception as exc:
        print(label, 'FAIL', type(exc).__name__, flush=True)
        raise

def with_context(player, game, game_id, fn):
    token = context.set({'player_id': player, 'game': game, 'game_id': game_id})
    try:
        return fn()
    finally:
        context.reset(token)

def main():
    _MEMORY.clear()
    expect('No player context skips player budget', lambda: reserve_budget(PARAMS) is None)

    def settle_small():
        hold = reserve_budget(PARAMS)
        if not hold:
            return False
        settle_budget(hold, (10, 5))
        return True
    expect('Provider usage settles reserved tokens', lambda: with_context('AA-111111111111', 'mystery', 'a'*32, settle_small))

    def game_limit():
        hold = reserve_budget(PARAMS)
        if not hold:
            return False
        # Retain the conservative reservation to simulate an unknown provider usage.
        try:
            reserve_budget(PARAMS)
            return False
        except RuntimeError as exc:
            return 'Token budget reached' in str(exc)
    expect('Per-game token budget blocks before next provider call', lambda: with_context('AA-222222222222', 'mystery', 'b'*32, game_limit))

    def separate_games_share_daily_budget():
        first = reserve_budget(PARAMS)
        if not first:
            return False
        settle_budget(first, (10, 5))
        second = with_context('AA-333333333333', 'quiz', 'c'*32, lambda: reserve_budget(PARAMS))
        return bool(second)
    expect('Per-game reservations use isolated game IDs', lambda: with_context('AA-333333333333', 'mystery', 'd'*32, separate_games_share_daily_budget))

    def daily_limit():
        for index in range(3):
            token = context.set({**context.get(), 'game_id': f'{index:032x}'})
            try:
                hold = reserve_budget(PARAMS)
                if not hold:
                    return False
                # Retain the reservation: unknown usage must not free budget.
            finally:
                context.reset(token)
        try:
            token = context.set({**context.get(), 'game_id': 'f'*32})
            try:
                reserve_budget(PARAMS)
                return False
            finally:
                context.reset(token)
        except RuntimeError as exc:
            return 'Token budget reached' in str(exc)
    expect('Daily token budget blocks across games', lambda: with_context('AA-444444444444', 'quiz', 'e'*32, daily_limit))

    def monthly_limit():
        from datetime import datetime, timezone
        month = datetime.now(timezone.utc).strftime('%Y-%m')
        key = f'arcade:tokens:monthly:AA-555555555555:{month}'
        _MEMORY[key] = 1990
        try:
            reserve_budget(PARAMS)
            return False
        except RuntimeError as exc:
            return 'Token budget reached' in str(exc)
    expect('Monthly token budget blocks before provider call', lambda: with_context('AA-555555555555', 'mystery', 'f'*32, monthly_limit))

if __name__ == '__main__':
    main()
