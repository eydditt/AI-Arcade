# AI Arcade

A pixel-art, model-configurable arcade with three AI games for SHRDC Assessment 6.

## Play

**Current distribution: developer preview.** A candidate Windows x64 and Debian/Ubuntu amd64 player-build workflow is provided, but installers are not yet published. When verified release assets exist, download the `.exe` (Windows) or `.deb` (Debian/Ubuntu), install it, open AI Arcade from the applications menu, enter the model provider/ID/key, use Test key, then Start arcade. Optional Gmail/app-password settings enable reset mail; otherwise reset is off. Closing the launcher stops its services. Player settings and SQLite data remain in the per-user data folder; counters are in-memory and reset on restart. Keys are stored in a local user settings file, not encrypted at rest. No Python, Node or Docker should be installed separately on the target machine. The local developer build runs at http://localhost:3100; use https://localhost:8443 for the trusted local HTTPS demo. See [DEVELOPING.md](DEVELOPING.md) for setup. Register a new account, sign in, and choose a game.

- **Midnight Mansion:** click the mansion map and suspects, ask questions, collect evidence and confirm an accusation.
- **Fridge Wars:** assessment mode accepts ingredients and allergies. Arcade mode adds international orders, a recipe catalog, chopping and timing. The official critic score and preparation performance are distinct.
- **Quiz Showdown:** assessment mode has five rounds; arcade mode has ten. Compete against Rookie, Professor and Joker AI contestants. Offline practice contestants are deterministic/stochastic simulations rather than real model agents.

The real provider and model are configured only on the backend in `.env`. No API key is needed for fake mode. A connection test against the configured OpenAI model succeeded in the original local development environment, but additional provider and complete real-game tests remain to be verified.

## Cost and troubleshooting

Average measured real cost per game: **not yet available**. Do not interpret fake-mode zero cost as real cost. See [PRODUCTION.md](PRODUCTION.md) for monitoring and budgeting.

If a 429 occurs, wait for the Retry-After interval. Keep the rate limiter enabled. If the game is unavailable, check backend health and provider configuration. Nuxt on Windows should be started with its direct Node entry point when paths contain `&` or are mapped using `subst`.

## Developer and evidence links

[Developer guide](DEVELOPING.md) · [Architecture](ARCHITECTURE.md) · [AI harness](HARNESS.md) · [Security](SECURITY.md) · [Production](PRODUCTION.md)

## Status

This repository is a working development implementation, not a certified release. See [SUBMISSION_STATUS.md](SUBMISSION_STATUS.md) for outstanding assessment items. Do not upload `.env`, session tokens, runtime checkpoints or logs.
