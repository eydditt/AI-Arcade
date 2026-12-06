# Developer guide

## Prerequisites

Python 3.11+, Node.js compatible with the locked Nuxt version (use a current LTS), Docker with Compose and Git. Each Python service uses its own virtual environment.

## Docker developer build

Copy `.env.example` to `.env` if it does not exist. Set `LLM_PROVIDER=fake` and `LLM_MODEL=fake` for free practice. The compose stack supplies internal service addresses, database and mail settings and generates JWT/internal secrets if blank. The example database password is for a loopback/private development network only; set `ARCADE_DEV_DB_PASSWORD` to a unique URL-safe value for a new deployment before creating its volume. Never reuse a production password. No databases or game ports are published by Compose.

Stop only existing AI Arcade Nuxt on port 3100 before running Compose, not unrelated containers. Run `docker compose config --quiet`, `docker compose up --build -d`, `docker compose ps`, then visit http://localhost:3100. Mailpit: http://localhost:8026. The stack has a separate database volume from the previously created manual development containers. Do not run `down -v` unless you intentionally want to delete its data. `docker compose down` stops this stack only.

The optional TLS profile is enabled with `docker compose --profile tls up -d`. It publishes HTTPS on host port 8443 and HTTP redirect on host port 8180 (mapped to Caddy's container port 8080). Trust the local Caddy CA before testing the HTTPS certificate. The TLS profile and local transport checks were exercised on 4 December 2026; see SECURITY.md for the evidence and its revocation-check limitation.

## Manual development (Windows environment)

From the project root: create `.env` with local PostgreSQL/Redis/Mailpit addresses and random secrets. Create one venv per service: `python -m venv gateway/.venv` (repeat for mystery, kitchen, quiz). Install `requirements.txt` into the matching interpreter. Windows scripts `start_gateway.cmd`, `start_mystery.cmd`, `start_kitchen.cmd`, `start_quiz.cmd` launch the services. Ports are 8100–8103. Run `npm ci` in `frontend/` and launch `node node_modules/@nuxt/cli/bin/nuxi.mjs dev --port 3100` from the physical path. Stop each service using Ctrl+C. On Linux use the appropriate `.venv/bin/python -m uvicorn service.main:app --host 127.0.0.1 --port PORT`.

## Testing

Build the Nuxt application and verify the routed page manifest without making model calls:

```bash
npm ci --prefix frontend
npm run build --prefix frontend
```

The browser routes are `/login`, `/`, `/games/<game>` and `/games/<game>/leaderboard`. The optional catch-all page keeps the active game component mounted when moving between a game screen and its leaderboard.

`python evals/run.py --model fake` starts isolated in-process TestClients in temporary copies using the separate service venvs. No live game state or account is changed. Each of the 20 cases per game is repeated three times by default. `--game mystery` runs one game; `--repeats 5` increases repetition. The real option is opt-in (`--model real --yes`); confirm price and quota first. Tests with explicitly controlled fixtures are labeled in the case descriptions. These tests do not establish real model quality.

The latest verified GitHub Actions run (#17) on commit 96be105 passed all 60 evaluation cases: 20 each for Mystery, Kitchen and Quiz. This is fake-model regression evidence, not a real-model benchmark. See [the workflow run](https://github.com/eydditt/AI-Arcade/actions/runs/47552133904). The evaluation workflow is scoped to game logic and evaluation cases; frontend, documentation and results-only changes do not rerun the suite.

### Bounded real-model benchmark

The assessment report is produced by `report.py` through `scripts/report_worker.py`. It plays the fixed scenarios required by the brief: Mystery (3 interrogations, room search, case-file search and accusation), Fridge Wars (the same five ingredients), and Quiz Showdown (5 rounds). It runs **20 counted games per game**, plus one warm-up per game that is excluded from the CSV. It asks for confirmation and displays the expected minimum model-call count before spending.

Run the complete baseline/optimization comparison from the repository root:

```powershell
python scripts/benchmark_compare.py
```

The script uses direct OpenAI **GPT-6 Luna** and the published standard rates of **$0.10 / 1M input tokens** and **$0.50 / 1M output tokens** ([official pricing](https://developers.openai.com/api/docs/pricing)). It fills those two price values into the local `.env` if they are missing or zero, and refuses a different model, provider, custom base URL or conflicting price. Keep `.env` private.

The aggregate application-side budget is capped at **$1.00 USD** (about RM4.18 at RM4.179/USD on 6 Dec 2026), split into $0.50 for baseline and $0.50 for the optimized run. Each provider call reserves a conservative 1.15x estimate before it is sent; automatic retries are disabled. This is an application-side safeguard, not a provider-enforced hard spending limit, so retain a provider account limit as well.

The optimization under test lowers the maximum output from 1,024 to 512 tokens. The script writes one CSV and Markdown report per variant, the baseline `reports/summary.json`, and `reports/optimization_comparison_<date>.md`. The CSV has one row per actual provider call, with the warm-up excluded. The summary includes per-game run count, calls, latency, token totals, cost and error rate, plus the comparison results.

The public-boundary smoke check is `python scripts/smoke.py` (default URL: `http://127.0.0.1:3100`) or `python scripts/smoke.py --url https://localhost:8443` after the local CA is trusted. Use `--origin` only when the browser-facing origin differs from the URL origin. It checks the public boundary without login or paid calls; it is not a comprehensive authenticated response scanner. The same smoke check was run against the Docker deployment and passed all eight checks. There is no `--internal` option in the current script.

## Security verification workflow

The GitHub Actions workflow named `Security verification` runs for pull requests targeting `main` and pushes to `main`. It installs the committed frontend lockfile, runs full and production npm audits, audits `gateway/`, `mystery/`, `kitchen/` and `quiz/` requirements with pip-audit, runs isolated account security checks and scans tracked files plus reachable Git history for secrets. Audit reports and the account-test JSON are retained as a workflow artifact for 14 days.

To reproduce the checks locally:

```bash
npm ci --prefix frontend
npm audit --prefix frontend
npm audit --prefix frontend --omit=dev

python -m pip install --upgrade pip pip-audit
pip-audit -r gateway/requirements.txt
pip-audit -r mystery/requirements.txt
pip-audit -r kitchen/requirements.txt
pip-audit -r quiz/requirements.txt

python -m pip install -r gateway/requirements.txt
python scripts/account_checks.py
PYTHONPATH=. python scripts/budget_checks.py
python scripts/scan_secrets.py
```

The secret scanner is a targeted repository check, not a full Gitleaks or entropy-based scan. Review findings privately and never publish secret values.

## Folder map

`frontend/`: Nuxt 4 routed interface (`app/pages/[[...slug]].vue`), artwork and Nitro allowlisted proxy; `gateway/`: accounts, persistence, JWTs, limits, proxy, leaderboard; `mystery/`: graph and case files; `kitchen/`: agents, Flow and recipe catalog; `quiz/`: ADK panel and question bank; `shared/`: settings, model and recorder; `evals/`: cases and repeat runner; `scripts/`: smoke check and container supervisor.

To add a game, create a separately isolated Python service, require the internal credential, add gateway and Nuxt allowlists, register a picker entry, define code-owned scoring and evaluation cases, and update the grader manifest. Fork or branch, open a pull request, run all checks, review and merge. Never push secrets, caches, data, logs or backups. Freeze and review dependency versions before a release.

## Real benchmark and player builds

Confirm provider pricing/credit allocation; put input/output price per million and `BENCHMARK_MAX_USD` in `.env`. `python report.py --runs 1 --game mystery` is a small real paid pilot. `python report.py --runs 20 --max-usd <approved-usd-cap> --max-calls <approved-call-cap>` runs the full benchmark with the script's interactive confirmation and writes grader CSV/JSON/Markdown only if all 60 measured runs complete. Do not add `--yes` unless the run has been explicitly approved. `--max-usd` and `--max-calls` cap the application-side estimate and model call count; use a provider-enforced quota as the hard cap. Partial measurements are saved in ignored `reports/partial/`. For a measured optimization comparison use `--runs 1 --game mystery --max-output-tokens 512` with the same provider and an approved budget. Do not assert a saving unless the measured comparison supports it. The ADK developer playground (`quiz/agent.py`) can be opened with the quiz environment's `adk web .` from the repository root in real-model mode; this is a separate diagnostic panel and can incur API charges.

`python scripts/account_checks.py` runs isolated SQLite/memory-limiter account tests with no live account changes. `python scripts/scan_secrets.py` compares tracked source and reachable commit blobs with local secret values without printing their values. Run and retain fresh results before claiming those checks passed for a submission.

The `Build player installers` GitHub Actions workflow builds on Windows and Ubuntu using managed standalone Python, isolated per-service dependency directories, bundled Node and Nuxt output. The source repository, including `DEVELOPING.md` and `ARCHITECTURE.md`, is the Developer build; the Player build is the downloadable EXE/DEB. The Developer build shares per-game, daily and monthly token counters through Redis; the standalone Player build uses process-local counters and they reset when its services restart. These are application safeguards, not a substitute for a provider-side spending/quota limit. It runs a fake-model health smoke check of the relocated bundle before making an Inno Setup `.exe` or Debian `.deb`. Manual workflow dispatch creates artifacts; pushing a version tag creates a draft release only if both builds pass. Verify GUI install, first-run model setup, data preservation, stop behavior and actual gameplay on clean machines before publishing. Linux target is Debian/Ubuntu amd64; other distributions/architectures are not claimed. GitHub Actions Build #8 passed for both the Windows x64 EXE and Debian/Ubuntu AMD64 DEB. The Windows installer was manually exercised by the project owner; a separate clean-machine Linux installation is not claimed. [Build #8](https://github.com/eydditt/AI-Arcade/actions/runs/47555057191).
