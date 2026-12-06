# AI Arcade

A model-configurable, pixel-art arcade with three AI games, developed for SHRDC Assessment 6 — Introduction to Application Design & System Architecture.

## Play

The project includes candidate standalone installers for Windows x64 and Debian/Ubuntu AMD64. The latest verified installer builds passed on both platforms in [Build player installers #43](https://github.com/eydditt/AI-Arcade/actions/runs/47622810248). The `v1.0.0` GitHub Release currently exists as a draft with Windows and Linux installer assets; it has not been published.

To use the launcher, install the relevant package, open AI Arcade, enter the provider/model/key settings, use **Test key**, then select **Start arcade**. Optional Gmail/app-password settings enable reset mail; otherwise reset mail is disabled. Closing the launcher stops its services. Player settings and SQLite data remain in the per-user data folder.

The launcher stores model credentials in a local settings file; they are not encrypted at rest. Do not use a shared Windows account or expose that file.

**Average cost per game:** Not yet measured. The required 20-real-run-per-game report and measured optimization comparison are pending explicit approval. Practice/fake mode is free but is not a real-model cost estimate.

- **Midnight Mansion:** investigate the mansion, question suspects, collect evidence and confirm an accusation.
- **Fridge Wars:** prepare recipes using ingredients and allergy constraints; arcade mode adds orders, catalog, chopping and timing.
- **Quiz Showdown:** compete against AI contestants in assessment and arcade modes.

## Assessment build and verification

**Latest merged assessment implementation:** `19a8e65` on `main` (PR #5).

The project has recorded the following successful verification evidence. Remaining assessment requirements and limitations are listed below and in [Submission status](SUBMISSION_STATUS.md):

| GitHub Actions workflow | Result | Evidence |
|---|---|---|
| Build player installers #8 | Passed — Windows x64 and Linux AMD64 on the v1.0.0 tag | [Build #8](https://github.com/eydditt/AI-Arcade/actions/runs/47555057191) |
| Security verification #13 | Passed | [Security #13](https://github.com/eydditt/AI-Arcade/actions/runs/47552133949) |
| Fake model evaluation #17 | Passed — 60/60 cases | [Evaluation #17](https://github.com/eydditt/AI-Arcade/actions/runs/47552133904) |

The project owner reports that the downloaded Windows installer launched successfully, registration and login worked, and all three games were exercised successfully. The Linux installer build passed in CI; a separate manual Linux installation is not claimed.

The routed frontend, separate game pages and leaderboards, account-response checks, token-budget controls and benchmark tooling from [PR #5](https://github.com/eydditt/AI-Arcade/pull/5) have been squash-merged into `main` as commit `19a8e65`. On the merged PR head, Security verification #98 and both Windows/Linux installer build jobs in Build #43 passed. The fake evaluation remains the previously recorded 60/60 run; it was not represented as a new run. These results are assessment evidence, not a production security certification or an official grading result.

## Model configuration

The launcher allows the user to configure the model provider, model ID and API key. The backend uses shared provider configuration through `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` and optional `LLM_BASE_URL`. Automated evaluation uses the fake provider so regression checks do not require paid model calls.

Provider configuration is separated from game logic. Automated fake-mode coverage does not establish model quality or prove that every live provider has been validated.

## Troubleshooting

- **The app does not open:** confirm the installer matches your operating system and architecture, then launch AI Arcade again. If it still fails, include the operating system and the non-secret error message when reporting the issue.
- **The model connection fails:** check the provider, exact model ID and API key in first-run settings, use **Test key**, and confirm your provider account has quota and network access.
- **Forgot password is unavailable:** password reset requires the optional email settings. Configure them on first run or ask the developer to enable the local Mailpit setup for development.
- **A game is busy or slow:** wait for the current request to finish; do not start a second cooking job while the first is running.
- **Do not share credentials:** never paste API keys, passwords, reset links or private settings files into a bug report.

## Pages and leaderboard rules

The Nuxt app exposes these browser routes:

- `/login` — sign in, register or recover an account.
- `/` — authenticated game picker.
- `/games/mystery`, `/games/kitchen`, `/games/quiz` — the three game screens.
- `/games/mystery/leaderboard`, `/games/kitchen/leaderboard`, `/games/quiz/leaderboard` — separate leaderboard pages.

Each leaderboard shows the top ten with username and Game ID (never email), plus the signed-in player's personal rank even when outside the top ten. Ranking is server-owned:

| Game | Ranking rule |
|---|---|
| Midnight Mansion | Most cases solved, then fewest questions used |
| Fridge Wars | Highest total official critic score for served dishes, then fewest redos |
| Quiz Showdown | Highest total points, then most completed games |

## Known limitations

- Fake-mode evaluation is not a real-model quality benchmark.
- Real model calls have pre-call per-game, daily and monthly token reservations (defaults: 60,000 / 200,000 / 2,000,000 tokens); the Developer build shares counters through Redis.
- The real-model benchmark and measured optimization comparison remain incomplete. The attempted OpenAI warm-up failed with HTTP 429 before verifiable usage/cost was returned; token counts and cost are unknown. No real-model report or comparison is claimed.
- Mystery suspect replies use a word-by-word reveal in the Nuxt UI; the backend response is currently buffered rather than streamed token-by-token.
- Kitchen and Quiz in-memory game/job state is not durable across service restarts.
- A comprehensive independent penetration test and production certification have not been performed.
- The Windows installer was manually tested by the project owner on their machine; separate clean-machine verification remains a release consideration.

## Developer and evidence links

[Developer guide](DEVELOPING.md) · [Architecture](ARCHITECTURE.md) · [AI harness](HARNESS.md) · [Security](SECURITY.md) · [Production plan](PRODUCTION.md) · [Final submission status](SUBMISSION_STATUS.md)

Do not upload `.env`, session tokens, runtime checkpoints, private traces or logs.
