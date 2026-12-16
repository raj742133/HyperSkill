# Changelog

## Unreleased

**Design system**

- New `hs-design-system` in the design pack: HyperSkill's own design system. Role-based colour tokens for light and dark (with a light island), a 1.25 type scale, 4px spacing, radius, shadows, durations and three springs (sampled into CSS `linear()`), all in `tokens/tokens.json` and generated into one `tokens.css` and a `DESIGN.md` (the format Google published with Stitch).
- Specs for 24 components with their states, motion and accessibility, a gallery page of them in every state, light and dark, built only from the tokens, a polish pass, and credit for the 29 saved design posts the rules came from.
- `ds.py`: `build`/`--check`, `contrast` (every role pair, 0 failures in both themes), `palette --brand HEX` (golden-ratio rule, then each role pushed until it passes), `find` and `ref` over the Sitepeel DESIGN.md library (index bundled under CC BY 4.0, credited; single files downloaded on request with the credit on top), `init` and `--project` for a project's own copy.
- The design phase writes each project's `DESIGN.md` and `design/tokens.css` from it (new `design-system` slot in design and product); the front-end phase builds only from those.

**Fewer phases**

- The run is now `research, plan, design, foundation, product, ship, harden, launch`, with `scale` optional.
- Operate is merged into ship: its eight checks (structured logs, redaction, error tracker, no silent catch, real health checks, an alert that fires, a runbook per alert, an incident process) and its slots (`canary`, `performance-audit`) are part of the ship gate, and `hs-ship` carries its steps and `references/monitoring-playbook.md`. `hs-operate` is gone; `gate operate` says where its checks went.
- Scale is optional: `advance` passes over it and the pipeline completes after launch. `hyperskill.py optin scale --reason ...` adds it (before or after completion); `skip scale` drops it again. `status` and the dashboard show it as optional.
- Existing projects keep every record. The first time the tracker reads an older state it moves operate's results, picked checks, helper tasks and skill decisions into ship; an operate phase that was skipped has its moved checks waived with the same reason; a project that was in operate is put back in ship to finish them. A scale phase not reached yet becomes optional.
- Phase numbers in the skills follow the new order (design 2, foundation 3, product 4, ship 5, harden 6).

**Research phase**

- The research gate reads `docs/research.md`: each check looks at its own section (problem in your own words, at least 3 alternatives with links, demand evidence with a link or an interview note, at least 3 risks with a cheapest test, a critique and a go / pivot / stop verdict). An empty file or the bare template passes nothing, by `--pass` or `--run`, and `advance` checks again that what passed still holds.
- A critique step: the read-only `hs-reviewer` argues the case against, and the answers go in the new section 7 of the template before the recommendation.
- `go-no-go` also needs the call recorded with `decide` in the research phase.
- `user-evidence` no longer needs a person: web threads count when linked. Marking a person unavailable no longer lets Claude waive a check that is the user's own call; the person can still waive it from the dashboard.
- A phase no longer ends while a core skill is undecided (it was only a note), and the hint now names a command that works (`skills --phase P`).
- `hs-researcher` agents run one at a time unless the user says parallel is fine.

**Evidence and secrets (all phases)**

- A command written in `--evidence` no longer counts: nothing ran it. Use `--run`. Backticked file paths are checked like plain ones, and an empty file is not evidence.
- `.hyperskill/.gitignore` now ignores the signing key, the dashboard key, the signature, backups, locks and temp files, and an older ignore file gets the missing lines.

## 0.2.0 (2026-11-16)

**New**

- **Adopt mode** for existing repositories: `hyperskill.py init --adopt` / `adopt` reads the project, writes `docs/adopt/inventory.md`, `inventory.json` and a restructure plan, lists the risks it finds (never printing a secret), and adds four adopt-only checks (inventory read, behaviour pinned by tests, a plan of small undoable steps, a passing run per step).
- **Code view** in the dashboard: a read-only file tree, what changed against git, what Claude touched lately, file text and diff; confined to the project, secrets hidden.
- **Playwright end-to-end tests** (`hs-e2e`): `hyperskill.py e2e init|run|status`, a starter suite for the five critical flows, verdicts green / incomplete / failing, a dashboard button, and evidence for the ship phase's `e2e-critical` check. Installs nothing; uses only the project's own Playwright.
- Skills written for this project: `hs-watch`, `hs-convert`, `hs-logo`, `hs-a11y-review`, `hs-responsive`, `hs-design-review`, `hs-brand-board`, `hs-e2e`; new slots `file-convert`, `logo-design`, `responsive-check`, `brand-board`.
- **Ten visual styles** with a recipe each, a recorded example, and a live demo in the dashboard and on the public site.
- Bundled Hallmark, Humanizer and Diagram Design; last30days, Scrapling and REA registered as opt-in; self-hosted building blocks (GlitchTip, Gotify, Windmill, Vikunja, celld, RAG-Anything) with licence caveats.
- **Helper agents by difficulty**, with a model and effort you can change per tier; a locked, signed dashboard and state (tamper-evident, with `repair`), person-only checks behind a Confirm button, `scripts/check.sh` and a pattern scan of the bundled packs (`docs/pack-audit.md`).

**Changed**

- The public site is restyled in neo-brutalism, with a plainer headline; the Tide and Chaser example pages and folders are removed.
- Hyperfigure is about 20 MB smaller (generated PDFs and light builds removed; rebuilt on demand).
- Chrome-based tools (logo kit, contrast and responsive checks) work on Chrome builds where `--screenshot` and `--dump-dom` hang, and no longer leave helper processes behind.

**Known limits**

- Windows and macOS have never been run on a real machine; the repository's hosted CI has never started.
- The pandoc route of `hs-convert` is untested.
- Third-party skill text is scanned for risky patterns, not audited line by line.

## 0.1.0

First public version: nine gated phases, the tracker, the registry of providers and the live view.
