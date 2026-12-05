# Submission status

This checklist distinguishes completed evidence from work that remains unverified. It is not an official grading result or a claim of production readiness.

## Verified evidence

- The three game services, gateway and model configuration are present in the repository.
- GitHub Actions fake-model evaluation passed all 60 cases on commit \`3b3c968f918722fe48ef78fdd93ba5b6c44539b3\`: 20 cases each for Midnight Mansion, Fridge Wars and Quiz Showdown. The runner uses three repetitions per case by default. This is regression evidence for fake mode, not real-model quality evidence. [Workflow run](https://github.com/eydditt/AI-Arcade/actions/runs/47522861700).
- The Docker public-boundary smoke test passed all eight checks, including health, anonymous account/game/leaderboard boundaries and no-store response headers.
- Docker registration and normal gameplay for all three games were exercised using the fake model.
- Local TLS testing on 4 December 2026 recorded HTTP redirect, HTTPS health/header and network-capture evidence. The local CA certificate validation used a best-effort revocation option; full revocation checking was not verified. See SECURITY.md.

## Dependency audit evidence (5 December 2026)

- Installed Python environments for gateway, mystery, kitchen and quiz reported no known vulnerabilities after pip and setuptools were upgraded in those environments.
- Requirements-file audits for gateway, mystery and quiz reported no known vulnerabilities.
- The kitchen requirements-file audit did not complete because pip could not resolve the pinned CrewAI and LiteLLM dependency constraints. This is unresolved, not a pass.
- A captured pre-override \`npm audit --omit=dev\` reported 10 vulnerabilities (9 moderate, 1 high). The current frontend manifest includes overrides for \`tar@8.1.2\` and \`minimatch@11.0.10\`, but a post-override audit result has not been captured. Current Node dependency clearance is unverified.

## Remaining work / limitations

- Run \`npm audit\` and \`npm audit --omit=dev\` against the current committed lockfile and record the results.
- Resolve the kitchen requirements conflict and rerun the requirements-file audit.
- Run a fresh secret scan (\`python scripts/scan_secrets.py\` and/or Gitleaks) against current source and reachable Git history; retain evidence without publishing secret values.
- Rerun isolated account checks and any required authenticated response scanning against the current source. The smoke test is a public-boundary check, not a comprehensive authenticated response scan.
- Real-model benchmark: provider-call instrumentation exists, but a warm-up plus 20 measured real games per game, optimization comparison and generated benchmark reports remain outstanding. Confirm provider pricing, available quota and an approved budget before any paid run.
- Actual provider switching and cross-provider validation remain to be demonstrated.
- Genuine Mystery response streaming is not implemented.
- Kitchen and Quiz in-memory game/job state is not durable across service restarts.
- Full production trace/cost-budget enforcement and cross-provider runtime verification remain incomplete.
- Windows and Debian/Ubuntu installer workflow exists, but builds, clean-machine installation, data preservation and release verification remain outstanding.
- A clean-clone end-to-end run has not been recorded as completed.

Do not publish generated results unless produced by actual tests. Never upload real \`.env\`, runtime data, session tokens, private traces or raw secret-scanner output. No official readiness percentage is claimed.
