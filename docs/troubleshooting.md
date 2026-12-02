# Troubleshooting

| You see | Cause and fix |
|---|---|
| Dashboard says it is locked, or `401` | Open the **exact address HyperSkill printed** (it carries a launch key). A bare `127.0.0.1:port` has no session. |
| Dashboard did not start | Set nothing: it starts only inside a HyperSkill project. `HYPERSKILL_NO_LIVE=1` turns it off on purpose; run `/hyperskill-live` to start it by hand. |
| "state tampered" or "damaged" | `state.json` was edited or cut off. `hyperskill.py repair` shows what changed; `--accept` keeps your edit and signs it again, `--restore` goes back to the last backup. |
| Live preview cannot be tested | No Chrome-family browser found. Install one or point `HYPERSKILL_CHROME` at its binary. |
| Adopt says "Not a git repository" for a repo that is one | git refused the folder (it belongs to another user: "dubious ownership"). Run `git config --global --add safe.directory <folder>` and scan again. |
| Adopt stopped after 30,000 files | A scan reads at most 30,000 files; run it on the part of a monorepo you are changing. |
| Code view shows 4,000 files and "truncated" | The tree is capped; open files by path or narrow the folder. |
| A file is missing from the code view | Secret-looking files (`.env`, keys, certificates), `.git`, `.hyperskill`, symlinks and build folders are hidden on purpose. |
| `e2e run`: "Playwright is not installed" | HyperSkill installs nothing. Run `npm install -D @playwright/test && npx playwright install chromium` yourself. |
| `e2e run`: "incomplete" | The starter still has `test.fixme` placeholders. An incomplete run cannot be cited as evidence. |
| `e2e init` made `.cjs` files | Your `package.json` has `"type": "module"`; the starter uses `require`, so it is written as CommonJS. |
| GitHub Actions jobs fail in seconds with no log | The annotation reads "The job was not started because your account is locked due to a billing issue." That is on the GitHub account (Settings, Billing and plans), not in this repository. Until it is cleared, `bash scripts/check.sh` is the check. |
