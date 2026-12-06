# Real-model cost and latency report

**Status: not generated.** This directory intentionally contains no sample numbers or fabricated report. The required CSV, Markdown report and `summary.json` must come from `report.py` using provider-reported token usage and measured latency.

## Before running

1. Set `LLM_PROVIDER=openai` and confirm the exact OpenAI model ID and current input/output prices per million tokens. The benchmark runner and isolated worker both reject non-OpenAI providers.
2. Put credentials and prices in the local `.env` only. Never commit that file.
3. Set a provider-side spending/quota limit. The script's USD budget is an application-side estimate, not a provider-enforced hard cap.
4. Convert the approved RM spending ceiling into a conservative USD cap using the actual billing exchange rate and fees. Do not assume RM5 authorizes a benchmark automatically.
5. Review the expected model-call count and obtain explicit approval before any real-model run.

## Required full benchmark

From the repository root, after the above checks and approval:

```bash
python report.py --runs 20 --max-usd <approved-usd-cap> --max-calls <approved-call-cap>
```

The script performs one warm-up plus 20 counted runs for each selected game, asks for confirmation unless `--yes` is supplied, stops on its application-side budget/call guard, and writes final grader files only after all three games complete. Do not use `--yes` for an unreviewed run.

Expected outputs after a successful full run:

- `cost_report_<date>.csv`
- `cost_report_<date>.md`
- `summary.json`

Partial runs are not official reports. Provider-reported token counts are required; missing usage prevents a complete report.

## Optimization comparison

The brief also requires one measured optimization comparison. Keep the provider, model, scenario and pricing fixed; change only one parameter (for example, a lower output-token cap), then compare the measured cost, latency and output quality. Do not claim a saving unless the second run demonstrates it. This comparison has not yet been performed.
