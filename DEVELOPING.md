# Developer guide

## Prerequisites

Python 3.11+, Node.js compatible with the locked Nuxt version (use a current LTS), Docker with Compose and Git. Each Python service uses its own virtual environment.

## Docker developer build (candidate, must be tested)

Copy `.env.example` to `.env` if it does not exist. Set `LLM_PROVIDER=fake` and `LLM_MODEL=fake` for free practice. The compose stack supplies internal service addresses, database and mail settings and generates JWT/internal secrets if blank. The example database password is for a loopback/private development network only; set `ARCADE_DEV_DB_PASSWORD` to a unique URL-safe value for a new deployment before creating its volume. Never reuse a production password. No databases or game ports are published by Compose.

Stop only existing AI Arcade Nuxt on port 3100 before running Compose, not unrelated containers. Run `docker compose config --quiet`, `docker compose up --build -d`, `docker compose ps`, then visit http://localhost:3100. Mailpit: http://localhost:8026. The stack has a separate database volume from the previously created manual development containers. Do not run `down -v` unless you intentionally want to delete its data. `docker compose down` stops this stack only. `docker compose --profile tls up -d` enables the Caddy candidate on ports 8080 and 8443; trust the local CA before testing. See SECURITY.md.

## Manual development (existing Windows environment)

From the project root: create `.env` with local PostgreSQL/Redis/Mailpit addresses and random secrets. Create one venv per service: `python -m venv gateway/.venv` (repeat for mystery, kitchen, quiz). Install `requirements.txt` into the matching interpreter. Windows scripts `start_gateway.cmd`, `start_mystery.cmd`, `start_kitchen.cmd`, `start_quiz.cmd` launch the services. Ports are 8100–8103. Run `npm ci` in `frontend/` and launch `node node_modules/@nuxt/cli/bin/nuxi.mjs dev --port 3100` from the physical path. Stop each service using Ctrl+C. On Linux use the appropriate `.venv/bin/python -m uvicorn service.main:app --host 127.0.0.1 --port PORT`.

## Testing

`python evals/run.py --model fake` starts isolated in-process TestClients in temporary copies using the separate service venvs. No live game state or account is changed. Each case is repeated three times by default. `--game mystery` runs one game; `--repeats 5` increases repetition. The real option is opt-in (`--model real --yes`); confirm price and quota first. Tests with explicitly controlled fixtures are labeled in the case descriptions. These tests do not establish real model quality. `python scripts/smoke.py --internal` probes the running manual system without login or paid calls. For Docker use `python scripts/smoke.py` (internal games are not exposed to the host).

## Folder map

`frontend/`: Vue interface, artwork and Nitro allowlisted proxy; `gateway/`: accounts, persistence, JWTs, limits, proxy, leaderboard; `mystery/`: graph and case files; `kitchen/`: agents, Flow and recipe catalog; `quiz/`: ADK panel and question bank; `shared/`: settings, model and recorder; `evals/`: cases and repeat runner; `scripts/`: smoke check and container supervisor.

To add a game, create a separately isolated Python service, require the internal credential, add gateway and Nuxt allowlists, register a picker entry, define code-owned scoring and evaluation cases, and update the grader manifest. Fork or branch, open a pull request, run all checks, review and merge. Never push secrets, caches, data, logs or backups. Freeze and review dependency versions before a release.

## Real benchmark and player builds

Confirm provider pricing/credit allocation; put input/output price per million and `BENCHMARK_MAX_USD` in `.env`. `python report.py --runs 1 --game mystery` is a small real paid pilot. `python report.py --runs 20 --yes` runs the full benchmark after confirmation and writes grader CSV/JSON/Markdown only if all 60 measured runs complete. `--max-usd` and `--max-calls` cap the application-side estimate and model call count; use a provider-enforced quota as the hard cap. Partial measurements are saved in ignored `reports/partial/`. For a measured optimization comparison use `--runs 1 --game mystery --max-output-tokens 512` with the same provider and an approved budget. Do not assert a saving unless the measured comparison supports it. The ADK developer playground (`quiz/agent.py`) can be opened with the quiz environment's `adk web .` from the repository root in real-model mode; this is a separate diagnostic panel and can incur API charges.

`python scripts/account_checks.py` runs isolated SQLite/memory-limiter account tests with no live account changes. `python scripts/scan_secrets.py` compares tracked source and reachable commit blobs with local secret values without printing their values.

The `Build player installers` GitHub Actions workflow builds on Windows and Ubuntu using managed standalone Python, isolated per-service dependency directories, bundled Node and Nuxt output. It runs a fake-model health smoke check of the relocated bundle before making an Inno Setup `.exe` or Debian `.deb`. Manual workflow dispatch creates artifacts; pushing a version tag creates a draft release only if both builds pass. Verify GUI install, first-run model setup, data preservation, stop behavior and actual gameplay on clean machines before publishing. Linux target is Debian/Ubuntu amd64; other distributions/architectures are not claimed. The current candidate pipeline has not been executed.
