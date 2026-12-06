"""Regression checks for player token-budget settlement at the provider boundary.

No network or model calls are made; LiteLLM is replaced with a local stub.
"""
import asyncio
import os
import sys
from types import SimpleNamespace
from unittest.mock import patch

os.environ.pop("ARCADE_BENCHMARK_MAX_USD", None)
os.environ["LANGFUSE_ENABLED"] = "false"

import shared.meter as meter

PARAMS = {"model": "openai/gpt-6-luna", "messages": [{"role": "user", "content": "test"}]}

def check(label, fn):
    assert fn(), label
    print(label, "PASS", flush=True)

def sync_success():
    settled = []
    fake = SimpleNamespace(completion=lambda **kwargs: {
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        "choices": []
    })
    with patch.dict(sys.modules, {"litellm": fake}), \
         patch.object(meter, "reserve_budget", return_value={"reservation": 1}), \
         patch.object(meter, "reserve", return_value=None), \
         patch.object(meter, "settle_budget", side_effect=lambda hold, usage: settled.append(usage)), \
         patch.object(meter, "settle"), patch.object(meter, "record"):
        meter.call("mystery", "test", **PARAMS)
    return settled == [(10, 5)]

def sync_unknown_usage_retains_reservation():
    settled = []
    fake = SimpleNamespace(completion=lambda **kwargs: {"choices": []})
    with patch.dict(sys.modules, {"litellm": fake}), \
         patch.object(meter, "reserve_budget", return_value={"reservation": 1}), \
         patch.object(meter, "reserve", return_value=None), \
         patch.object(meter, "settle_budget", side_effect=lambda hold, usage: settled.append(usage)), \
         patch.object(meter, "settle"), patch.object(meter, "record"):
        meter.call("mystery", "test", **PARAMS)
    return settled == [(None, None)]

def sync_failure_before_provider_releases_reservation():
    settled = []
    called = []
    fake = SimpleNamespace(completion=lambda **kwargs: called.append(True))
    with patch.dict(sys.modules, {"litellm": fake}), \
         patch.object(meter, "reserve_budget", return_value={"reservation": 1}), \
         patch.object(meter, "reserve", side_effect=meter.MeterError("budget stop")), \
         patch.object(meter, "settle_budget", side_effect=lambda hold, usage: settled.append(usage)), \
         patch.object(meter, "settle"), patch.object(meter, "record"):
        try:
            meter.call("mystery", "test", **PARAMS)
        except meter.MeterError:
            pass
        else:
            return False
    return not called and settled == [(0, 0)]

def async_success():
    settled = []
    async def completion(**kwargs):
        return {"usage": {"input_tokens": 7, "output_tokens": 3}, "choices": []}
    fake = SimpleNamespace(acompletion=completion)
    with patch.dict(sys.modules, {"litellm": fake}), \
         patch.object(meter, "reserve_budget", return_value={"reservation": 1}), \
         patch.object(meter, "reserve", return_value=None), \
         patch.object(meter, "settle_budget", side_effect=lambda hold, usage: settled.append(usage)), \
         patch.object(meter, "settle"), patch.object(meter, "record"):
        asyncio.run(meter.acall("quiz", "test", **PARAMS))
    return settled == [(7, 3)]

if __name__ == "__main__":
    check("Sync call settles actual usage without benchmark USD cap", sync_success)
    check("Unknown provider usage retains reservation", sync_unknown_usage_retains_reservation)
    check("Pre-provider budget rejection releases reservation", sync_failure_before_provider_releases_reservation)
    check("Async call settles actual usage without benchmark USD cap", async_success)
