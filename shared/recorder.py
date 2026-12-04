import time
import json
import logging
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

CALLS = []

log_dir = Path(__file__).resolve().parent.parent / "logs"
log_dir.mkdir(exist_ok=True)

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
           output_tokens, model, outcome="ok", retries=0):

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

    CALLS.append(row)

    event(game, step, outcome, **{
        k: v for k, v in row.items()
        if k not in {"game", "step", "outcome"}
    })

    return row
