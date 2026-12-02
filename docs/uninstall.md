# Uninstall

**The plugin** (Claude Code):

```
/plugin uninstall hyperskill@hyperskill
/plugin marketplace remove hyperskill
```

That removes the commands, skills and hooks. Nothing else on your computer was changed.

**A project's HyperSkill files** (only if you want them gone; this deletes your phase progress and evidence):

```
python3 <plugin>/scripts/hyperskill.py integrations disable --all   # removes the skills it copied into .claude/skills
rm -rf .hyperskill          # state, signing key, activity log, attached inputs
rm -rf docs/adopt           # only if adopt mode wrote it and you do not want it
rm -rf e2e playwright.config.*   # only if `e2e init` wrote them and you have not made them your own
```

Files you or Claude wrote as part of the project (code, `docs/`, tests) are yours and are left alone. If the dashboard is still running, close its
tab; it stops itself when idle.
