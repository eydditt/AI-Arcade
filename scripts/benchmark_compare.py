"""Run baseline and output-cap-optimized 20-game reports under one aggregate spend ceiling."""
import argparse
import csv
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "report.py"
OFFICIAL_INPUT = 0.10
OFFICIAL_OUTPUT = 0.50
DEFAULT_CAP = 1.05
GAMES = ("mystery", "kitchen", "quiz")

def configure_prices():
    env_file = ROOT / ".env"
    if not env_file.exists():
        raise RuntimeError("Missing .env. Configure the OpenAI key locally; never commit it.")
    values = dotenv_values(env_file)
    provider = str(values.get("LLM_PROVIDER") or "").strip().lower()
    model = str(values.get("LLM_MODEL") or "").strip().lower().removeprefix("openai/")
    key = str(values.get("LLM_API_KEY") or "").strip()
    base_url = str(values.get("LLM_BASE_URL") or "").strip()
    if provider != "openai" or model != "gpt-6-luna" or not key or base_url:
        raise RuntimeError("Use direct OpenAI with LLM_MODEL=gpt-6-luna, LLM_API_KEY set, and LLM_BASE_URL blank.")
    expected = {"PRICE_INPUT_PER_M": OFFICIAL_INPUT, "PRICE_OUTPUT_PER_M": OFFICIAL_OUTPUT}
    raw = env_file.read_text(encoding="utf-8-sig")
    for name, price in expected.items():
        current = values.get(name)
        if current not in (None, ""):
            try:
                if float(current) not in (0.0, price):
                    raise RuntimeError(f"{name} does not match the published GPT-6 Luna standard price.")
            except ValueError:
                raise RuntimeError(f"{name} is not numeric.") from None
        line = re.compile(rf"(?m)^{re.escape(name)}=.*$")
        replacement = f"{name}={price:g}"
        if line.search(raw):
            raw = line.sub(replacement, raw)
        else:
            raw = raw.rstrip() + "\n" + replacement + "\n"
    env_file.write_text(raw, encoding="utf-8")
    return {**expected, 'LLM_API_KEY': key}

def newest_new_file(folder, pattern, before):
    current = set(folder.glob(pattern))
    created = sorted(current - before, key=lambda p: p.stat().st_mtime)
    if not created:
        raise RuntimeError(f"Report output missing: {pattern}")
    return created[-1]

def pct_change(before, after):
    if before in (None, 0):
        return None
    return (after - before) / before * 100

def csv_total(path):
    with path.open("r", encoding="utf-8", newline="") as f:
        return sum(float(row["cost_usd"]) for row in csv.DictReader(f))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-usd", type=float, default=DEFAULT_CAP)
    parser.add_argument("--output-cap", type=int, default=512)
    args = parser.parse_args()
    if not 0 < args.max_usd <= DEFAULT_CAP:
        parser.error(f"Total benchmark cap must be between zero and {DEFAULT_CAP:.2f} USD.")
    if not 128 <= args.output_cap <= 1024:
        parser.error("Optimization output cap must be 128–1024 tokens.")

    prices = configure_prices()
    baseline_cap = args.max_usd * 0.60
    optimized_cap = args.max_usd - baseline_cap
    min_calls = sum({"mystery": 3, "kitchen": 4, "quiz": 30}[g] * 21 for g in GAMES) * 2
    print("AI ARCADE — REAL COST/LATENCY BENCHMARK")
    print("Model: gpt-6-luna | 20 counted games per game + 1 warm-up per game, twice")
    print(f"Expected minimum provider calls: {min_calls}; more may occur for agent workflows.")
    print(f"Baseline cap: {baseline_cap:.2f} USD | Optimized cap: {optimized_cap:.2f} USD")
    print(f"Aggregate application-side cap: {args.max_usd:.2f} USD")
    print(f"Optimization under test: maximum output tokens reduced from 1,024 to {args.output_cap}")
    print("No automatic provider retries. Each call reserves a conservative 1.15x estimated cost before sending.")
    if input("Continue? (y/n) ").strip().lower() != "y":
        print("Cancelled; no paid calls were made.")
        return 1

    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    before_csv = set(reports.glob("cost_report_*.csv"))
    before_md = set(reports.glob("cost_report_*.md"))
    baseline_cmd = [sys.executable, str(REPORT), "--runs", "20", "--yes", "--max-usd", f"{baseline_cap:.8f}"]
    env = os.environ.copy()
    env.pop("ARCADE_OUTPUT_CAP", None)
    env["LLM_PROVIDER"] = "openai"
    env["LLM_MODEL"] = "gpt-6-luna"
    env["LLM_API_KEY"] = prices["LLM_API_KEY"]
    env["LLM_BASE_URL"] = ""
    env["PRICE_INPUT_PER_M"] = str(prices["PRICE_INPUT_PER_M"])
    env["PRICE_OUTPUT_PER_M"] = str(prices["PRICE_OUTPUT_PER_M"])
    print("\n=== BASELINE: default 1,024-token ceiling ===", flush=True)
    base_run = subprocess.run(baseline_cmd, cwd=ROOT, env=env, check=False)
    if base_run.returncode != 0:
        print("Baseline did not complete. Optimized phase was not started.")
        return base_run.returncode or 1
    baseline_csv = newest_new_file(reports, "cost_report_*.csv", before_csv)
    baseline_md = newest_new_file(reports, "cost_report_*.md", before_md)
    baseline_summary = json.loads((reports / "summary.json").read_text(encoding="utf-8"))
    before_csv = set(reports.glob("cost_report_*.csv"))
    before_md = set(reports.glob("cost_report_*.md"))

    optimized_cmd = [sys.executable, str(REPORT), "--runs", "20", "--yes", "--max-usd", f"{optimized_cap:.8f}", "--max-output-tokens", str(args.output_cap)]
    print(f"\n=== OPTIMIZED: {args.output_cap}-token output ceiling ===", flush=True)
    opt_run = subprocess.run(optimized_cmd, cwd=ROOT, env=env, check=False)
    if opt_run.returncode != 0:
        print("Optimized phase did not complete. Baseline report is preserved; no improvement is claimed.")
        return opt_run.returncode or 1
    optimized_csv = newest_new_file(reports, "cost_report_*.csv", before_csv)
    optimized_md = newest_new_file(reports, "cost_report_*.md", before_md)
    optimized_summary = json.loads((reports / "summary.json").read_text(encoding="utf-8"))

    comparison = {}
    lines = [
        "# AI Arcade — measured optimization comparison", "",
        "Model: GPT-6 Luna. Each variant completed 20 counted games per game plus one uncounted warm-up per game.",
        f"Aggregate application-side budget ceiling: {args.max_usd:.2f} USD, split evenly between the two variants.",
        f"Optimization: reduce maximum generated output from 1,024 to {args.output_cap} tokens. The benchmark uses actual provider-reported token counts and costs.",
        "", "| Game | Metric | Baseline | Optimized | Change |",
        "|---|---|---:|---:|---:|",
    ]
    metrics = ("success_rate", "calls_avg", "latency_call_p95", "latency_game_p95", "tokens_in_avg", "tokens_out_avg", "cost_game_avg", "cost_game_max", "error_rate", "retry_rate")
    for game in GAMES:
        b = baseline_summary["games"][game]
        o = optimized_summary["games"][game]
        comparison[game] = {}
        for metric in metrics:
            bv, ov = b.get(metric), o.get(metric)
            change = pct_change(bv, ov)
            comparison[game][metric] = {"baseline": bv, "optimized": ov, "change_percent": change}
            change_text = "n/a" if change is None else f"{change:+.2f}%"
            lines.append(f"| {game} | {metric} | {bv:.6g} | {ov:.6g} | {change_text} |")
        change = pct_change(b["cost_game_avg"], o["cost_game_avg"])
        lines.append(f"| {game} | Cost per 100 games | {100*b['cost_game_avg']:.6f} | {100*o['cost_game_avg']:.6f} | {change:+.2f}% |")
        lines.append(f"| {game} | Cost per 1,000 games | {1000*b['cost_game_avg']:.6f} | {1000*o['cost_game_avg']:.6f} | {change:+.2f}% |")

    base_total = sum(baseline_summary["games"][g]["cost_game_avg"] for g in GAMES) / 3
    opt_total = sum(optimized_summary["games"][g]["cost_game_avg"] for g in GAMES) / 3
    base_actual = csv_total(baseline_csv)
    opt_actual = csv_total(optimized_csv)
    lines.extend([
        "", "## Whole arcade", "",
        f"Equal-mix average cost per game: baseline {base_total:.6f} USD; optimized {opt_total:.6f} USD.",
        f"Estimated cost per 100 games: baseline {base_total*100:.6f} USD; optimized {opt_total*100:.6f} USD.",
        f"Estimated cost per 1,000 games: baseline {base_total*1000:.6f} USD; optimized {opt_total*1000:.6f} USD.",
        f"Counted measured cost in the CSVs: baseline {base_actual:.6f} USD; optimized {opt_actual:.6f} USD; total {base_actual+opt_actual:.6f} USD.",
        "", "## Interpretation", "",
        "A lower token ceiling is an optimization only if measured cost/latency improves without a material increase in failures or a loss of successful game completion. Review both full per-run CSVs before drawing a quality conclusion.",
        "", f"Baseline CSV: {baseline_csv.name}", f"Optimized CSV: {optimized_csv.name}",
        f"Baseline report: {baseline_md.name}", f"Optimized report: {optimized_md.name}", "",
    ])
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    comparison_path = reports / f"optimization_comparison_{stamp}.md"
    comparison_path.write_text("\n".join(lines), encoding="utf-8")

    baseline_summary["optimization_comparison"] = comparison
    baseline_summary["optimized_report"] = optimized_md.name
    baseline_summary["optimized_csv"] = optimized_csv.name
    (reports / "summary.json").write_text(json.dumps(baseline_summary, indent=2), encoding="utf-8")
    with baseline_md.open("a", encoding="utf-8") as f:
        f.write("\n\n## Optimization comparison\n\n")
        f.write(f"Measured comparison: {comparison_path.name}. Baseline and optimized per-call records are in {baseline_csv.name} and {optimized_csv.name}.\n")
    print("\nCompleted both variants. Baseline remains the canonical summary.json.")
    print(f"Comparison: {comparison_path}")
    print(f"Prices: input {prices['PRICE_INPUT_PER_M']:.2f}/1M, output {prices['PRICE_OUTPUT_PER_M']:.2f}/1M USD")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
