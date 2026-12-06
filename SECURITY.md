# Security

## 1. Authentication and account security

The application implements:

- Argon2id password hashing.
- JWT access tokens with a 15-minute lifetime.
- Refresh-token rotation and replay protection.
- Secure, HttpOnly and SameSite cookies.
- Server-side authorization and player ownership validation.
- Password reset and session revocation.
- Redis-backed rate limiting.
- Internal service authentication.
- Automatic session recovery and expired-session logout.

The latest committed fake-model evaluation is verified by GitHub Actions: 60 of 60 evaluation cases passed across the three games (20 per game). The runner uses three repetitions per case by default. This verifies the tested application logic and security boundaries under the fake provider; it does not establish real-model quality or production security.

The isolated account suite completed in GitHub Actions on 6 December 2026: **33 of 33 checks passed**. Coverage includes anonymous access rejection, email and password validation, common-password rejection, generic login errors for unknown email and wrong password, Argon2id password storage, secure cookies, login throttling, token tampering, refresh rotation/replay, one-use and expired password-reset tokens, case-insensitive email and username uniqueness, username/password changes, logout-everywhere, account deletion and authenticated game/leaderboard proxy responses. The response audit scans every HTTP response exercised by these account-flow tests for sensitive JSON fields, echoed test credentials, stack traces and missing `Cache-Control: no-store`. The tests use an isolated SQLite database and do not alter real accounts. [Security verification #29](https://github.com/eydditt/AI-Arcade/actions/runs/47603857254).

## 2. HTTPS deployment

The local Docker deployment uses Caddy 2.11.9 as its HTTPS reverse proxy, with a locally trusted certificate authority.

| Component | Configuration |
|---|---|
| Reverse proxy | Caddy 2.11.9 |
| HTTPS host port | 8443 |
| HTTP redirect host port | 8180 (mapped to Caddy container port 8080) |
| Developer HTTP port | 3100, loopback only |
| Certificate | Caddy internal CA |
| HSTS | max-age=31536000 |
| Private response caching | no-store |
| Content type protection | nosniff |

Port 8180 replaces host port 8080 because Windows prevented Docker from binding to the original host port. The Caddyfile still listens on container port 8080; Docker maps host port 8180 to it.

### Verified transport results

Testing performed on 4 December 2026:

- HTTP redirection returned 308 Permanent Redirect.
- The HTTPS health endpoint returned 200 OK.
- HSTS and security response headers were present.
- The local CA was installed in the Windows user certificate store.
- HTTPS certificate and hostname validation succeeded using curl's Schannel best-effort revocation option.

The best-effort option was required because Windows could not obtain local certificate revocation information. Full revocation checking was not verified.

Production deployments should use a publicly trusted certificate and HTTPS-only network exposure.

## 3. Network capture evidence

Network traffic was captured using tcpdump 4.99.6 inside the isolated Docker Caddy container. This is a network-level capture rather than browser developer tools inspection.

Both tests used deliberately invalid, disposable login credentials.

### 3.1 HTTP plaintext

Capture filter:

```bash
tcpdump -i any -nn -s 0 -A "tcp dst port 3100"
```

An HTTP POST request was sent directly to the Docker frontend at `/api/auth/login`. The request headers, email and dummy password were readable in the captured network packets.

![HTTP plaintext login capture](docs/evidence/http-plaintext.jpeg)

### 3.2 HTTPS encrypted traffic

Capture filter:

```bash
tcpdump -i any -nn -s 0 -A "tcp port 8443"
```

An equivalent login request was sent through the HTTPS reverse proxy. The captured packets contained encrypted data rather than a readable password or JSON request body.

Capture statistics:

- Packets captured: 32
- Packets received by filter: 32
- Packets dropped by kernel: 0

![HTTPS encrypted login capture](docs/evidence/https-encrypted.jpeg)

### 3.3 Conclusion

| Property | HTTP | HTTPS |
|---|---|---|
| Login request readable | Yes | No |
| Dummy password readable | Yes | No |
| Transport encryption | No | TLS |
| Suitable for network deployment | No | Yes, with appropriate certificate trust |

The captures demonstrate why sensitive authentication traffic must use HTTPS. The HTTP request intentionally bypassed the redirect for controlled testing. Both captures represent login attempts, not successful authentication sessions. No real account passwords or API keys were used.

## 4. Docker security verification

The isolated Docker deployment successfully started PostgreSQL, Redis, the backend, Nuxt frontend, Mailpit and Caddy.

The public-boundary smoke test passed all eight checks:

- Public health endpoint.
- Unauthorized account access.
- Unauthorized access to each of the three games.
- Unauthorized access to each of the three leaderboards.
- Cache-Control: no-store on tested responses.

Registration and normal gameplay for all three games were also tested using the fake model inside Docker.

The public `scripts/smoke.py` checks the unauthenticated boundary and no longer has an `--internal` option. The account suite in `scripts/account_checks.py` now audits each HTTP response produced by its authenticated account-flow tests: it rejects sensitive response fields (passwords, hashes, tokens, email, internal/model secrets), echoed test credentials, stack traces and missing `Cache-Control: no-store`. The game evaluation worker separately checks game-state payloads for hidden fields. This is focused layered coverage, not an exhaustive scan of every authenticated gateway/game endpoint or every possible exception path. The response-audit assertion passed in [Security verification #18](https://github.com/eydditt/AI-Arcade/actions/runs/47601594969) on [draft PR #5](https://github.com/eydditt/AI-Arcade/pull/5).

## 5. Secret management

- `.env` and other private environment files are excluded from Git.
- Local virtual environments, caches, databases, logs and runtime files are excluded by `.gitignore`.
- Internal service credentials are not exposed to the browser.
- Production logs must not contain passwords, tokens, API keys or hidden game answers.

The repository's targeted `python scripts/scan_secrets.py` completed successfully in GitHub Actions on 5 December 2026. It reported: `PASS: no matching local secrets/runtime files found` after checking tracked files and reachable Git history. The scanner checks configured local secret values when a local `.env` is present, common `sk-`-style API-key patterns, and tracked runtime database files. This is a targeted project scanner, not a substitute for a full entropy-based Gitleaks review. Do not publish raw scanner output if it contains sensitive values. [Security verification run](https://github.com/eydditt/AI-Arcade/actions/runs/47552133949).

## 6. Dependency security

Fresh CI audit evidence captured on 5 December 2026 using the committed frontend lockfile and current Python service requirements.

### Node dependencies

Both audits completed successfully with **zero known vulnerabilities**:

| Audit | Info | Low | Moderate | High | Critical | Total |
|---|---:|---:|---:|---:|---:|---:|
| Full frontend dependency tree | 0 | 0 | 0 | 0 | 0 | **0** |
| Production-only frontend dependencies | 0 | 0 | 0 | 0 | 0 | **0** |

The current frontend manifest pins overrides for `tar@8.1.2` and `minimatch@11.0.10`. The full and production npm audits were run after `npm ci` against the committed `frontend/package-lock.json`. This clean result supersedes the earlier pre-override audit finding of 10 vulnerabilities (9 moderate, 1 high).

### Python requirements files

All four service requirements audits completed successfully under Python 3.11. Across the resolved dependency sets, 352 package entries were checked and no known vulnerabilities were reported.

| Requirements file | Resolved package entries | Known vulnerabilities |
|---|---:|---:|
| `gateway/requirements.txt` | 33 | **0** |
| `mystery/requirements.txt` | 100 | **0** |
| `kitchen/requirements.txt` | 132 | **0** |
| `quiz/requirements.txt` | 87 | **0** |
| **Total** | **352** | **0** |

The earlier Kitchen resolver conflict did not reproduce in this clean CI environment: the current `crewai==1.15.49` and `litellm==1.112.1` requirements resolved successfully for this audit.

### Reproducible CI checks

The repository now includes the `Security verification` GitHub Actions workflow. It runs on pull requests targeting `main` and pushes to `main`, installs the locked frontend dependencies, audits full and production Node dependency trees, audits all four Python requirements files, runs isolated account checks and scans tracked files plus reachable Git history. Audit reports and the account-test JSON are uploaded as a 14-day workflow artifact.

Latest successful main-branch run: [Security verification #13 — 5 December 2026](https://github.com/eydditt/AI-Arcade/actions/runs/47552133949). The routed assessment branch also passed [Security verification #18 — 6 December 2026](https://github.com/eydditt/AI-Arcade/actions/runs/47601594969).

These are point-in-time results from the package versions resolved by the audit. They do not guarantee that future releases or undisclosed vulnerabilities are absent. Rerun the workflow after dependency changes and before release.

## 7. Limitations

These results demonstrate selected functional security controls and transport encryption in the tested local development environment. They do not constitute a comprehensive penetration test, complete dependency clearance or production security certification.
