# Contributing

HyperSkill is a Python 3 standard-library tool plus markdown skills. There is nothing to install to work on it.

```
git clone https://github.com/raj742133/HyperSkill && cd HyperSkill
bash scripts/install-git-hooks.sh     # runs the checks before every push
bash scripts/check.sh                 # the whole suite, shell and JS syntax, the plugin manifest
python3 -m unittest tests.test_adopt  # one file
```

## Rules that the tests enforce

- **Standard library only** in `scripts/`. No dependency, no download at run time.
- **Never print or store a secret.** Tests build fake keys from two string pieces so the repository itself never contains one.
- **The project folder is untrusted.** Anything that reads it must stay inside it, skip symlinks and use `adopt.git_cmd` for git.
- **Generated files are checked in and checked for drift:** `python3 scripts/build_site.py` (site/data.js) and `python3 scripts/build_design_doc.py` (docs/design-system.md). Run them when counts or the site CSS change.
- **Gates and orchestration must agree:** `skills/hyperskill/gates.json` and `orchestration.json` are compared by tests.
- **Bundled third-party packs are not edited.** Changes go upstream; `packs/` keeps the licence and the pinned commit.
- A new feature has a test that fails without it. A bug fix has a test that reproduces the bug first.

## Pull requests

One concern per PR. Describe what you ran and what you saw, and say plainly what you could not run. Hosted CI may be unavailable; the local
`scripts/check.sh` is the authority, and its tail belongs in the PR description.
