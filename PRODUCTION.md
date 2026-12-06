# Production plan

## Evaluation in production

Run the offline fake-model evaluation on every pull request that changes game logic or evaluation cases. The latest recorded run on commit `96be105` passed 60/60 cases (20 per game, three repeats per case); this is repeatable application-logic regression evidence, not a real-model quality result. Reject any failed safety case and require at least 90% of normal cases and 100% of edge/attack cases. Re-run real-model evaluations when the model or prompts change, after provider quota and budget approval. Review a small consented, redacted sample weekly; turn failures into regression tests. The production gate policy is defined, but ongoing live production sampling and model-quality monitoring have not been deployed.

## Cost and latency

Measure model latency p50/p95, action latency p50/p95, game latency, provider-reported input/output tokens, cost by model and game, errors and retries. Use 20 actual games per game after a warm-up, not estimates substituted for measured data. Use provider price configuration and enforce per-game, per-player daily and monthly token budgets. The current local implementation reserves estimated input plus maximum output tokens before the call, then settles with provider-reported usage; Redis is used in the Developer build and process-local counters in the Player build. The current daily counter tracks model actions, not token dollars; exact budgets need implementation. Start with provisional alerts: p95 player-action latency over 20 seconds, error rate over 5% over 15 minutes, and spend over 80% of an approved daily cap. Recalibrate based on observed data. Use bounded timeouts and capped retries; stop calls when quota is depleted. Re-run reports after each model or prompt change and compare before/after optimizations.

## Logging and privacy

JSON fields: UTC time, service, level, request ID, Game ID (not email), game/instance, step, model, latency, provider token counts, cost and outcome. Log rejected inputs and safety failures by category, not raw text. Rotate at 5 MB with three backups; set retention and access restrictions before production. An optional Langfuse integration records model-generation spans and provider usage metadata. Set `LANGFUSE_ENABLED=true` to enable it; set `LANGFUSE_CAPTURE_CONTENT=true` only when full model inputs/outputs are approved for a restricted developer-only project with short retention. Credentials and transport headers are excluded from trace payloads. Keep ordinary JSON logs metadata-only: never log passwords, hashes, session tokens, keys, secret answers or raw emails. Monitor error rates and latency by service. The code integration is present; live Langfuse deployment, access policy and retention settings still require environment-level verification.

## Deployment

Terminate TLS at a patched reverse proxy. Do not expose databases, Redis or game services. Use secret storage, resource limits, least-privilege accounts, health checks, encrypted backups and tested restore procedures. Split services across hosts only with authenticated TLS. Audit dependencies and rehearse incident response and revocation. Implement durable job state before multiple worker processes are used.
