---
name: hs-ship
description: HyperSkill phase 5 - version control hygiene, CI/CD pipelines, test strategy, hosting/environment setup, and the monitoring that goes live with it (structured logs, error tracking, health checks, alerts, runbooks, incident process), so code can be shipped, watched and rolled back safely. Use for GitHub Actions, preview/staging/production deploys, migrations in deploy, writing or auditing tests, hosting choices, env-var validation, production readiness, observability, Sentry-style tracking, alerts/runbooks, or cleaning up error handling.
---

# Phase 5 - Ship (CI/CD, testing, hosting, monitoring)

Goal: any change reaches production only after automated proof, can be rolled back, runs in environments that are properly separated, and tells you it is unhealthy **before** users do. Detail: `references/ship-playbook.md` (shipping) and `references/monitoring-playbook.md` (monitoring).

Monitoring used to be its own phase (operate). It now ships with the deploy, because a production environment nobody watches is not ready: steps 10-15 and the matching checks come from there.


**Slots:** run `hyperskill.py integrations phase ship` and follow `hyperskill/references/integrations.md` for the providers it names.

## Owner decisions

- Branching (default: default branch is always deployable; feature branches + PRs). Environments: local, staging/preview, production. Auto-deploy to production or manual approval.
- What must never break (signup, login, billing, core workflow, data isolation) - these get end-to-end tests.
- Coverage target (70-80% on business logic is sensible; 100% rarely is).
- Hosting platform, region (users and data-residency), monthly budget ceiling. Managed platforms are the right early choice.
- Error-tracking tool (Sentry, Rollbar, Highlight, ...), log destination and retention.
- What counts as "down" vs "degraded" for *this* product (include the core workflow, not just the server).
- Who is alerted, how (email, Slack, SMS, call) and when; the SLO target (e.g. 99.9%).

## Steps

1. **Git hygiene.** `.gitignore` (env files, build output, OS/editor files); pre-commit hook running lint/format on staged files; secret scanner in pre-commit (e.g. gitleaks); Conventional Commits documented in `CLAUDE.md`. Scan the **full git history** for committed secrets and report.
2. **Test strategy** in `docs/testing.md`: unit (services), integration (API + real database), end-to-end (Playwright) for critical flows: `hyperskill.py e2e init` then `e2e run` (skill `hs-e2e`) starts the suite and records the result for the check. State what is mocked (external APIs only) and what never is (own DB, own auth checks). Set up tooling for all three.
3. **Tests for existing code** by module: happy path, invalid input, boundaries, permission denied, cross-tenant. **Do not modify code under test**; if a test reveals a bug, stop and report. Bug fixes are test-first: failing test shown, fix, passing test, full suite green.
4. **CI.** GitHub Actions on PRs and pushes to the default branch: cached install -> lint -> typecheck -> unit -> integration (real Postgres service container) -> build. Fail fast, < 10 minutes, badge in README.
5. **CD.** PR preview deploys; default branch -> staging automatically; production behind manual approval; migrations run in the deploy *before* new code serves traffic and a failed migration fails the deploy; rollback documented in `docs/runbooks/rollback.md` and **practised once**.
6. **Hosting.** `docs/hosting.md`: per component the provider, plan, monthly cost at launch and at 10x, what changes at 10x.
7. **Environment config.** Everything via env vars; `.env.example` complete; startup validation that fails loudly on missing/malformed values; separate values for local/staging/production; no hard-coded URLs, keys or IDs.
8. **Production readiness.** Custom domain + HTTPS, security headers, separate production DB with automated backups, health check wired to the platform, graceful shutdown, `docs/runbooks/deploy.md` for first deploy. Billing alerts on every provider.
9. **Test quality review** via `hs-reviewer`: tests that would still pass if the feature broke, assertions only on mocks, skipped/flaky tests, uncovered critical paths. Deliberately break a line of business logic and confirm a test fails.

### Monitoring (goes live with the deploy)

10. **Structured logging.** Replace `console.log`/`print` with a JSON logger (debug/info/warn/error). Request ID on every line and in a response header; `user_id` and `organization_id` when known; automatic redaction of password/token/secret/authorization and listed personal fields; debug off in production. Show an example log line.
11. **Error tracking** on frontend and backend: attach user/org/request IDs (no emails or personal data unless approved), source maps uploaded but not served publicly, separate staging vs production, and a staging-only route that throws so delivery can be verified.
12. **Error-handling cleanup.** Find empty or over-broad `catch` blocks, ignored promise rejections, errors caught but neither logged nor rethrown. Fix so each is handled meaningfully or reported; users see a friendly message, error tracking gets the detail.
13. **Health checks.** `/api/health` verifies DB, cache and job system with timeouts and returns per-component status; `/api/health/live` is a cheap process-up check for the load balancer. Wire them to the platform (step 8).
14. **Monitoring plan** (`docs/monitoring.md`): uptime checks (homepage, login, health, core workflow endpoint); technical metrics (error rate, p95 latency per endpoint, DB connections, job queue depth and failure rate); business metrics (signups, active orgs, successful and failed payments); alert rules with threshold, duration, severity and recipient. **Only alert on things a human must act on.**
15. **Runbooks and incidents.** In `docs/runbooks/`: per alert - what it means, how to check impact, likely causes, step-by-step fixes, when to escalate; link each alert to its runbook. A simple public status page and `docs/runbooks/incident.md`: how to declare, how to talk to customers, a short post-incident review template.

## Pitfalls

- Tests that test the mocks. The agent "fixing" a failing test instead of the code. Quiet skips and deletions. Only happy paths.
- Huge commits mixing unrelated changes; `.env` committed; no CI so broken code ships; manual, inconsistent migrations.
- Staging and production sharing a database or keys; hard-coded environment differences; kubernetes/terraform for a 3-person team.
- After every agent session, diff for changes to test files you didn't ask for.
- Monitoring left for later because nothing is visible until it breaks; noisy alerts that train everyone to ignore them.
- Watching the server but not whether users can complete the core workflow; logging sensitive data; no way to follow one request through the system.

## Gate

`hyperskill.py gate ship`. Evidence: CI run URL/log for the deliberately failing PR, the rollback transcript, the mutation check output, `grep` for skips; for monitoring, an example log line + request-ID trace, tracker event link/screenshot, `grep -ri password` on logs, the staging-DB-stop drill and the alert timestamp.
