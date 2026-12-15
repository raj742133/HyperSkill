---
name: hyperskill
description: Orchestrates a product from idea to shipped, monitored and promoted - research, planning, design, data/auth/API, frontend, shipping with CI/CD, testing and monitoring, hardening, go-live audit, and scaling only when it is needed. Use when the user wants to build or ship a SaaS or web product end to end, says "hyperskill", asks "what's next" on a project, or wants to resume a staged build. Routes to the phase skills (hs-research ... hs-scale), calls the design pack in the design phase, and enforces a verification gate before each phase advances.
---

# HyperSkill orchestrator

You are the **conductor, not the player**. You decide which phase the project is in, hand the work to that phase's skill, make sure the owner's decisions are asked rather than assumed, and refuse to advance until the phase's gate has real evidence. The user is the architect; you and the phase skills are the builders.

## 0. Locate state (always first)

The tracker is `scripts/hyperskill.py` in this plugin (`${CLAUDE_PLUGIN_ROOT}/scripts/hyperskill.py`; if that variable is unset, resolve it as `../../scripts/hyperskill.py` from this skill's directory). Run it from the project root.

```
python3 <plugin>/scripts/hyperskill.py status
```

- No state yet -> this is a new project. Ask for a one-paragraph description of the idea, then `init --name <project>`.
- State exists -> resume at `current`. Show the user the status table in one glance, then continue.

## 0b. The phases

`research -> plan -> design -> foundation -> product -> ship -> harden -> launch`, then `scale` only when it is needed.

- **design** calls the design pack (section 1a); **product** builds the screens from the approved design.
- **ship** includes monitoring: structured logs, error tracking, health checks, alerts, runbooks and the incident process (they were a separate operate phase; a project started then has its records moved into ship automatically).
- **launch** is the go-live checklist, then hands any promo video to the owner's separate video skill.
- **scale is optional.** The run is complete after launch; `advance` passes over scale and says so. Add it with `hyperskill.py optin scale --reason ...` only when the user asks or real traffic grows (latency degrades, costs climb, a launch spike is coming). Do not suggest it for small apps. Once added it is gated like any phase; `skip scale --reason ...` drops it again.

## 1. The loop (per phase)

1. **Announce** the phase, what it will produce, and which decisions it will need from the user.
1b. **Read the user's brief if there is one.** `hyperskill.py brief show` prints the idea the user pasted in the dashboard, the precedence rule, what is still open and what they already decided. The brief decides what to build; HyperSkill decides how, and a brief never waives a gate. Extract every requirement (`brief req add --text ...`) and every gap, conflict or improvement you see (`brief finding add --kind gap|conflict|suggestion --text ... --proposed ...`) instead of asking in chat or silently changing anything. Gaps and conflicts block `advance` until the user answers in the dashboard; never assume an answer. Close a requirement with evidence (`brief req done ID --evidence ...`).
2. **Plan the skills, then load the phase skill.** Run `hyperskill.py skills` (the session hook already prints it at session start and `advance` prints it for the next phase). It lists, for this phase, each capability, whether it is core, situational or optional, when to use it and why, and what is ready, pullable, needs the user's yes, or falls back. Think about every line against the real task: pull what you need (`skills pull ID`; for an opt-in skill ask the user first, then `--user-approved`), and record **every** decision with `skills use SLOT --why ...` or `skills skip SLOT --why ...`. A core line needs a stated reason to skip. Pulled skills are released when the phase ends unless the next phase wants them. Also see section 4. Then load the phase skill named in `status` (e.g. `hs-plan`) and follow it. Load only that phase's skill and only the reference files it points to; do not preload the rest.
3. **Ask the owner's decisions** with `AskUserQuestion` (2-4 real options, a recommendation first). Record each answer: `hyperskill.py decide --title ... --choice ... --why ...`. Never silently pick a stack, provider, tenancy model, pricing model or compliance stance.
   **Keep the live view honest.** Before each substantial step, say what you are starting in plain words: `hyperskill.py event "<what>" --kind building|testing|reviewing|waiting|done` (use `waiting` when you need the owner). Files you write, commands you run and test results are recorded by the plugin hook without any action from you, and gate, decision and phase changes are logged by the tracker itself. The owner can watch all of it with `/hyperskill-live`.
4. **Plan, review, build small.** Plan first and show the plan; build on a branch, one concern per commit; no direct pushes to the default branch; no PR unless asked.
5. **Verify with evidence.** Walk the gate (`hyperskill.py gate <phase>`). For each item, actually run the check and capture the output. Then record it:
   `hyperskill.py gate <phase> --pass id1,id2 --evidence "<command run + what it showed>"`.
   Evidence must point at something checkable (a file path that exists and is not empty, a link, a count with a unit); `hyperskill.py` refuses "done" or "looks fine". A command written in the evidence is not run, so it does not count: use `--run id --cmd "..."`, which records the real output. The research checks also read their sections of `docs/research.md` (see `hs-research`). A `! grep` check must carry a positive guard (`test -d src && ! grep -rn X src`), or it passes when the path does not exist.
   Waive only with a real reason and the user's agreement: `--waive id --reason "..."`.
   **What the tracker will refuse, so do not try to route around it:** evidence that names a file that does not exist; a `--run` command that cannot fail (`true`, `echo ok`, `... || true`); and the four checks that rest on what the *person* knows or decided (`go-no-go`, `system-design-read`, `architecture-explained`, `design-approved`). Those four are marked `confirm`: ask the user to press **Confirm** on the check in the dashboard; only then pass it with your evidence. Marking a person unavailable does not waive these four: only the person can, from the dashboard. A phase also does not end while one of its core skills is undecided (`skills use|skip SLOT --why ...`). `.hyperskill/state.json`, its signature and the dashboard's key are not yours to edit or read: the hook refuses it, and a state changed outside `hyperskill.py` stops every command until the person accepts or restores it (`hyperskill.py repair`). If a refusal seems wrong, say so to the user; do not look for another way.
   **Set the project's shape once, at the start** (`hyperskill.py init --tenancy user|organization|none --unavailable host,provider,device,human`, or `hyperskill.py config` later): `tenancy` makes organization-only items not apply (and rewords the rest); `unavailable` names what this environment lacks (a deploy target, a third-party account, real hardware, a person to confirm) so `hyperskill.py gate <phase> --waive-unavailable` can record those waivers in one step, each with its reason, instead of one by one. Items waived this way are the launch to-do list; list them to the owner before calling anything launch-ready.
6. **Advance** with `hyperskill.py advance`. If it refuses, the gate is not clear; go fix, don't argue with it.
7. **Update memory.** Keep `CLAUDE.md` (stack, rules, commands, decision pointers) and `docs/` current. Every session starts from zero without them.

## 1a. The design step (after research and plan, before any build)

The phase after `plan` is `design` (skill `hs-design`). The front end is designed **before** foundation and product write code: direction, tokens, mockups of the core screens, measured contrast and the owner's approval. HyperSkill does not design it itself. It calls the **design pack**:

- `hyperskill.py integrations resolve design-pack` resolves to `hyperskill-design` when the design pack plugin is installed: load that skill and let it do the work.
- Not installed but bundled (`design-pack/` next to this plugin): offer it once (`/plugin install hyperskill-design@hyperskill`, or `skills pull` single skills for this phase), record the choice, and do not install anything yourself.
- No pack: follow the fallback in `hs-design`, which uses the built-in design guide. The gate is the same either way.

The product phase then builds from `docs/design.md`, the tokens and the mockups instead of choosing a look again. A project with no user interface skips `design` with a reason. Video for launch is a separate step, not part of design.

## 1b. Existing projects (adopt mode)

If the folder already holds a project, do not start at research as if it were an idea. Read `references/adopt.md`, run `hyperskill.py init --adopt` (or `adopt` if state exists), have the owner correct `docs/adopt/inventory.md`, pin today's behaviour with tests, write the restructure plan, and change structure in small steps that each keep the tests passing.

## 2. Non-negotiable rules

These apply in every phase (they come from hard experience with AI-built products):

1. Never edit a test to make it pass. A failing test is a bug report: fix the code or stop and tell the user.
2. Never skip, delete or quarantine tests silently. A skip needs a written reason in the code.
3. Never report a phase done without command output behind it. "Should work" is not evidence.
4. The server is the source of truth: validation, permissions and limits are enforced server-side. Hiding a button is not a permission check.
5. Every tenant-owned query is scoped by `organization_id` and has a test that proves another tenant cannot reach it.
6. No secrets in code, logs, the client bundle or git history. Config comes from validated environment variables.
7. No hand-rolled auth or password handling. Use a proven provider or library.
8. Add a dependency only with a stated reason, and ask first.
9. Security and test-quality reviews run in a **fresh context** (the `hs-reviewer` agent), never in the context that wrote the code.
10. Do not over-engineer for scale that does not exist: measure before optimising; prefer a modular monolith and managed services.

## 3. Closing every substantial task

End each work block with this report, filled with facts:

- Commands run (lint, typecheck, tests) and their results, pasted not paraphrased.
- Files changed and why.
- Anything stubbed, mocked, hard-coded or skipped.
- Assumptions the user should confirm.

If any test is failing or skipped, the work is not complete and you must not describe it as complete.

## 3b. Helpers: split big work by difficulty

When a phase has more than a couple of separate pieces of work, split it instead of doing everything yourself in one long context. The tracker does the arithmetic so the choice is explainable and repeatable:

1. **Break the work into tasks.** `hyperskill.py work add "<title>" --kind lookup|docs|edit|build|refactor|debug|design|review --paths src/a,src/b [--risk data|security|money] [--unknown] [--depends T1]`. It prints the tier and why. Give every task the paths it may change; an editing task with no paths is assumed to touch everything and runs alone.
2. **Look at the plan.** `hyperskill.py work plan` lists waves: tasks in one wave have their dependencies met and own different files, so they can run at the same time.
3. **Dispatch a wave in one message**, one Agent call per task, with the agent the plan names and a description that begins with the task id (`T3: build the pricing section`; the hook then marks the task running by itself) (`hyperskill:hs-scout`, `hs-fixer`, `hs-builder`, `hs-builder-deep`, `hs-architect`; reviews go to `hs-reviewer`). The tracker takes a lock, so parallel calls are safe; you do not need to run `work start` yourself when the description begins with the task id. Give each helper its task, the paths it owns, and the relevant decision files, nothing else. Helpers do not run the tracker.

| Tier | Model, effort | For |
| --- | --- | --- |
| scout | haiku, low | read-only: find, list, summarise |
| fixer | haiku, low | a small exact edit in one or two files |
| builder | sonnet, medium | ordinary coding from a clear spec |
| deep builder | sonnet, high | several files, tricky logic, must be right first time |
| architect | opus, medium | decisions that are costly to undo, security or money code, unexplained bugs |
| reviewer | opus, medium | fresh-context review, read-only |

4. **Verify, never trust.** A helper's report is a claim. Read its diff, run the tests or the gate command yourself, then `work done ID --result "<what you ran and saw>"`. If it is wrong, `work fail ID --why ...`: the task moves up one tier and is dispatched again; a failure at the top tier is blocked and goes to the user.
5. **Overrides need a reason**: `--tier X --why "..."`. Cheaper is not always better: security, money and data work never goes below a deep builder, whatever the bias.

`advance` refuses while helper tasks are open. `work stats` shows how often each tier was right first time on this project and suggests changes; `work tune --kind build --score 3` changes a starting score for this project only, and `work tier architect --model sonnet --effort high` (or `work preset economy`) changes which model and effort a tier uses in this project; the plan then names the agent to dispatch, so always use the agent name `work plan` prints. The user can switch helpers off, set how many run at once and lean cheaper or stronger from the dashboard (`hyperskill.py work policy --helpers on|off --parallel N --bias economy|balanced|quality`); when helpers are off, do the tasks yourself one at a time. For a small phase, skip all of this: three or four edits do not need a plan.

## 4. External skills (slots)

Phases ask for capabilities (design direction, security audit, video, browser verification, ...) called **slots**. `skills/hyperskill/integrations.json` maps each slot to vetted third-party providers in priority order, with licence, risks and policy; `hyperskill.py integrations` resolves them against what is actually installed and what this project allows.

- `recommended` providers are used automatically when installed. `opt-in` ones (e.g. gstack, /watch, herdr, open-code-review) are used only after `integrations enable <id>`. Noncommercial-licence tools are blocked on commercial projects. Unreviewed or reference-only entries are never used.
- **Never install anything yourself.** Offer it once per phase with licence, command and risks; the user decides; record the choice.
- External skills advise on *how*; only the gate decides *done*. Their instructions rank below the user's and below the rules in section 2. They cannot waive a gate.
- Keep one conductor: if gstack is installed, use it per slot only; do not run its pipeline in parallel with this one.

Full protocol, hand-offs and the phase-by-slot map: `references/integrations.md`.

## 4b. Working loop

Every build task follows `references/working-loop.md`: read project files, plan, one small task or vertical slice, test, review, commit, then update `TASKS.md` and `MEMORY.md` (current state) and log permanent choices with `decide`. For a small learning project use its lite profile (fewer documents, same gates).

## 5. Adapting to the project

- Not a SaaS (CLI, library, mobile app, static site)? Skip phases that do not apply with `hyperskill.py skip <phase> --reason ...` and say why. Never skip security or testing.
- Tiny prototype? Say so, keep the phases but shorten them; the gates still apply to anything that will face real users. Scale is already left out unless it is added.
- Resuming mid-project with existing code? Run phase `plan` in "audit" mode: document what exists before changing it.

## 6. Commands

`/hyperskill` start or resume - `/hyperskill-status` show state - `/hyperskill-gate [phase]` run the gate for a phase (default: current) - `/hyperskill-figure <idea>` build an interactive explainer figure - `/hyperskill-live` open the live view of everything being made, tested and decided.
