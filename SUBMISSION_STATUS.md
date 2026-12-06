# Assessment 6 — Submission status

Project: **AI Arcade**  
Assessment: **Introduction to Application Design & System Architecture**  
Latest verified application commit: `96be105` on `main`  
Repository: https://github.com/eydditt/AI-Arcade

This document records implementation and verification evidence. It is not an official grading result, a comprehensive security certification or a claim of production readiness. Final marks and acceptance remain the lecturer's decision.

## Completed verification evidence

### 1. Model-agnostic application configuration

- The launcher allows configuration of the model provider, model ID and API key.
- Shared backend configuration uses `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` and optional `LLM_BASE_URL`.
- Automated regression evaluation uses the fake provider, avoiding paid model calls.
- The project owner reports a local configuration using the OpenAI provider and model ID `gpt-6-luna`.
- The design separates provider/model configuration from game logic. Cross-provider live validation with multiple providers has not been claimed.

### 2. Automated GitHub Actions evidence

The Security verification and Fake model evaluation workflows completed successfully for commit `96be105`. The Player installer workflow #8 completed successfully from the `v1.0.0` tag (commit `924a672`):

- **Build player installers #8 — SUCCESS.** Windows x64 EXE and Debian/Ubuntu AMD64 DEB builds completed from the `v1.0.0` tag (commit `924a672`). [Workflow run](https://github.com/eydditt/AI-Arcade/actions/runs/47555057191).
- **Security verification #13 — SUCCESS.** Dependency audits, isolated account-security checks and targeted secret scanning completed successfully. [Workflow run](https://github.com/eydditt/AI-Arcade/actions/runs/47552133949).
- **Fake model evaluation #17 — SUCCESS.** Midnight Mansion 20/20, Fridge Wars 20/20 and Quiz Showdown 20/20; total **60/60 cases passed**. [Workflow run](https://github.com/eydditt/AI-Arcade/actions/runs/47552133904).

The fake evaluation uses three repetitions per case by default. This is regression evidence for fake mode, not proof of real-model quality.

The routed frontend and response-audit changes are under draft [PR #5](https://github.com/eydditt/AI-Arcade/pull/5). Security verification #25 passed on branch commit `8710bef`, including the Nuxt production build, dependency audits, 28 account checks (including authenticated game-proxy, leaderboard, password-change and logout-everywhere response checks) and secret scan. The fake evaluation workflow was intentionally skipped because no game logic, evaluation runner or case files changed. [Security verification #25](https://github.com/eydditt/AI-Arcade/actions/runs/47602562513).

### 3. Security and dependency evidence

The successful Security verification workflow reported:

- Full frontend npm audit: **0 vulnerabilities**.
- Production-only frontend npm audit: **0 vulnerabilities**.
- Python requirements audits: **0 known vulnerabilities** across 352 resolved dependency entries (gateway 33, mystery 100, kitchen 132, quiz 87).
- Isolated account-security checks: **28/28 passed** on draft PR #5, including password hashing, login throttling, secure cookies, token tampering, refresh rotation/replay, password reset, password changes, account deletion, logout-everywhere, and authenticated game-proxy/leaderboard response auditing with downstream services stubbed.
- Targeted secret scan: passed against tracked files and reachable Git history.

These are point-in-time automated checks. The targeted scanner is not a substitute for a comprehensive independent penetration test.

### 4. Application and network evidence

- Docker public-boundary smoke test passed all eight checks, covering health, anonymous account/game/leaderboard boundaries and no-store headers.
- Registration and normal gameplay for all three games were exercised in the Docker fake-model deployment.
- Local TLS testing recorded HTTP redirect, HTTPS health/header and network-capture evidence on 4 December 2026.
- HTTP plaintext and HTTPS encrypted traffic captures are stored in `docs/evidence/`.
- The local certificate validation used a best-effort revocation option; full revocation checking was not verified.

### 5. Standalone installer test

- Both Windows x64 and Linux AMD64 installer builds passed in GitHub Actions.
- The project owner reports that the downloaded Windows installer launched, registration and login worked, and all three games were tested successfully.
- A separate manual Linux installation is not claimed.
- The Windows test was performed on the project owner's machine. Separate clean-machine verification remains a consideration before a public production release.

## Known limitations

- Draft [PR #5](https://github.com/eydditt/AI-Arcade/pull/5) adds browser routes for the picker, three game screens and three standalone leaderboards, a canonical date-named copy of the existing fake evaluation result, report instructions and a focused authenticated-response audit. Its Nuxt production build and Security verification #18 passed; the branch is not yet merged. The fake evaluation has not been rerun.
- The authenticated-response audit covers the account-flow responses exercised by its isolated test suite, while game-state payloads are checked by the evaluation worker. An exhaustive scan across every authenticated gateway/game endpoint and exception path has not been performed.
- No comprehensive independent penetration test has been performed.
- No warm-up plus 20 measured real games per game, optimization comparison or real-model benchmark report has been completed.
- Cross-provider live switching and validation remain outstanding.
- Genuine Mystery model-response streaming is not implemented.
- Kitchen and Quiz in-memory game/job state is not durable across service restarts.
- Full production trace collection and enforced token/cost budgets remain incomplete.
- The local launcher stores model credentials in a local settings file; they are not encrypted at rest.

These limitations should be disclosed. They do not negate the specific successful assessment checks above, but the project should not be described as production-certified.

## Final assessment status

**Core implementation and the specific verification checks listed above are complete; the known limitations below remain outstanding.** The successful fake-model run #17 is preserved as the final recorded 60-case result. Do not rerun it merely to refresh timestamps or filenames.

The optional `v1.0.0` tag invokes the installer packaging workflow and creates a draft release after both installer builds pass. The fake-model evaluation workflow runs on pushes to `main` and pull requests only when game logic or evaluation cases change; frontend/docs/results-only changes do not rerun it. It does not run on version-tag pushes.

This status is technical evidence only; the lecturer determines the final assessment grade.

## Latest Assessment 6 audit — 6 December 2026

The following results were verified after the earlier status entries above. These are branch/working-copy results, not an official grade.

### Latest pull-request CI

Draft [PR #5](https://github.com/eydditt/AI-Arcade/pull/5), branch `fix/assessment-6-routes-and-preflight`, latest audited commit `b9c840b3712676b382cd49f92fb6fedf1521027c`:

- **Security verification — SUCCESS**, workflow run [47617288231](https://github.com/eydditt/AI-Arcade/actions/runs/47617288231). This includes the Nuxt build, dependency audits, isolated account checks, budget checks, Python compilation, provider usage normalization and secret scan.
- **Player installer workflow — SUCCESS**, workflow run [47617288241](https://github.com/eydditt/AI-Arcade/actions/runs/47617288241). Windows x64 and Linux AMD64 build jobs both passed.
- **Fake model evaluation — SUCCESS**, workflow run [47617288234](https://github.com/eydditt/AI-Arcade/actions/runs/47617288234). This was an automatic workflow run; it is not a new manual evaluation request. Preserve the existing 60/60 result and do not rerun merely to refresh evidence.

### Additional local offline checks

The project owner ran the following on the Windows working copy after pulling commit `b9c840b`:

- `scripts/budget_checks.py`: all seven printed budget/isolation checks passed.
- `scripts/check_meter_usage.py`: seven provider-usage normalization cases passed.
- Sanitized provider diagnostics test passed; exception text was not included in persisted metadata.
- These checks do not make OpenAI API calls.

### Real-model benchmark status

The real OpenAI benchmark is **not complete**. The 6 December attempt stopped on its first Mystery warm-up because provider token/price usage could not be verified. The partial record showed one failed attempt, unknown token counts and unknown cost; it must not be described as zero spend or a successful benchmark. No baseline-versus-optimized comparison or official real-model cost/latency report exists yet.

Do not make another paid provider call until the usage-accounting issue is fixed and the exact call count, output-token caps, exchange-rate conversion and provider-side quota are reviewed against the approved RM5 ceiling. The application-side USD cap is not a provider-enforced spending limit.

### Remaining submission gates

1. Resolve and verify provider usage/cost accounting, then complete the required real-model baseline and optimized comparison within the approved spend ceiling.
2. Finish the authenticated endpoint and exception-response audit beyond the currently covered isolated account-flow and game-state checks.
3. Consolidate AI safety evidence and map it explicitly to the assessment rubric.
4. Recheck the complete assessment brief/rubric and produce the final evidence package.
5. PR #5 was subsequently reviewed, marked ready and squash-merged into `main` on 6 December 2026 as `19a8e65`.

The existing successful fake-model result, installer artifacts and security evidence should be retained. Do not claim the outstanding items are complete, and do not treat this technical status document as an official mark.

## Follow-up verification — 6 December 2026, 14:40 MYT

Latest audited PR head: `81fe7b06ad22ed2683c56c9a57feb82bb5ce78d6`.

- **Security verification #91 — SUCCESS** ([run 47618837595](https://github.com/eydditt/AI-Arcade/actions/runs/47618837595)). The run completed the Nuxt production build, full and production npm audits, all Python dependency audits, isolated account checks, isolated token-budget checks, report/benchmark compilation, provider usage normalization, the new provider-boundary token-settlement regression script, secret scanning and evidence upload.
- The new `scripts/check_budget_settlement.py` covers synchronous and asynchronous settlement, retention of reservations when provider usage is unknown, and release when a budget check rejects before the provider call. These checks use local stubs and do not call OpenAI.
- **Installer workflow #36** ([run 47618837593](https://github.com/eydditt/AI-Arcade/actions/runs/47618837593)) and **Fake model evaluation #76** ([run 47618837568](https://github.com/eydditt/AI-Arcade/actions/runs/47618837568)) were still running at the time of this update. The evaluation was automatically triggered by the PR workflow; no manual rerun was initiated.
- PR #5 remains draft and unmerged. No real-model benchmark was initiated in this follow-up.

## Benchmark diagnostics follow-up — 6 December 2026

Latest benchmark diagnostics change: `54a7577b47847df0f71994726b1b070ccfe7fa6d`.

- `scripts/report_worker.py` now preserves a safe `usage_diagnostics` list in partial benchmark JSON when token/cost fields are unavailable. Each entry contains only the step, outcome, missing field names, allow-listed provider error type/status/code/request ID. It does not store prompts, credentials or raw exception text.
- This improves diagnosis of the earlier failed Mystery warm-up; it does **not** establish that provider usage is now available, and it does not convert the earlier attempt into a successful or zero-cost result.
- **Security verification #95 — SUCCESS** ([run 47621102344](https://github.com/eydditt/AI-Arcade/actions/runs/47621102344)). The updated worker and benchmark code passed the security workflow, including Python compilation, budget/usage regression checks, account checks, dependency audits and secret scanning.
- **Player installer workflow #40** ([run 47621102277](https://github.com/eydditt/AI-Arcade/actions/runs/47621102277)) was still running when this entry was written.
- No new OpenAI benchmark call was made. The real-model benchmark and baseline/optimized comparison remain outstanding. PR #5 remains draft and unmerged.

## Final audit handoff — 6 December 2026

This is the final scope for the current assessment submission; do not add optional features or rerun successful fake evaluation solely to refresh evidence.

### Confirmed branch evidence

- Existing fake-model regression result: 60/60, preserved; no rerun requested.
- PR #5 branch includes routed Nuxt pages/leaderboards, benchmark/report tooling, account/security checks, budget controls, usage normalization and diagnostic sanitization.
- The owner locally verified seven usage-normalization cases, sanitized diagnostics, and seven budget/isolation checks without model calls.
- The branch's CI evidence should be taken from the latest GitHub Actions runs attached to the current PR head, not copied from older run numbers in this document.

### Real benchmark attempt and limitation

- A real OpenAI benchmark was attempted once on the owner's Windows machine on 6 December 2026. It stopped during the first Mystery warm-up because the provider attempt returned no verifiable token usage/cost. The partial record had one failed attempt with unknown token counts and unknown cost. This must not be reported as zero spend, a successful warm-up, or a completed benchmark.
- Do not repeat that paid attempt merely to refresh the report. The earlier explicit approval was bounded by the RM5 maximum and did not authorize exceeding it.
- No official baseline report, optimized report, or measured comparison exists. Those rubric items remain incomplete until a provider response can be accounted for and the full run completes within the cap.
- The benchmark uses the user's local .env, which is not in GitHub and must never be committed. A remote repository integration cannot execute on the user's Windows machine or read that local file.

### Submission disposition

The application and no-cost verification work are substantially complete, but the assessment is not fully evidenced or ready to be represented as complete while the real-model benchmark and optimization comparison are outstanding. Preserve the current branch and successful 60/60 result. Submit the documented implementation evidence and disclose the real-benchmark limitation if the deadline does not permit a safe, measurable run.


## Repository verification and submission handoff — 6 December 2026

This section supersedes earlier statements in the dated history above about PR #5 still being a draft/unmerged. Those statements accurately described the repository at the time they were written, but are no longer current.

### Repository state

- PR #5, **Add routed game and leaderboard pages; improve assessment preflight**, was marked ready and squash-merged into `main`.
- Merge commit: `19a8e65c1144d1cae89328a755514d66c0b88789`.
- The merged implementation includes the Nuxt browser routes and separate leaderboards, benchmark/report tooling, authenticated-response checks, token budgets, provider-usage normalization, budget-settlement regression tests and diagnostic sanitization.
- The repository's default branch now contains the PR #5 implementation. See [merged PR #5](https://github.com/eydditt/AI-Arcade/pull/5).

### Verification on the merged PR head

The following GitHub Actions runs completed successfully on PR head `fba38f0589746e176a5135f1dd733be36324034f`, which was then merged without changing that tested head:

- **Security verification #98 — SUCCESS** ([run 47622810213](https://github.com/eydditt/AI-Arcade/actions/runs/47622810213)). Successful steps included Nuxt production build, full and production npm audits, all Python dependency audits, isolated account security checks, token-budget checks, report/benchmark compilation, provider usage normalization, token-budget settlement regression checks and tracked-file/reachable-history secret scanning.
- **Player installer build #43 — SUCCESS** ([run 47622810248](https://github.com/eydditt/AI-Arcade/actions/runs/47622810248)). Windows x64 and Linux AMD64 installer build jobs passed. The release job was skipped because this was a pull-request build, not a version-tag release.
- The existing **Fake model evaluation #17 — 60/60 passed** ([run 47552133904](https://github.com/eydditt/AI-Arcade/actions/runs/47552133904)) remains the preserved evaluation evidence. It is not a real-model quality benchmark and was not rerun as part of this merge.
- The owner also ran local offline checks for provider usage normalization, sanitized diagnostics and token budget/isolation boundaries. These checks do not make OpenAI API calls.

### Real-model benchmark — NOT COMPLETE

- The attempted OpenAI benchmark stopped during the first Mystery warm-up. The provider returned HTTP 429 (rate limit); the attempt did not return verifiable input/output token usage or cost.
- The partial record has unknown usage and unknown cost. It must not be reported as zero spend, a successful warm-up, or a completed benchmark.
- No baseline real-model report, optimized real-model report, or measured optimization comparison exists. The required CSV, Markdown and `reports/summary.json` were therefore not generated.
- Do not invent or manually populate those measurements. Complete this requirement only after provider quota/rate-limit access is available and usage/cost accounting is verified, within the approved spending ceiling and a provider-side limit.

### Remaining limitations to disclose

- Cross-provider live switching has not been validated.
- Genuine token-level Mystery response streaming is not implemented; the UI uses a word-by-word reveal after the buffered response.
- Kitchen and Quiz in-memory game/job state is not durable across service restarts.
- The authenticated response audit is focused on tested account-flow responses; it is not an exhaustive scan of every authenticated route and exception path.
- Live Langfuse deployment, access controls and retention policy have not been verified.
- A comprehensive independent penetration test and production certification have not been performed.
- The Windows installer was manually tested by the owner on their machine; a clean-machine install test and separate manual Linux install are not claimed.
- The `v1.0.0` GitHub Release is a draft, not a published release.

### Submission statement

The latest implementation is merged into `main` and the listed automated security and installer CI checks passed. The recorded fake-model regression evaluation passed 60/60 cases. However, the real-model cost/latency benchmark and measured optimization comparison remain incomplete. This repository is **not a fully complete submission against every stated requirement**, and no official mark or pass grade is claimed. The remaining limitations above should be disclosed to the lecturer.
