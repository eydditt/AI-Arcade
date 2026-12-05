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

Development account tests and fake-model regression evaluations have been executed successfully.

## 2. HTTPS deployment

The application uses Caddy 2.11.9 as its HTTPS reverse proxy, with a locally trusted certificate authority.

| Component | Configuration |
|---|---|
| Reverse proxy | Caddy 2.11.9 |
| HTTPS port | 8443 |
| HTTP redirect port | 8180 |
| Developer HTTP port | 3100 |
| Certificate | Caddy internal CA |
| HSTS | max-age=31536000 |
| Private response caching | no-store |
| Content type protection | nosniff |

Port 8180 replaces host port 8080 because Windows prevented Docker from binding to the original port.

### Verified transport results

Testing performed on 4 December 2026:

- HTTP redirection returned 308 Permanent Redirect.
- HTTPS health endpoint returned 200 OK.
- HSTS and security response headers were present.
- The local CA was installed in the Windows user certificate store.
- HTTPS certificate and hostname validation succeeded using curl's Schannel best-effort revocation option.

The best-effort option was required because Windows could not obtain local certificate revocation information. Full revocation checking was not verified.

Production deployments should use a publicly trusted certificate and HTTPS-only network exposure.

## 3. Network capture evidence

Network traffic was captured using tcpdump 4.99.6 inside the isolated Docker Caddy container.

This is a network-level capture rather than browser developer tools inspection.

Both tests used deliberately invalid, disposable login credentials.

### 3.1 HTTP plaintext

Capture filter:

```bash
tcpdump -i any -nn -s 0 -A "tcp dst port 3100"
```

An HTTP POST request was sent directly to the Docker frontend at `/api/auth/login`.

The request headers, email and dummy password were readable in the captured network packets.

![HTTP plaintext login capture](docs/evidence/http-plaintext.jpeg)

### 3.2 HTTPS encrypted traffic

Capture filter:

```bash
tcpdump -i any -nn -s 0 -A "tcp port 8443"
```

An equivalent login request was sent through the HTTPS reverse proxy.

The captured packets contained encrypted data rather than a readable password or JSON request body.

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

The captures demonstrate why sensitive authentication traffic must use HTTPS. The HTTP request intentionally bypassed the redirect for controlled testing. Both captures represent login attempts, not successful authentication sessions.

No real account passwords or API keys were used for these captures.

## 4. Docker security verification

The isolated Docker deployment successfully started PostgreSQL, Redis, the backend, Nuxt frontend, Mailpit and Caddy.

The application smoke test passed all eight checks:

- Public health endpoint.
- Unauthorized account access.
- Unauthorized access to each of the three games.
- Unauthorized access to each of the three leaderboards.
- Cache-Control: no-store on tested responses.

Registration and normal gameplay for all three games were also successfully tested using the fake model inside Docker.

## 5. Secret management

- Real model credentials are stored outside version control.
- Internal service credentials are not exposed to the browser.
- Database runtime files and private environment files are excluded from Git.
- Secret scanning has passed in previous development checks.
- Production logs must not contain passwords, tokens, API keys or hidden game answers.

The secret scanner should be rerun before the final submission.

## 6. Dependency security and outstanding checks

Caddy 2.11.9 is pinned to meet the minimum version specified by the assessment brief.

Earlier npm installation reported nine moderate and one high-severity advisory. Their exact impact and remediation remain subject to review.

Outstanding verification:

- npm dependency audit.
- Python dependency audits using pip-audit.
- Review of relevant upstream security advisories.
- Comprehensive authenticated response scanning.
- Final live session-refresh and throttling verification.

Audit findings must be documented honestly. Unverified security checks must not be represented as passed.

## 7. Limitations

These results demonstrate functional security controls and transport encryption in the tested local development environment. They do not constitute a comprehensive penetration test or production security certification.