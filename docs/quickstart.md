# Quickstart

You need Claude Code and Python 3 (standard library only; developed on 3.13). Node 22+ is only needed for the launch phase and end-to-end tests.

## 1. Install

```
/plugin marketplace add raj742133/HyperSkill
/plugin install hyperskill@hyperskill
```

## 2. A new idea

In an empty folder: `/hyperskill "a deadline tracker for students"`. Claude asks the decisions that are yours, then works phase by phase.
`/hyperskill-status` shows every phase and its open checks; `/hyperskill-live` opens the dashboard.

## 3. A project you already have

In the project folder, in a terminal: `python3 <plugin>/scripts/hyperskill.py init --adopt` (or ask Claude: "adopt this project into HyperSkill").
It reads the folder (never runs it), then writes `docs/adopt/inventory.md`, `inventory.json` and `restructure-plan.md`. Read the inventory, correct it,
pin today's behaviour with tests, and only then restructure. `adopt scan` re-reads without writing; the plan file is never overwritten.

## 4. Watch it, and test it end to end

The dashboard has a file tree with diffs (what Claude changed is marked) and an end-to-end section. For tests: `hyperskill.py e2e init`, run
the install line it prints yourself, replace each `test.fixme` with a real test, then `hyperskill.py e2e run`. A green run can be recorded as the
evidence for the ship gate.

## When something is wrong

See [troubleshooting](troubleshooting.md). To remove it, see [uninstall](uninstall.md).
