# Architecture

```mermaid
flowchart LR
 B[Browser] --> N[Nuxt 4 server /api allowlist]
 N --> G[FastAPI gateway]
 G --> P[(PostgreSQL accounts and results)]
 G --> R[(Redis limits and token budgets)]
 G --> M[LangGraph mystery]
 G --> K[CrewAI kitchen]
 G --> Q[Google ADK quiz]
 M --> C[(SQLite checkpoints)]
 M --> A[Shared provider configuration / LiteLLM]
 K --> A
 Q --> A
 A --> L[Configured model provider or fake mode]
```

LangGraph is appropriate for a long-lived investigation: routed nodes update shared typed state and pause at accusation confirmation. CrewAI represents cooking as four specialist jobs with a feedback loop. ADK expresses parallel independent contestants. Python owns outcomes, input validation, limits, scoring and allergy checks; models generate dialogue, recipes and picks. Provider and model are selected by `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, and optional `LLM_BASE_URL`. Real CrewAI uses a custom BaseLLM adapter and ADK uses its LiteLLM client hook; both now route provider calls through the shared meter with provider-reported usage (runtime verification pending). fake mode substitutes outputs (not full provider-level agent execution). OpenAI connectivity was demonstrated; other providers require tests.

## One click

The browser requests `/api/games/{game}/games/{id}/ask` (mystery example). Nitro checks the method and path, forwards the cookie only to the configured gateway, and forwards status, headers and response. Gateway validates the access JWT and account token version, applies Redis limits, and forwards the player's Game ID and an internal credential to the loopback game service. The service verifies ownership and dispatches to a graph node. A model response returns through the same chain; terminal results are inserted once using a unique game-instance constraint. The gateway propagates a request ID for tracing, and game boundary logs include request/game/player metadata. A 401 prompts sign-in, 429 carries Retry-After, model and network failures are returned as friendly errors. The client cannot post leaderboard scores directly. HTTP is a local developer path; use TLS for demo and network access.

## Browser routes

| Path | Purpose |
|---|---|
| `/login` | Sign in, register and account recovery |
| `/` | Authenticated game picker |
| `/games/mystery`, `/games/kitchen`, `/games/quiz` | Individual game screens |
| `/games/mystery/leaderboard`, `/games/kitchen/leaderboard`, `/games/quiz/leaderboard` | Separate leaderboard pages |

The game shell uses a Nuxt optional catch-all page so route changes keep the active in-memory game component mounted. Signed-out visitors are redirected to `/login`; the gateway still enforces authentication independently. Returning to the picker does not sign the player out.

## API routes

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Gateway health |
| POST | `/api/auth/register`, `/api/auth/login` | Account and session |
| POST | `/api/auth/refresh`, `/api/auth/logout`, `/api/auth/logout-everywhere` | Session lifecycle |
| POST | `/api/auth/forgot`, `/api/auth/reset` | Password reset |
| GET | `/api/me` | Public player identity |
| POST | `/api/account/password`, `/api/account/username`, `/api/account/delete` | Account changes |
| POST | `/api/games/{game}/games` | Start game |
| GET | `/api/games/{game}/games/{id}` | Read owned game or job |
| POST | `/api/games/mystery/games/{id}/{ask,search,files,accuse,confirm}` | Investigation |
| POST | `/api/games/kitchen/games/{id}/cook` | Cook or arcade preparation |
| POST | `/api/games/quiz/games/{id}/answer` | Answer current round |
| GET | `/api/leaderboard/{game}` | Separate leaderboard |

Internal game endpoints mirror the game paths without `/api/games/{game}`; protected by shared secret and Game ID. In Compose only the gateway is accessible inside the private Docker network; games share the backend container and listen on loopback. Separate venvs prevent dependency conflicts.

## Known limitations

Mystery suspect dialogue is presented with a word-by-word reveal animation in the Nuxt UI, but the service response is buffered rather than token-streamed. Kitchen/quiz memory state is not durable across restart. The quiz writer's key is private but fact-checker disagreement is not yet used to reject a bad question. The arcade and assessment quiz modes currently share the leaderboard, so scores are not directly comparable. Token reservations are enforced before provider calls using Redis in the Developer build and process-local counters in the single-player build; actual usage settles the reservation. Configurable defaults are 60,000 tokens per game, 200,000 per player per day and 2,000,000 per player per month. Optional Langfuse generation traces can capture full model inputs/outputs only with `LANGFUSE_CAPTURE_CONTENT=true`; credentials and transport headers are excluded. A live restricted Langfuse deployment, retention/access policy and cross-provider validation still need verification. The new metering adapters require real pilot verification.
