# Security

## Existing observed checks (development)

Original terminal evidence: registration returned a public username/Game ID; PostgreSQL hash prefix was `$argon2id`; login returned Secure, HttpOnly, SameSite=strict cookies; `/api/me` without a session and the Nuxt-proxied new-game endpoint returned 401. A partial independent review observed direct game services reject missing internal credentials. The committed `.env` and runtime WAL/SHM files were excluded from the amended HEAD. These are limited checks, not a full penetration test.

## HTTPS demo

The optional Compose TLS profile uses Caddy 2.11.9 (the minimum specified by the assessment brief) with `tls internal`, `reverse_proxy`, HSTS and an HTTP redirect. Verify current Caddy advisories and confirm image availability before using it. Use a trusted local CA, not a permanent bypass of certificate validation. Run `docker compose --profile tls up -d`; check `curl -I http://localhost:8080` (308) and `curl -I https://localhost:8443` (HSTS after trust). The HTTP developer port 3100 remains loopback only and must not be exposed on a network. Avoid entering real credentials over HTTP. The TLS profile and certificate trust have not been tested yet.

## Network capture evidence (required, not yet captured)

Use Wireshark with Npcap loopback on Windows. Create a disposable test account with a throwaway password, capture one HTTP login on port 3100, then capture an HTTPS login on port 8443. Use filters `tcp.port == 3100` and `tcp.port == 8443`. HTTP Follow TCP Stream shows the test password; HTTPS should show TLS ciphertext rather than the password. Use only disposable credentials, redact passwords/tokens from any published screenshot, and never upload raw captures. Add actual screenshots here after testing. Do not claim this requirement passed without evidence.

## Response scan and audits

`python scripts/smoke.py --internal` checks public authentication boundaries and scans responses for sensitive field names; `python evals/run.py --model fake` includes ownership, private-state and forged-score checks. Comprehensive authenticated response scanning, refresh replay, reset flow, CSRF, proxy trust and throttling load tests still need evidence. Earlier `npm install` reported 9 moderate and 1 high advisory; exact advisories and fixes were not inspected. Run `npm audit --json` in `frontend` and `pip-audit` in each venv after installing the audit tool; review results and relevant advisories for Caddy, Nuxt, FastAPI and model frameworks, then retest. Never run `npm audit fix --force` blindly. Do not publish raw logs or any real API key. Review the entire reachable Git history and use secret scanning; revoke leaked credentials immediately.

## Isolated gateway review

The 22 account checks in `docs/review-account-tests.json` were executed successfully in the reviewer environment on the updated source, using isolated SQLite and memory limits. This evidence does not prove the live Windows/PostgreSQL/Redis deployment or TLS network capture. Repeat the checks locally.
