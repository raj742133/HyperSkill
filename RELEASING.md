# Releasing

1. `git checkout main && git pull`, then `bash scripts/check.sh` — it must end with no failures.
2. Bump `version` in `.claude-plugin/plugin.json` (and `.claude-plugin/marketplace.json` if it carries one). Add a dated section to `CHANGELOG.md`.
3. Regenerate what depends on counts: `python3 scripts/build_site.py && python3 scripts/build_design_doc.py && python3 scripts/audit_packs.py`; commit the result.
4. Open a PR, get it merged. Vercel deploys `site/` from `main` by itself.
5. Tag the merge commit and publish the release notes from the changelog section:
   ```
   git tag -a vX.Y.Z -m "HyperSkill X.Y.Z" && git push origin vX.Y.Z
   gh release create vX.Y.Z --title "HyperSkill X.Y.Z" --notes-file <(sed -n '/^## X.Y.Z/,/^## /p' CHANGELOG.md | sed '$d')
   ```
6. In a scratch folder, install from the marketplace the way a user would (`/plugin marketplace add raj742133/HyperSkill`, `/plugin install hyperskill@hyperskill`) and run `/hyperskill-status`.

Numbering: patch for fixes, minor for new commands, skills or gates, major when `state.json` or a command changes incompatibly (include the migration).
