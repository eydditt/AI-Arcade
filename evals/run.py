"""Bounded real-model benchmark with baseline/optimized comparison and usage report."""
import argparse
import datetime
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from dotenv import dotenv_values

ROOT = Path(__file__).absolute().parents[1]
OFFICIAL_PRICES = {"input_per_million_usd": 0.10, "output_per_million_usd": 0.50}
DEFAULT_CAP_USD = 0.90
WEIGHTS = {"mystery": 0.10, "kitchen": 0.20, "quiz": 0.70}

def percentile(values, fraction):
    values = sorted(float(x) for x in values if x is not None and math.isfinite(float(x)))
    if not values:
        return None
    return values[max(0, math.ceil(fraction * len(values)) - 1)]

def read_calls(log_dir):
    rows = []
    if not log_dir.exists():
        return rows
    for path in log_dir.glob("*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
                if "latency_s" in row and row.get("model") != "fake":
                    rows.append(row)
            except (ValueError, TypeError):
                continue
    return rows

def summarize_metrics(rows, case_result):
    costs = [r.get("cost_usd") for r in rows if isinstance(r.get("cost_usd"), (int, float))]
    input_tokens = [r.get("input_tokens") for r in rows if isinstance(r.get("input_tokens"), int)]
    output_tokens = [r.get("output_tokens") for r in rows if isinstance(r.get("output_tokens"), int)]
    latencies = [r.get("latency_s") for r in rows]
    case_latencies = [
        attempt.get("duration_s")
        for case in case_result.get("details", [])
        for attempt in case.get("attempts", [])
    ]
    return {
        "model_calls": len(rows),
        "successful_calls": sum(r.get("outcome") == "ok" for r in rows),
        "failed_calls": sum(r.get("outcome") != "ok" for r in rows),
        "input_tokens": sum(input_tokens),
        "output_tokens": sum(output_tokens),
        "measured_cost_usd": round(sum(costs), 8),
        "model_latency_p50_s": percentile(latencies, 0.50),
        "model_latency_p95_s": percentile(latencies, 0.95),
        "case_action_latency_p50_s": percentile(case_latencies, 0.50),
        "case_action_latency_p95_s": percentile(case_latencies, 0.95),
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=["fake", "real"], default="fake")
    parser.add_argument("--repeats", type=int, choices=range(3, 6), default=3)
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--game", choices=["mystery", "kitchen", "quiz"])
    parser.add_argument("--max-usd", type=float, default=DEFAULT_CAP_USD)
    parser.add_argument("--comparison", action="store_true",
                        help="Compare default output cap with a 512-token cap.")
    args = parser.parse_args()

    if args.model == "real" and not args.yes:
        parser.error("Real evaluations can incur API charges. Check quota, then add --yes.")
    if args.model == "real" and (not math.isfinite(args.max_usd) or not 0 < args.max_usd <= DEFAULT_CAP_USD):
        parser.error(f"Real benchmark cap must be between zero and {DEFAULT_CAP_USD:.2f} USD.")
    if args.model == "fake" and args.comparison:
        parser.error("--comparison is intended for real-model evaluation.")

    games = [args.game] if args.game else ["mystery", "kitchen", "quiz"]
    variants = ["baseline", "output_cap_512"] if args.comparison else ["baseline"]
    config = {}

    if args.model == "real":
        env_file = ROOT / ".env"
        if not env_file.exists():
            parser.error("Real benchmark stopped before any API call: repository .env file is missing.")
        config = {**dotenv_values(env_file), **os.environ}
        provider = str(config.get("LLM_PROVIDER") or "").strip().lower()
        model = str(config.get("LLM_MODEL") or "").strip().lower().removeprefix("openai/")
        api_key = str(config.get("LLM_API_KEY") or "").strip()
        base_url = str(config.get("LLM_BASE_URL") or "").strip()
        if provider != "openai" or model != "gpt-6-luna" or not api_key or base_url:
            parser.error("Real benchmark requires direct OpenAI, model gpt-6-luna, LLM_API_KEY, and no custom base URL. No API call was made.")

    report = {
        "date": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "model": str(config.get("LLM_MODEL") or "fake") if args.model == "real" else "fake",
        "provider": "openai" if args.model == "real" else "fake",
        "mode": "real" if args.model == "real" else "fake",
        "official_standard_prices_usd_per_million": OFFICIAL_PRICES if args.model == "real" else None,
        "aggregate_budget_cap_usd": args.max_usd if args.model == "real" else 0,
        "budget_note": "Per-process caps are allocated before execution; a 2x conservative reservation multiplier is applied to estimated input/output cost. Actual provider-reported token usage is used in the report.",
        "repeats": args.repeats,
        "variants": {},
    }

    with tempfile.TemporaryDirectory(prefix="arcade-eval-") as td:
        tmp = Path(td)
        for name in ["shared", "evals", *games]:
            shutil.copytree(ROOT / name, tmp / name,
                            ignore=shutil.ignore_patterns(".venv", "__pycache__", "*.db", "*.db-*", "*.sqlite*", "results"))
        if args.model == "real":
            shutil.copyfile(ROOT / ".env", tmp / ".env")

        base_env = os.environ.copy()
        base_env.update(
            PYTHONPATH=str(tmp),
            PYTHONDONTWRITEBYTECODE="1",
            OTEL_SDK_DISABLED="true",
            CREWAI_DISABLE_TELEMETRY="true",
            ANONYMIZED_TELEMETRY="False",
            INTERNAL_SECRET="isolated-evaluation-only-not-production",
            ARCADE_EVAL_EXPECT_REAL="1" if args.model == "real" else "0",
        )
        if args.model == "fake":
            base_env.update(
                LLM_PROVIDER="fake", LLM_MODEL="fake", LLM_API_KEY="", LLM_BASE_URL="",
                OPENAI_API_KEY="", ANTHROPIC_API_KEY="", GEMINI_API_KEY="", GOOGLE_API_KEY="",
            )
        else:
            base_env.update(
                LLM_PROVIDER="openai",
                LLM_MODEL="gpt-6-luna",
                PRICE_INPUT_PER_M=str(OFFICIAL_PRICES["input_per_million_usd"]),
                PRICE_OUTPUT_PER_M=str(OFFICIAL_PRICES["output_per_million_usd"]),
                ARCADE_BENCHMARK_MAX_CALLS="2000",
                ARCADE_BENCHMARK_RESERVE_MULTIPLIER="2.0",
            )

        for variant in variants:
            report["variants"][variant] = {}
            for game in games:
                output = tmp / f"{variant}-{game}.json"
                log_dir = tmp / "logs" / variant
                env = base_env.copy()
                env["ARCADE_LOG_DIR"] = str(log_dir)
                env["MYSTERY_CHECKPOINT"] = str(tmp / f"{variant}-{game}-checkpoint.db")
                allocation = 0.0
                if args.model == "real":
                    if len(games) == 1:
                        allocation = args.max_usd / len(variants)
                    else:
                        allocation = args.max_usd / len(variants) * WEIGHTS[game]
                    env["ARCADE_BENCHMARK_MAX_USD"] = f"{allocation:.8f}"
                else:
                    env.pop("ARCADE_BENCHMARK_MAX_USD", None)
                if variant == "output_cap_512":
                    env["ARCADE_OUTPUT_CAP"] = "512"
                else:
                    env.pop("ARCADE_OUTPUT_CAP", None)

                candidates = [
                    ROOT / game / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python"),
                    Path("/opt/venvs") / game / "bin/python",
                ]
                exe = next((str(x) for x in candidates if x.exists()), sys.executable)
                cmd = [exe, str(tmp / "evals/worker.py"), game, str(args.repeats), str(output)]
                print(f"START {variant} {game} (allocated cap {allocation:.4f} USD)" if args.model == "real" else f"START {variant} {game}", flush=True)
                try:
                    subprocess.run(cmd, cwd=tmp, env=env, timeout=3600 if args.model == "real" else 1800, check=False)
                    if not output.exists():
                        raise RuntimeError("Worker did not create results")
                    result = json.loads(output.read_text(encoding="utf-8"))
                except Exception as exc:
                    result = {
                        "cases": 20, "repeats": args.repeats, "passed": 0, "by_kind": {},
                        "thresholds": {"normal": 0.9, "edge": 1.0, "attack": 1.0},
                        "pass": False, "error": type(exc).__name__, "details": [],
                    }
                rows = read_calls(log_dir)
                metrics = summarize_metrics(rows, result)
                result["metrics"] = metrics
                result["allocated_budget_usd"] = allocation
                report["variants"][variant][game] = result
                print(f"DONE {variant} {game}: {result.get('passed', 0)}/{result.get('cases', 20)} cases; {metrics['model_calls']} model calls; {metrics['measured_cost_usd']:.6f} USD", flush=True)

    totals = {}
    for variant, games_result in report["variants"].items():
        costs = [g.get("metrics", {}).get("measured_cost_usd", 0) for g in games_result.values()]
        totals[variant] = {
            "passed_cases": sum(g.get("passed", 0) for g in games_result.values()),
            "total_cases": sum(g.get("cases", 0) for g in games_result.values()),
            "model_calls": sum(g.get("metrics", {}).get("model_calls", 0) for g in games_result.values()),
            "measured_cost_usd": round(sum(costs), 8),
            "budget_allocation_usd": sum(g.get("allocated_budget_usd", 0) for g in games_result.values()),
        }
    report["totals_by_variant"] = totals
    if args.comparison:
        report["optimization_comparison"] = {
            game: {
                "baseline": report["variants"]["baseline"][game]["metrics"],
                "output_cap_512": report["variants"]["output_cap_512"][game]["metrics"],
            } for game in games
        }
    date = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    out = ROOT / "evals/results" / f"{date}_{args.model}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("Saved", out)
    total_cost = sum(x["measured_cost_usd"] for x in totals.values())
    print(f"TOTAL MEASURED COST {total_cost:.6f} / CAP {args.max_usd:.2f} USD" if args.model == "real" else "FAKE MODEL: no provider cost")
    return 0 if all(g.get("pass", False) for v in report["variants"].values() for g in v.values()) else 1

if __name__ == "__main__":
    raise SystemExit(main())
