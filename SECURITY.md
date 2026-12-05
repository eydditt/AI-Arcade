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

The repository also contains \`python scripts/account_checks.py\` for isolated account-flow checks. A fresh result from that script against the current source should be retained before claiming a current account-test pass.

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

\`\`\`bash
tcpdump -i any -nn -s 0 -A "tcp dst port 3100"
\`\`\`

An HTTP POST request was sent directly to the Docker frontend at \`/api/auth/login\`. The request headers, email and dummy password were readable in the captured network packets.

![HTTP plaintext login capture](docs/evidence/http-plaintext.jpeg)

### 3.2 HTTPS encrypted traffic

Capture filter:

\`\`\`bash
tcpdump -i any -nn -s 0 -A "tcp port 8443"
\`\`\`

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

The current \`scripts/smoke.py\` checks the public boundary. It is not a comprehensive authenticated response scanner and no longer has an \`--internal\` option.

## 5. Secret management

- \`.env\` and other private environment files are excluded from Git.
- Local virtual environments, caches, databases, logs and runtime files are excluded by \`.gitignore\`.
- Internal service credentials are not exposed to the browser.
- Production logs must not contain passwords, tokens, API keys or hidden game answers.

The latest terminal evidence reviewed for this documentation update did not include a completed Gitleaks run or a completed \`python scripts/scan_secrets.py\` result. Secret scanning must therefore remain unverified until a fresh scan is run against the current source and reachable Git history. Do not publish raw scanner output if it contains sensitive values.

## 6. Dependency security

Audit evidence captured on 5 December 2026:

### Python installed environments

The four installed service environments were audited with pip-audit after upgrading their packaging tools to pip 26.3 and setuptools 84.2.1.

| Environment | Result after upgrade |
|---|---|
| gateway | No known vulnerabilities found |
| mystery | No known vulnerabilities found |
| kitchen | No known vulnerabilities found |
| quiz | No known vulnerabilities found |

These results apply to the installed packages in those local environments at the time of the scan.

### Python requirements files

| Requirements file | Result |
|---|---|
| gateway/requirements.txt | No known vulnerabilities found |
| mystery/requirements.txt | No known vulnerabilities found |
| quiz/requirements.txt | No known vulnerabilities found |
| kitchen/requirements.txt | Audit could not complete: dependency resolution conflict |

The kitchen requirements audit failed because the pinned CrewAI and LiteLLM requirements on lines 3 and 4 could not be resolved together by pip. This is not a clean audit result; resolve the conflict and rerun the requirements-file audit.

### Node dependencies

A captured \`npm audit --omit=dev\` run before the latest committed dependency overrides reported 10 vulnerabilities (9 moderate and 1 high), involving the transitive \`tar\` and \`minimatch\` dependency paths.

The current committed frontend package configuration adds overrides for \`tar@8.1.2\` and \`minimatch@11.0.10\`. A post-override npm audit result has not yet been captured, so the current Node dependency audit is not marked as passed or cleared.

### Required follow-up

- Run \`npm audit\` and \`npm audit --omit=dev\` against the current committed lockfile and retain the results.
- Resolve the kitchen requirements conflict and rerun \`pip-audit -r kitchen/requirements.txt\`.
- Run \`pip-audit\` against the current requirements files after any dependency changes.
- Run \`python scripts/scan_secrets.py\` and review the reachable Git history before submission.
- Rerun isolated account checks and authenticated response checks against the current source.
- Review relevant upstream advisories before release.

Do not use \`npm audit fix --force\` blindly. Record audit findings honestly; an audit that could not resolve dependencies is not a pass.

## 7. Limitations

These results demonstrate selected functional security controls and transport encryption in the tested local development environment. They do not constitute a comprehensive penetration test, complete dependency clearance or production security certification.
