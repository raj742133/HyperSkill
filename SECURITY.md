# Security

## Reporting a problem

Please report a vulnerability privately, not in a public issue: use GitHub's **Report a vulnerability** button on the
[Security tab](https://github.com/raj742133/HyperSkill/security/advisories/new). Say what you did, what you expected and what happened. You will get
a reply; fixes are made in the open once a release carrying them is out.

## What HyperSkill trusts, and what it does not

HyperSkill is a local tool. It runs on your computer, reads and writes inside your project folder, and talks to nothing on the network
except the dashboard on `127.0.0.1`. It has no accounts and sends no telemetry.

| Surface | Rule |
|---|---|
| **Dashboard** | Binds to `127.0.0.1` only. A browser needs the launch key (in the address HyperSkill prints) to get a session cookie; every action also needs a per-launch token, a matching `Host` and `Origin`, and a JSON body. Other local users and other websites are refused (including DNS rebinding). |
| **Project folder** | Treated as untrusted input. The code view refuses paths that leave the folder, symlinks at any level, `.git`, `.hyperskill`, and files that usually hold secrets; lines that look like secrets are replaced before they are sent. |
| **git** | Every git call turns off `core.fsmonitor`, external diff, textconv and hooks, so a cloned repository's own config cannot run a command through HyperSkill. |
| **Adopt mode** | Reads files, never executes the project's code, never follows symlinks, never stores a secret's text (only file and line). |
| **State** | `.hyperskill/state.json` is signed with a key kept beside it (mode 0600). A hand edit is detected and offered for repair; it is tamper-*evident*, not tamper-proof against someone who can read the key. |
| **Third-party skills** | Bundled packs are unmodified copies with a recorded commit and are **off until you enable them**. They are pattern-scanned, not audited: read a skill before you enable it. |

## What you run yourself

These start programs from **your** project, so they carry your project's trust, not HyperSkill's: `e2e run` (and the dashboard's Run button) runs the
project's own `node_modules/.bin/playwright`; the preview and the run controls run commands you configured. Only use them on code you would run anyway.
Do not run them on a repository you have only just cloned and have not read.

## Known limits

- A pause is not a security boundary against an agent that finds another way to run code.
- The dashboard trusts the user account it runs under; it is not designed for shared or remote machines. Do not forward its port.
- Windows and macOS are exercised by the test suite on Linux only until hosted CI runs there (see [docs/troubleshooting.md](docs/troubleshooting.md)).
