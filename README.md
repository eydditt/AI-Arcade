# AI Arcade

A model-configurable, pixel-art arcade with three AI games, developed for SHRDC Assessment 6 — Introduction to Application Design & System Architecture.

## Assessment build and verification

**Latest verified application commit:** `96be105` on `main`.

The project has recorded the following successful verification evidence. Remaining assessment requirements and limitations are listed below and in [Submission status](SUBMISSION_STATUS.md):

| GitHub Actions workflow | Result | Evidence |
|---|---|---|
| Build player installers #8 | Passed — Windows x64 and Linux AMD64 on the v1.0.0 tag | [Build #8](https://github.com/eydditt/AI-Arcade/actions/runs/47555057191) |
| Security verification #13 | Passed | [Security #13](https://github.com/eydditt/AI-Arcade/actions/runs/47552133949) |
| Fake model evaluation #17 | Passed — 60/60 cases | [Evaluation #17](https://github.com/eydditt/AI-Arcade/actions/runs/47552133904) |

The project owner reports that the downloaded Windows installer launched successfully, registration and login worked, and all three games were exercised successfully. The Linux installer build passed in CI; a separate manual Linux installation is not claimed.

The routed leaderboard and authenticated-response audit update is available in [draft PR #5](https://github.com/eydditt/AI-Arcade/pull/5); its Nuxt production build and Security verification #25 passed, including the expanded 28-check account suite and secret scan. It has not yet been merged. These results are assessment evidence, not a production security certification or an official grading result.

## Model configuration

The launcher allows the user to configure the model provider, model ID and API key. The backend uses shared provider configuration through `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` and optional `LLM_BASE_URL`. Automated evaluation uses the fake provider so regression checks do not require paid model calls.

Provider configuration is separated from game logic. Automated fake-mode coverage does not establish model quality or prove that every live provider has been validated.

## Play

The project includes candidate standalone installers for Windows x64 and Debian/Ubuntu AMD64. The successful CI artifacts are available from [Build player installers #8](https://github.com/eydditt/AI-Arcade/actions/runs/47555057191). A `v1.0.0` tag triggers the repository workflow to rebuild both installers and create a draft GitHub release after both builds pass.

To use the launcher, install the relevant package, open AI Arcade, enter the provider/model/key settings, use **Test key**, then select **Start arcade**. Optional Gmail/app-password settings enable reset mail; otherwise reset mail is disabled. Closing the launcher stops its services. Player settings and SQLite data remain in the per-user data folder.

The launcher stores model credentials in a local settings file; they are not encrypted at rest. Do not use a shared Windows account or expose that file.

- **Midnight Mansion:** investigate the mansion, question suspects, collect evidence and confirm an accusation.
- **Fridge Wars:** prepare recipes using ingredients and allergy constraints; arcade mode adds orders, catalog, chopping and timing.
- **Quiz Showdown:** compete against AI contestants in assessment and arcade modes.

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
- Real model calls have pre-call per-game, daily and monthly token reservations (defaults: 40,000 / 200,000 / 2,000,000 tokens); the Developer build shares counters through Redis.
- Cross-provider live validation and a measured real-model benchmark remain outstanding.
- Mystery suspect replies use a word-by-word reveal in the Nuxt UI; the backend response is currently buffered rather than streamed token-by-token.
- Kitchen and Quiz in-memory game/job state is not durable across service restarts.
- A comprehensive independent penetration test and production certification have not been performed.
- The Windows installer was manually tested by the project owner on their machine; separate clean-machine verification remains a release consideration.

## Developer and evidence links

[Developer guide](DEVELOPING.md) · [Architecture](ARCHITECTURE.md) · [AI harness](HARNESS.md) · [Security](SECURITY.md) · [Production plan](PRODUCTION.md) · [Final submission status](SUBMISSION_STATUS.md)

Do not upload `.env`, session tokens, runtime checkpoints, private traces or logs.
