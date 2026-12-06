import time
import json
import logging
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

CALLS = []

import os
log_dir = Path(os.environ.get("ARCADE_LOG_DIR", str(Path(__file__).resolve().parent.parent / "logs")))
log_dir.mkdir(parents=True,exist_ok=True)

def event(service, step, outcome="ok", **fields):
    logger = logging.getLogger("arcade." + service)
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not logger.handlers:
        handler = RotatingFileHandler(
            log_dir / (service + ".jsonl"),
            maxBytes=5000000,
            backupCount=3,
            encoding="utf-8"
        )
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)

    row = {
        "time": datetime.now(timezone.utc).isoformat(),
        "service": service,
        "level": "INFO" if outcome == "ok" else "WARNING",
        "step": step,
        "outcome": outcome,
        **fields
    }

    logger.info(json.dumps(row))

def record(game, step, started, input_tokens,
           output_tokens, model, outcome="ok", retries=0, **diagnostics):

    ended = time.time()

    row = {
        "game": game,
        "step": step,
        "started_at": datetime.fromtimestamp(
            started, timezone.utc
        ).isoformat(),
        "ended_at": datetime.fromtimestamp(
            ended, timezone.utc
        ).isoformat(),
        "latency_s": ended - started,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "model": model,
        "outcome": outcome,
        "retries": retries
    }
    # Only allow-listed, non-content provider diagnostics may be persisted.
    for key in ("error_type", "provider_status_code", "provider_error_code", "provider_request_id"):
        value = diagnostics.get(key)
        if value is not None:
            row[key] = value

    from shared.arcade import setting
    import math
    row["cost_usd"] = None
    try:
        ip,op=float(setting("PRICE_INPUT_PER_M","0")),float(setting("PRICE_OUTPUT_PER_M","0"))
        if model=="fake":row["cost_usd"]=0.0
        elif input_tokens is not None and output_tokens is not None and all(math.isfinite(v) and v>=0 for v in (ip,op)) and (ip or op or os.getenv("ARCADE_ALLOW_ZERO_PRICING")=="1"):
            row["cost_usd"]=(input_tokens*ip+output_tokens*op)/1_000_000
    except (ValueError,TypeError):pass
    try:
        from shared.game_logging import context
        row.update({k:v for k,v in context.get().items() if k not in row})
    except ImportError: pass
    CALLS.append(row)

    event(game, step, outcome, **{
        k: v for k, v in row.items()
        if k not in {"game", "step", "outcome"}
    })

    from shared.tracing import record_usage
    record_usage(row)
    return row
