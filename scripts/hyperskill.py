#!/usr/bin/env python3
"""HyperSkill state and gate tracker.

Keeps the pipeline state in <project>/.hyperskill/state.json so any session can
resume. A phase may only be advanced once every gate item is either passed
(with evidence) or waived (with a reason). Standard library only.

Usage:
  hyperskill.py init [--name NAME] [--force] [--no-karpathy] [--noncommercial] [--tenancy organization|user|none] [--unavailable LIST] [--adopt]
  hyperskill.py e2e [init|run|status]     Playwright end-to-end tests: starter, run, record for the ship gate
  hyperskill.py adopt [scan|plan|status]   existing project: read it, write docs/adopt/inventory.md and restructure-plan.md
  hyperskill.py config [--tenancy T] [--unavailable LIST|none]   change tenancy / what this environment lacks
  hyperskill.py status [--json]
  hyperskill.py gate PHASE                          show gate items and their state
  hyperskill.py gate PHASE --pass ID[,ID] --evidence TEXT
  hyperskill.py gate PHASE --waive ID[,ID] --reason TEXT
  hyperskill.py gate PHASE --run ID --cmd COMMAND   run a command; pass only if it exits 0
  hyperskill.py gate PHASE --waive-unavailable      waive, in one recorded step, every open item that needs
                                                    something this environment lacks (host, provider, device, human)
  hyperskill.py advance                             move to the next phase if the gate is clear
  hyperskill.py skip PHASE --reason TEXT            skip a whole phase (recorded)
  hyperskill.py optin PHASE --reason TEXT           add an optional phase (scale) to the run: when the user asks or traffic grows
  hyperskill.py decide --title T --choice C --why W [--phase PHASE]
  hyperskill.py log TEXT
  hyperskill.py event TEXT [--kind building|testing|reviewing|waiting|done]
                                                    tell the live view what is happening right now
  hyperskill.py preview [list|add NAME --url U|--path P|remove NAME|detect]   what is being built, shown live in the dashboard
  hyperskill.py brief [show|set --file F|finding add ...|req add ...|resolve ID --state S]   the pasted idea, gaps and conflicts, your answers
  hyperskill.py catalog [list|select|unselect|brief] [IDS] [--group G --all|--recommended]
                                                    pick what to use (styles, skills, checks, add-ons); the picks reach the build
  hyperskill.py extras [list|done ID --evidence T|waive ID --reason T]   the checks that came from your picks
  hyperskill.py skills [list] [--phase P] [--json]  what each phase should use, when and why (the skill plan)
  hyperskill.py skills pull ID [--why T] [--user-approved]   install a bundled skill for this phase (opt-in ones need the user's yes)
  hyperskill.py skills use|skip SLOT --why TEXT     record the decision for the phase;  skills release [PHASE]
  hyperskill.py live [--port 4777] [--read-only]    open the live dashboard (127.0.0.1 only; it can also control the flow)
  hyperskill.py live --allow-run                    also let the dashboard chat box run Claude here (your login and usage; never started automatically)
  hyperskill.py live --ensure | --stop              start it in the background (what the session hook does) / stop it
  hyperskill.py config --autolive on|off            start the dashboard automatically when a session opens (default on)
  hyperskill.py pause | resume                      stop / allow Claude's file writes and commands (needs the plugin hook)
  hyperskill.py say TEXT                            queue an instruction that Claude receives on its next step
  hyperskill.py integrations [list] [--json]        vetted external skills and what is installed
  hyperskill.py integrations resolve SLOT [--json]  which provider to use for a capability slot
  hyperskill.py integrations phase [PHASE]          resolve every slot of a phase
  hyperskill.py integrations enable|disable ID|--all [--include-opt-in]
                                                    opt a provider in / out; bundled ones are installed into .claude/skills

Use --root DIR to point at the project (default: current directory).
"""
import argparse
import contextlib
import datetime
import glob
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import subprocess
import sys

try:
    import fcntl
except ImportError:  # Windows: no lock, same behaviour as before
    fcntl = None

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
import hs_activity as activity  # noqa: E402  (shared with the plugin hook and the live dashboard)
import hs_control as control  # noqa: E402
import hs_skills as skills  # noqa: E402
import hs_catalog as cat  # noqa: E402
import hs_brief as brief  # noqa: E402
import hs_preview  # noqa: E402
import hs_work as workmod  # noqa: E402
import hs_adopt as adoptmod  # noqa: E402
import hs_e2e as e2emod  # noqa: E402
import hs_research as research  # noqa: E402
GATES_PATH = os.path.join(_HERE, "..", "skills", "hyperskill", "gates.json")
# A phase id that no longer exists -> the phase its checks moved into. operate's logging, error-tracking, health, alert and runbook
# checks became part of ship (after 0.2.0). load_state() carries an older project's records across; nothing recorded is dropped.
MERGED_PHASES = {"operate": "ship"}
PASSED_OVER = ("skipped", "optional", "done")  # statuses `advance` and `skip` step over on the way to the next phase
INTEGRATIONS_PATH = os.path.join(_HERE, "..", "skills", "hyperskill", "integrations.json")


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_gates():
    with open(GATES_PATH, encoding="utf-8") as f:
        return json.load(f)["phases"]


def state_file(root):
    return os.path.join(root, ".hyperskill", "state.json")


def secret_file(root):
    return os.path.join(root, ".hyperskill", "secret.key")


def sig_file(root):
    return os.path.join(root, ".hyperskill", "state.sig")


def _secret(root):
    """This project's signing secret, made on first use. Only this user can read it, and the hook refuses to let Claude read it."""
    path = secret_file(root)
    try:
        with open(path, encoding="utf-8") as f:
            value = f.read().strip()
        if value:
            return value.encode()
    except OSError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    value = secrets.token_hex(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(value)
    return value.encode()


def _sign(root, data):
    return hmac.new(_secret(root), data, hashlib.sha256).hexdigest()


def integrity(root):
    """('ok'|'unsigned'|'tampered'|'damaged'|'missing', message). Looks only; changes nothing."""
    path = state_file(root)
    if not os.path.exists(path):
        return "missing", "no HyperSkill state here. Run: hyperskill.py init"
    with open(path, "rb") as f:
        data = f.read()
    try:
        st = json.loads(data.decode("utf-8"))
    except ValueError as exc:
        have = os.path.exists(path + ".bak")
        return "damaged", ("state.json cannot be read (%s). %s" % (str(exc)[:80], "Run `hyperskill.py repair --restore` to go back to the last good copy." if have
                                                                  else "There is no earlier copy to restore; fix the file by hand or re-run `hyperskill.py init --force`."))
    try:
        with open(sig_file(root), encoding="utf-8") as f:
            sig = f.read().strip()
    except OSError:
        sig = None
    if sig is None:
        if isinstance(st, dict) and st.get("signed"):
            return "tampered", "state.sig is missing although this project's state is signed: the state may have been changed outside HyperSkill commands."
        return "unsigned", "state is not signed yet"
    if not hmac.compare_digest(sig, _sign(root, data)):
        return "tampered", "state.json does not match its signature: it was changed outside HyperSkill commands."
    return "ok", ""


def load_state(root):
    path = state_file(root)
    kind, why = integrity(root)
    if kind == "missing":
        die(why)
    if kind in ("damaged", "tampered"):
        if kind == "tampered":
            try:
                activity.append(root, "refused", "state.json was changed outside HyperSkill commands; commands are refused until a person accepts or restores it")
            except OSError:
                pass
            why += (" Nothing was recorded or passed from it. If you made the change yourself, run `hyperskill.py repair --accept`; "
                    "to go back to the last copy HyperSkill wrote, run `hyperskill.py repair --restore`. (The dashboard offers both.)")
        die(why)
    with open(path, encoding="utf-8") as f:
        st = json.load(f)
    st.setdefault("commercial", True)
    st.setdefault("tenancy", "organization")
    st.setdefault("unavailable", [])
    st.setdefault("integrations", {"enabled": [], "disabled": []})
    merge_old_phases(st)
    add_new_phases(st)
    return st


def merge_old_phases(st, phases=None):
    """A project started before two phases merged (operate into ship, after 0.2.0) keeps everything it recorded: gate records, picked checks,
    helper tasks and skill decisions move to the phase that now holds them. If the old phase was skipped, its moved checks are waived
    with that same reason; if it was the current phase, the merged phase is reopened so its moved checks are finished there.
    In memory only, saved with the next change (like add_new_phases)."""
    phases = phases or load_gates()
    recs = st.setdefault("phases", {})
    for old, new in MERGED_PHASES.items():
        if old not in recs:
            continue
        rec = recs.pop(old)
        target = recs.setdefault(new, {"status": "pending", "gate": {}})
        gate = target.setdefault("gate", {})
        for gid, r in rec.get("gate", {}).items():
            gate.setdefault(gid, r)
        moved = [i for i in phase_def(phases, new)["gate"] if i.get("from") == old]
        when = now()
        if rec.get("status") == "skipped":
            why = "the %s phase was skipped before it merged into %s: %s" % (old, new, rec.get("reason", "no reason recorded"))
            for item in moved:
                if item["id"] not in gate and not item.get("confirm"):
                    gate[item["id"]] = {"state": "waived", "reason": why, "at": when}
        if st.get("current") == old:
            if target.get("status") == "skipped":  # what was skipped stays a recorded decision, not an open check
                why = "%s was skipped earlier: %s" % (new, target.get("reason", "no reason recorded"))
                for item in phase_def(phases, new)["gate"]:
                    if item.get("from") != old and item["id"] not in gate and not item.get("confirm"):
                        gate[item["id"]] = {"state": "waived", "reason": why, "at": when}
            st["current"] = new
            target["status"] = "active"
            target.pop("completed", None)
            target["reopened"] = {"at": when, "why": "%s merged into %s; its checks are finished here" % (old, new)}
        for e in st.get("extras", {}).values():
            if e.get("phase") == old:
                e["phase"] = new
        for t in st.get("work", {}).get("tasks", []):
            if t.get("phase") == old:
                t["phase"] = new
        for rec_p in st.get("pulled", []):
            if rec_p.get("phase") == old:
                rec_p["phase"] = new
        plan = st.get("skillplan", {})
        if old in plan:
            into = plan.setdefault(new, {})
            for slot, d in plan.pop(old).items():
                into.setdefault(slot, d)
        st.setdefault("migrations", []).append({"at": when, "what": "%s merged into %s" % (old, new)})
    return st


def next_phase(st, phases, after):
    """The phase after `after` that still has work: skipped, optional (not added) and finished phases are stepped over."""
    ids = [p["id"] for p in phases]
    idx = ids.index(after) + 1
    while idx < len(ids) and st["phases"][ids[idx]]["status"] in PASSED_OVER:
        idx += 1
    return ids[idx] if idx < len(ids) else None


def optional_hint(phase):
    return "optional: add it with `hyperskill.py optin %s --reason ...` %s" % (phase["id"], phase.get("when", "when it is needed"))


def add_new_phases(st):
    """A project started before a phase existed (the design phase came after plan in 0.3) gets it here, in memory, saved with the
    next change: pending if the project has not reached that point yet, skipped with a reason if it is already past it."""
    phases = st.setdefault("phases", {})
    defs = load_gates()
    ids = [p["id"] for p in defs]
    for i, pid in enumerate(ids):
        optional = defs[i].get("optional")
        if pid in phases:
            # a phase that became optional (scale, after 0.2.0) and that this project has not reached or added is optional from now on
            if optional and phases[pid]["status"] == "pending" and not phases[pid].get("opted_in"):
                phases[pid]["status"] = "optional"
            continue
        cur = st.get("current")
        past = cur is None or (cur in ids and ids.index(cur) > i)
        if optional:
            phases[pid] = {"status": "optional", "gate": {}}
        else:
            phases[pid] = {"status": "skipped", "gate": {}, "reason": "added to HyperSkill after this project had passed this point"} \
                if past else {"status": "pending", "gate": {}}
    return st


def save_state(root, st):
    path = state_file(root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    st["signed"] = True
    data = (json.dumps(st, indent=2) + "\n").encode("utf-8")
    if os.path.exists(path):
        try:
            with open(path, "rb") as f:
                before = f.read()
            json.loads(before.decode("utf-8"))
            with open(path + ".bak", "wb") as f:
                f.write(before)  # the last good copy, for `repair --restore`
        except (OSError, ValueError):
            pass
    tmp, sig_tmp = path + ".tmp", sig_file(root) + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    with open(sig_tmp, "w", encoding="utf-8") as f:
        f.write(_sign(root, data) + "\n")
    os.replace(tmp, path)
    os.replace(sig_tmp, sig_file(root))
    activity.ensure_gitignore(root)
    if not os.path.exists(path + ".bak"):
        with open(path + ".bak", "wb") as f:
            f.write(data)


@contextlib.contextmanager
def state_lock(root):
    """One tracker command at a time per project: several helpers and the hooks may call it in the same second, and each reads then rewrites the state."""
    path = os.path.join(root, ".hyperskill")
    if not os.path.isdir(path) or fcntl is None:
        yield
        return
    with open(os.path.join(path, "state.lock"), "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def die(msg, code=1):
    print("error: " + msg, file=sys.stderr)
    sys.exit(code)


def phase_def(phases, pid):
    for p in phases:
        if p["id"] == pid:
            return p
    if pid in MERGED_PHASES:
        die("'%s' is now part of '%s' (its checks moved there): use %s." % (pid, MERGED_PHASES[pid], MERGED_PHASES[pid]))
    die("unknown phase '%s'. Valid: %s" % (pid, ", ".join(p["id"] for p in phases)))


def csv(value):
    return [v.strip() for v in value.split(",") if v.strip()]


TENANCIES = ("organization", "user", "none")
NEEDS = ("host", "provider", "device", "human")


def applies(st, item):
    """An item with a tenancy list only applies to projects of that tenancy (default: organization)."""
    if item.get("adopted") and not st.get("adopted"):   # checks that only exist when HyperSkill was started on an existing project
        return False
    t = item.get("tenancy")
    return not t or st.get("tenancy", "organization") in t


def item_text(st, item):
    return item.get("text_by_tenancy", {}).get(st.get("tenancy", "organization"), item["text"])


def gate_summary(st, phase):
    """Return (open_ids, done_count, total) for a phase. Items that do not apply to this tenancy are not counted."""
    items = [i for i in phase["gate"] if applies(st, i)]
    recorded = st["phases"][phase["id"]]["gate"]
    open_ids = [i["id"] for i in items if i["id"] not in recorded]
    return open_ids, len(items) - len(open_ids), len(items)


def parse_unavailable(value):
    if value is None:
        return None
    if value.strip().lower() in ("", "none"):
        return []
    vals = csv(value)
    bad = [v for v in vals if v not in NEEDS]
    if bad:
        die("unknown --unavailable value(s): %s. Valid: %s" % (", ".join(bad), ", ".join(NEEDS)))
    return vals


def check_tenancy(value):
    if value is not None and value not in TENANCIES:
        die("--tenancy must be one of: %s" % ", ".join(TENANCIES))
    return value


EVIDENCE_HINT = ("evidence must point at something checkable: a file path (docs/x.md), a link, "
                 "or a count with a unit (12 tests, 40 ms). 'done' or 'looks fine' is not evidence. "
                 "A command written in the evidence is not run: to prove a check with a command, use --run ID --cmd COMMAND.")
PATH_TOKEN = re.compile(r"[\w.-]*[\w-]/[\w./-]*|[\w-][\w.-]*\.[A-Za-z0-9]{1,5}")


def backticked(text):
    """(paths, commands) written between backticks. A single token that looks like a file is a path; anything else is a command."""
    paths, cmds = [], []
    for m in re.finditer(r"`([^`]+)`", text):
        v = m.group(1).strip()
        (paths if PATH_TOKEN.fullmatch(v) and not v.startswith(("-", "http")) else cmds).append(v)
    return paths, cmds


def evidence_is_concrete(text):
    """True when the evidence names a file, a link or a count. A backticked command alone is not enough: nothing runs it."""
    t = text.strip()
    if len(t) < 20:
        return False
    paths, _ = backticked(t)
    plain = re.sub(r"`[^`]*`", " ", t) + " " + " ".join(paths)
    return bool(re.search(r"https?://\S+|[\w.-]+/[\w./-]+|\b[\w-]+\.(md|js|ts|py|json|yml|yaml|html|css|sh|sql|txt|png|jpg|pdf)\b"
                          r"|\b\d+(\.\d+)?\s*(tests?|requests?|ms|s|%|checks?|files?|findings?|pass(ed)?|fail(ed)?)\b", plain))


CITED = re.compile(r"(?<![\w/.:-])((?:[\w.-]+/)*[\w-][\w.-]*\.(?:md|js|jsx|mjs|ts|tsx|py|json|yml|yaml|html|css|sh|sql|txt|png|jpg|jpeg|svg|pdf|toml|go|rs|rb|php|java))\b")
SKIP_DIRS = {"node_modules", ".git", "__pycache__", ".venv", "venv", "dist", "build", ".next"}


def _has_content(path):
    """A directory, or a file with something in it besides whitespace. An empty file is not evidence."""
    if os.path.isdir(path):
        return True
    try:
        with open(path, "rb") as f:
            return bool(f.read(4096).strip()) or os.path.getsize(path) > 4096
    except OSError:
        return False


def missing_cited_files(root, text):
    """Files named in the evidence that are not in the project, or are empty. A claim about a file that does not exist is not evidence."""
    paths, _ = backticked(text)
    plain = re.sub(r"`[^`]*`|https?://\S+", " ", text) + " " + " ".join(paths)  # commands and links are not files of this project; backticked paths are
    missing, bare = [], []
    for m in CITED.finditer(plain):
        name = m.group(1)
        if re.fullmatch(r"\d[\d.]*", name.split(".")[0]) or name.lower().startswith(("e.g", "i.e")):
            continue
        full = os.path.join(root, name)
        if os.path.exists(full):
            if not _has_content(full):
                missing.append(name + " (empty)")
            continue
        (missing if "/" in name else bare).append(name)
    if bare:  # a bare file name is fine when it exists anywhere in the project
        want, seen = set(bare), set()
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            seen.update(want.intersection(files))
            if seen == want:
                break
        missing += sorted(want - seen)
    return sorted(set(missing))


TRIVIAL = re.compile(r"^\s*(true|:|exit\s+0|echo\b.*|printf\b.*|sleep\b.*|test\s+1|\[\s+1\s+\])\s*$")


def trivial_command(cmd):
    """A command that cannot fail proves nothing: `true`, `echo ok`, `anything || true`. Returns why, or None."""
    text = cmd.strip()
    if re.search(r"\|\|\s*(true|:|exit\s+0)\b|;\s*(true|:|exit\s+0)\s*$", text):
        return "it ends in `|| true` or `; true`, so it passes whatever the real command does"
    parts = [x for x in re.split(r"&&|;|\|\|", text) if x.strip()]
    if not parts or all(TRIVIAL.match(x) for x in parts):
        return "it only prints something or does nothing, so it passes whether or not the work exists"
    return None


def person_key_ok(root):
    """True only for the person at the dashboard: the confirm key is handed to the dashboard's own commands, never to Claude."""
    want = (os.environ.get("HYPERSKILL_CONFIRM_KEY") or "").strip()
    try:
        with open(os.path.join(root, ".hyperskill", "live.key"), encoding="utf-8") as f:
            have = f.read().strip()
    except OSError:
        have = ""
    return bool(have) and hmac.compare_digest(want, have)


def research_problems(root, st, phase_id, item_id):
    """The research gate reads docs/research.md: a check about the file passes only when its section backs it."""
    return research.problems(root, item_id, st) if phase_id == "research" else []


def confirmed(st, phase, item):
    return "%s/%s" % (phase, item) in st.get("confirmations", {})


def vacuous_negated_check(cmd):
    """`! grep ...` passes when the file does not exist. Require a positive existence guard next to it."""
    negated = re.search(r"(^|[;&|(]|&&)\s*!\s*(\w+\s+)*?(grep|rg|egrep|fgrep)\b", cmd)
    guarded = re.search(r"\btest\s+-[edfs]\b|\[\s+-[edfs]\s", cmd)
    return bool(negated and not guarded)


def cmd_init(args):
    phases = load_gates()
    path = state_file(args.root)
    if os.path.exists(path) and not args.force:
        die("state already exists. Use --force to overwrite.")
    st = {
        "name": args.name or os.path.basename(os.path.abspath(args.root)),
        "created": now(),
        "current": phases[0]["id"],
        "commercial": not args.noncommercial,
        "tenancy": check_tenancy(args.tenancy) or "organization",
        "unavailable": parse_unavailable(args.unavailable) or [],
        "integrations": {"enabled": [], "disabled": []},
        "phases": {p["id"]: {"status": "optional" if p.get("optional") else "pending", "gate": {}} for p in phases},
        "decisions": [],
        "log": [],
    }
    st["phases"][phases[0]["id"]]["status"] = "active"
    for stale in (secret_file(args.root), sig_file(args.root)):  # a fresh start gets a fresh secret
        if os.path.exists(stale):
            os.remove(stale)
    if not args.no_karpathy:  # the coding rules are tiny (one 3 KB skill) and are meant to be always on, so they are the one default
        st["integrations"]["enabled"].append(DEFAULT_ON)
        install_pack(args.root, st, DEFAULT_ON)
    save_state(args.root, st)
    activity.append(args.root, "init", "Started %s: %s, tenancy %s" % (st["name"], "commercial" if st["commercial"] else "non-commercial", st["tenancy"]),
                    phase=st["current"], unavailable=",".join(st["unavailable"]) or None)
    print("initialised %s (%s, tenancy: %s%s); current phase: %s"
          % (st["name"], "commercial" if st["commercial"] else "non-commercial", st["tenancy"],
             ", unavailable: " + ",".join(st["unavailable"]) if st["unavailable"] else "", st["current"]))
    if not args.no_karpathy:
        print("coding rules on: Karpathy guidelines installed and read at every session start (turn off: integrations disable %s)" % DEFAULT_ON)
    if getattr(args, "adopt", False):
        adopt_scan(args.root, st, announce=True)


def cmd_config(args):
    st = load_state(args.root)
    if args.autolive is not None:
        st["autolive"] = args.autolive == "on"
        save_state(args.root, st)
        activity.append(args.root, "config", "Dashboard auto-start " + args.autolive)
        print("autolive: " + args.autolive)
        if args.tenancy is None and args.unavailable is None:
            return
    if args.tenancy is None and args.unavailable is None:
        print("tenancy: %s\nunavailable: %s\nautolive: %s" % (st["tenancy"], ", ".join(st["unavailable"]) or "(nothing)", "on" if st.get("autolive", True) else "off"))
        return
    if args.tenancy is not None:
        st["tenancy"] = check_tenancy(args.tenancy)
    un = parse_unavailable(args.unavailable)
    if un is not None:
        st["unavailable"] = un
    save_state(args.root, st)
    activity.append(args.root, "config", "Set tenancy %s, unavailable here: %s" % (st["tenancy"], ", ".join(st["unavailable"]) or "nothing"), phase=st["current"])
    print("tenancy: %s; unavailable: %s" % (st["tenancy"], ", ".join(st["unavailable"]) or "(nothing)"))


def cmd_status(args):
    phases = load_gates()
    st = load_state(args.root)
    if args.json:
        out = dict(st)
        out["next_open_items"] = gate_summary(st, phase_def(phases, st["current"]))[0] if st["current"] else []
        print(json.dumps(out, indent=2))
        return
    print("project: %s" % st["name"])
    for p in phases:
        ps = st["phases"][p["id"]]
        _, done, total = gate_summary(st, p)
        marker = {"done": "[x]", "active": "[>]", "skipped": "[-]", "optional": "[?]"}.get(ps["status"], "[ ]")
        extra = ""
        if ps["status"] == "skipped":
            extra = "  skipped: " + ps.get("reason", "")
        elif ps["status"] == "optional":
            extra = "  " + optional_hint(p)
        print("%s %-10s %-34s gate %d/%d%s" % (marker, p["id"], p["title"], done, total, extra))
    print("decisions recorded: %d" % len(st["decisions"]))
    print("tenancy: %s; unavailable here: %s" % (st["tenancy"], ", ".join(st["unavailable"]) or "(nothing)"))
    if st["current"]:
        cur = phase_def(phases, st["current"])
        open_ids, _, _ = gate_summary(st, cur)
        print("current: %s (skill: %s)" % (cur["id"], cur["skill"]))
        if open_ids:
            print("open gate items: " + ", ".join(open_ids))
        else:
            print("gate clear - run: hyperskill.py advance")
    else:
        print("pipeline complete")


def cmd_gate(args):
    phases = load_gates()
    st = load_state(args.root)
    ph = phase_def(phases, args.phase)
    rec = st["phases"][ph["id"]]["gate"]
    valid = {i["id"] for i in ph["gate"]}
    touched = []
    if args.run_id:
        if not args.cmd:
            die("--run needs --cmd COMMAND.")
        if args.run_id not in valid:
            die("'%s' is not a gate item of phase %s" % (args.run_id, ph["id"]))
        why_trivial = trivial_command(args.cmd)
        if why_trivial:
            die("this command proves nothing: %s. Run the real check (the tests, a grep that must match, a build). Nothing recorded." % why_trivial)
        need = [i for i in ph["gate"] if i["id"] == args.run_id and i.get("confirm") and not confirmed(st, ph["id"], i["id"])]
        if need:
            die("'%s' needs the user's own confirmation first: ask them to press Confirm on it in the dashboard (Checks), then record it." % args.run_id)
        why_not = research_problems(args.root, st, ph["id"], args.run_id)
        if why_not:
            die("'%s' cannot pass yet: %s. Nothing recorded." % (args.run_id, "; ".join(why_not)))
        if vacuous_negated_check(args.cmd):
            die("this check negates a grep (`! grep ...`), which also passes when the file or directory does not exist. "
                "Add a positive guard, e.g. `test -d src && ! grep -rn PATTERN src`. Nothing recorded.")
        try:
            r = subprocess.run(args.cmd, shell=True, cwd=args.root, capture_output=True, text=True, timeout=args.timeout)
        except subprocess.TimeoutExpired:
            die("command timed out after %ss; nothing recorded." % args.timeout)
        full = (r.stdout or "") + (r.stderr or "")
        tail = full.strip()[-400:]
        summary = activity.parse_test_summary(full)
        label = next((item_text(st, i) for i in ph["gate"] if i["id"] == args.run_id), args.run_id)
        if summary:
            activity.append(args.root, "test", "%s: %d passed, %d failed" % (summary["runner"], summary["passed"], summary["failed"]),
                            phase=ph["id"], item=args.run_id, cmd=args.cmd, **summary)
        if r.returncode != 0:
            activity.append(args.root, "check_failed", "%s/%s did not pass (exit %d)" % (ph["id"], args.run_id, r.returncode),
                            phase=ph["id"], item=args.run_id, label=label, cmd=args.cmd, output=tail[-300:])
            print(tail)
            die("command exited %d; '%s' stays open." % (r.returncode, args.run_id))
        rec[args.run_id] = {"state": "passed", "evidence": "ran `%s` -> exit 0. Output tail: %s" % (args.cmd, tail or "(none)"),
                            "at": now(), "ran": True}
        activity.append(args.root, "gate_pass", "%s/%s passed by running a command" % (ph["id"], args.run_id),
                        phase=ph["id"], item=args.run_id, label=label, ran=True, cmd=args.cmd, output=tail[-300:])
        touched.append(args.run_id)
    if args.pass_ids:
        if not args.evidence or not args.evidence.strip():
            die("--pass needs --evidence (what was run / seen). No evidence, no pass.")
        if not evidence_is_concrete(args.evidence):
            die("--pass: " + EVIDENCE_HINT + " If you cannot point at anything, waive the item with a reason instead.")
        gone = missing_cited_files(args.root, args.evidence)
        if gone:
            die("--pass: the evidence names files that are not in this project: %s. Write the file, or say what you actually saw. Nothing recorded." % ", ".join(gone))
        for gid in csv(args.pass_ids):
            if gid not in valid:
                die("'%s' is not a gate item of phase %s" % (gid, ph["id"]))
            if any(i["id"] == gid and i.get("confirm") and not confirmed(st, ph["id"], gid) for i in ph["gate"]):
                die("'%s' needs the user's own confirmation: ask them to press Confirm on it in the dashboard (Checks), then pass it with your evidence. "
                    "Their word cannot come from you." % gid)
            why_not = research_problems(args.root, st, ph["id"], gid)
            if why_not:
                die("'%s' cannot pass yet: %s. Nothing recorded." % (gid, "; ".join(why_not)))
            rec[gid] = {"state": "passed", "evidence": args.evidence.strip(), "at": now()}
            activity.append(args.root, "gate_pass", "%s/%s passed" % (ph["id"], gid), phase=ph["id"], item=gid,
                            label=next((item_text(st, i) for i in ph["gate"] if i["id"] == gid), gid), evidence=args.evidence.strip())
            touched.append(gid)
    if args.waive_ids:
        if not args.reason or not args.reason.strip():
            die("--waive needs --reason.")
        for gid in csv(args.waive_ids):
            if gid not in valid:
                die("'%s' is not a gate item of phase %s" % (gid, ph["id"]))
            if any(i["id"] == gid and i.get("confirm") and not confirmed(st, ph["id"], gid) for i in ph["gate"]) and not person_key_ok(args.root):
                die("'%s' is about what the user knows or decided, so it cannot be waived on their behalf. Ask them to Confirm it in the dashboard, "
                    "or to waive it there themselves." % gid)
            rec[gid] = {"state": "waived", "reason": args.reason.strip(), "at": now()}
            activity.append(args.root, "gate_waive", "%s/%s waived" % (ph["id"], gid), phase=ph["id"], item=gid,
                            label=next((item_text(st, i) for i in ph["gate"] if i["id"] == gid), gid), reason=args.reason.strip())
            touched.append(gid)
    if args.confirm_id:
        if not person_key_ok(args.root):
            die("only the person using the dashboard can confirm: press Confirm on the check there. (This command needs the dashboard's key, which Claude does not have.)")
        if args.confirm_id not in valid:
            die("'%s' is not a gate item of phase %s" % (args.confirm_id, ph["id"]))
        if not any(i["id"] == args.confirm_id and i.get("confirm") for i in ph["gate"]):
            die("'%s' does not need a confirmation" % args.confirm_id)
        st.setdefault("confirmations", {})["%s/%s" % (ph["id"], args.confirm_id)] = {"at": now(), "by": "the user, in the dashboard", "note": (args.reason or "")[:300]}
        activity.append(args.root, "note", "%s/%s confirmed by the user in the dashboard" % (ph["id"], args.confirm_id), phase=ph["id"], item=args.confirm_id)
        touched.append(args.confirm_id)
    if args.waive_unavailable:
        if not st["unavailable"]:
            die("nothing is marked unavailable. Set it with: hyperskill.py config --unavailable host,provider,device,human")
        person = person_key_ok(args.root)
        kept = []
        for item in ph["gate"]:
            lacking = [n for n in item.get("needs", []) if n in st["unavailable"]]
            if applies(st, item) and item["id"] not in rec and lacking and item.get("confirm") and not person:
                kept.append(item["id"])  # the user's own call: only the person at the dashboard can waive it, even when no one is around
                continue
            if applies(st, item) and item["id"] not in rec and lacking:
                rec[item["id"]] = {"state": "waived", "at": now(), "unavailable": lacking,
                                   "reason": "needs %s, which this environment does not have. Revisit before a real launch." % "+".join(lacking)}
                activity.append(args.root, "gate_waive", "%s/%s waived: needs %s" % (ph["id"], item["id"], "+".join(lacking)),
                                phase=ph["id"], item=item["id"], label=item_text(st, item), reason=rec[item["id"]]["reason"])
                touched.append(item["id"])
        if kept:
            print("kept open: %s. %s the user's own call, so only they can waive it (in the dashboard); marking a person unavailable does not."
                  % (", ".join(kept), "It is" if len(kept) == 1 else "They are"))
        if not touched and not kept:
            print("(no open item in %s needs something unavailable)" % ph["id"])
    if touched:
        save_state(args.root, st)
    # Acting on items prints only those items; asking (no action flags) prints the whole gate.
    for item in ph["gate"]:
        r = rec.get(item["id"])
        if touched and item["id"] not in touched:
            continue
        if not applies(st, item):
            tag, r = "[n/a]", None
        else:
            tag = {"passed": "[x]", "waived": "[~]"}.get(r["state"], "[ ]") if r else "[ ]"
        need = "  (needs: %s)" % ",".join(item["needs"]) if item.get("needs") and not r else ""
        print("%s %-22s %s%s" % (tag, item["id"], item_text(st, item), need))
        if r:
            print("      %s: %s" % (r["state"], r.get("evidence") or r.get("reason")))
        elif tag == "[n/a]":
            print("      only for projects started with adopt mode" if item.get("adopted") else "      not applicable for tenancy '%s'" % st["tenancy"])


ADOPT_DIR = os.path.join("docs", "adopt")


def adopt_scan(root, st=None, announce=False):
    """Read the project, write docs/adopt/inventory.{md,json} and the plan skeleton, and mark the project as adopted."""
    st = st or load_state(root)
    report = adoptmod.scan(root)
    out = os.path.join(root, ADOPT_DIR)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "inventory.md"), "w", encoding="utf-8") as f:
        f.write(adoptmod.render(report))
    with open(os.path.join(out, "inventory.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, default=str)
    plan = os.path.join(out, "restructure-plan.md")
    if not os.path.exists(plan):
        with open(plan, "w", encoding="utf-8") as f:
            f.write(adoptmod.plan_template())
    st["adopted"] = True
    st["adopt"] = {"scanned": now(), "files": report["files"], "tests": report["tests"]["files"], "risks": len(report["risks"]),
                   "high_risks": sum(1 for k in report["risks"] if k["severity"] == "high")}
    save_state(root, st)
    activity.append(root, "adopt", "Read the existing project: " + adoptmod.summary_line(report), phase=st["current"])
    print("adopt mode: " + adoptmod.summary_line(report))
    print("  wrote %s/inventory.md, inventory.json and restructure-plan.md" % ADOPT_DIR.replace(os.sep, "/"))
    order = {"high": 0, "medium": 1, "low": 2}
    for k in sorted(report["risks"], key=lambda k: order[k["severity"]])[:8]:
        print("  [%s] %s: %s" % (k["severity"], k["id"], k["text"][:150]))
    if report["evidence_candidates"]:
        print("  files that may already answer gate checks: " + ", ".join(sorted(report["evidence_candidates"])))
    print("next: read docs/adopt/inventory.md and correct it; then pin today's behaviour with tests before any restructure (see skills/hyperskill/references/adopt.md)")
    return report


def cmd_adopt(args):
    st = load_state(args.root)
    what = args.what or "scan"
    if what == "scan":
        adopt_scan(args.root, st)
    elif what == "plan":
        path = os.path.join(args.root, ADOPT_DIR, "restructure-plan.md")
        if not os.path.exists(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(adoptmod.plan_template())
            print("wrote docs/adopt/restructure-plan.md")
        else:
            print("docs/adopt/restructure-plan.md already exists; edit it (nothing was overwritten)")
        st["adopted"] = True
        save_state(args.root, st)
    else:
        if not st.get("adopted"):
            print("not in adopt mode. Run: hyperskill.py adopt")
            return
        a = st.get("adopt", {})
        print("adopt mode: scanned %s; %s files, %s test files, %s risks (%s high)" % (a.get("scanned"), a.get("files"), a.get("tests"), a.get("risks"), a.get("high_risks")))
        for gid in ("inventory-read", "behaviour-pinned", "restructure-plan", "restructure-steps-proven"):
            for ph in load_gates():
                for it in ph["gate"]:
                    if it["id"] == gid:
                        r = st["phases"][ph["id"]]["gate"].get(gid)
                        print("  [%s] %-26s (%s) %s" % ({"passed": "x", "waived": "~"}.get(r["state"], " ") if r else " ", gid, ph["id"], it["text"][:90]))


def cmd_e2e(args):
    what = args.what or "status"
    if what == "init":
        copied, skipped = e2emod.init(args.root)
        for c in copied:
            print("wrote " + c.replace(os.sep, "/"))
        for k in skipped:
            print("kept " + k.replace(os.sep, "/") + " (already there)")
        print("next, run these yourself (HyperSkill installs nothing): " + " && ".join(e2emod.INSTALL))
        print("then replace each test.fixme in e2e/critical-flows.spec.js with a real test, and run: hyperskill.py e2e run")
    elif what == "run":
        rec = e2emod.run(args.root, args.grep)
        print("end-to-end tests: " + rec["verdict"])
        if rec.get("error"):
            print("  " + rec["error"])
        else:
            print("  %d passed, %d failed, %d flaky, %d skipped in %.1f s" % (rec["passed"], rec["failed"], rec["flaky"], rec["skipped"], rec["duration_ms"] / 1000))
            for f in rec["failing"][:8]:
                print("  FAIL %s: %s" % (f["title"], f["error"]))
            for t in rec["flaky_titles"][:5]:
                print("  FLAKY (passed only on retry) " + t)
            if rec.get("fixme"):
                print("  %d placeholder test(s) (test.fixme): those flows are not covered yet, so this run cannot be cited as evidence" % rec["fixme"])
            elif rec["skipped"]:
                print("  %d skipped: each skip needs a written reason before the skips-justified check" % rec["skipped"])
        activity.append(args.root, "test", "End-to-end tests: %s" % rec["verdict"], passed=rec.get("passed"), failed=rec.get("failed"), runner="playwright") if "passed" in rec else None
        ev = e2emod.evidence(rec)
        if ev and rec["verdict"] == "green":
            print("evidence for the e2e-critical check (after you confirm the flows are covered): " + ev)
        if rec["verdict"] != "green":
            sys.exit(1)
    else:
        st = e2emod.state(args.root)
        print("config: %s; installed: %s; last run: %s" % ("yes" if st["configured"] else "no (run: hyperskill.py e2e init)", "yes" if st["installed"] else "no (" + " && ".join(st["install"]) + ")", st["verdict"]))
        if st["last"] and "passed" in st["last"]:
            l = st["last"]
            print("  %d passed, %d failed, %d flaky, %d skipped at %s" % (l["passed"], l["failed"], l["flaky"], l["skipped"], l["at"]))


def cmd_advance(args):
    phases = load_gates()
    st = load_state(args.root)
    if not st["current"]:
        die("pipeline already complete.")
    cur = phase_def(phases, st["current"])
    open_ids, _, _ = gate_summary(st, cur)
    if open_ids:
        activity.append(args.root, "refused", "Cannot leave %s: %d check%s still open" % (cur["id"], len(open_ids), "" if len(open_ids) == 1 else "s"),
                        phase=cur["id"], open=",".join(open_ids))
        die("gate not clear for '%s'. Open items: %s" % (cur["id"], ", ".join(open_ids)))
    stale = ["%s (%s)" % (gid, "; ".join(why)) for gid, r in st["phases"][cur["id"]]["gate"].items()
             if r.get("state") == "passed" for why in [research_problems(args.root, st, cur["id"], gid)] if why]
    if stale:  # the file changed after the check passed: what passed must still be true when the phase ends
        activity.append(args.root, "refused", "Cannot leave %s: docs/research.md no longer backs %d passed check%s" % (cur["id"], len(stale), "" if len(stale) == 1 else "s"),
                        phase=cur["id"], open=",".join(x.split(" ")[0] for x in stale))
        die("docs/research.md no longer backs these passed checks: %s. Fix the file; nothing advanced." % "; ".join(stale))
    waiting = brief.open_blocking(st)
    if waiting:
        activity.append(args.root, "refused", "Cannot leave %s: %d question%s about the brief still open" % (cur["id"], len(waiting), "" if len(waiting) == 1 else "s"),
                        phase=cur["id"], open=",".join(waiting))
        die("the user has not answered these gaps or conflicts in the brief yet: %s. They answer in the dashboard (or `brief resolve ID ...`); "
            "do not assume the answer." % ", ".join(waiting))
    open_w = workmod.open_tasks(st, cur["id"])
    if open_w:
        activity.append(args.root, "refused", "Cannot leave %s: %d helper task%s unfinished" % (cur["id"], len(open_w), "" if len(open_w) == 1 else "s"),
                        phase=cur["id"], open=",".join(open_w))
        die("helper tasks still open in '%s': %s. Finish each with `work done ID --result ...` (after you verified it), or `work drop ID --why ...`; "
            "a task marked blocked needs the user." % (cur["id"], ", ".join(open_w)))
    open_x = cat.open_extras(st, cur["id"])
    if open_x:
        activity.append(args.root, "refused", "Cannot leave %s: %d selected check%s still open" % (cur["id"], len(open_x), "" if len(open_x) == 1 else "s"),
                        phase=cur["id"], open=",".join(i for i, _ in open_x))
        die("selected checks still open in '%s': %s. Close each with `extras done ID --evidence ...` or `extras waive ID --reason ...` "
            "(the user picked them in the catalogue)." % (cur["id"], ", ".join(i for i, _ in open_x)))
    undecided = skills.undecided_core(sys.modules[__name__], args.root, st, cur["id"])
    if undecided:
        activity.append(args.root, "refused", "Cannot leave %s: core skill%s not decided" % (cur["id"], "" if len(undecided) == 1 else "s"),
                        phase=cur["id"], open=",".join(undecided))
        die("skills not decided in %s: %s. Record each with `hyperskill.py skills use SLOT --why ...` (say if you used the fallback) "
            "or `skills skip SLOT --why ...`; see `hyperskill.py skills --phase %s`." % (cur["id"], ", ".join(undecided), cur["id"]))
    st["phases"][cur["id"]]["status"] = "done"
    st["phases"][cur["id"]]["completed"] = now()
    ids = [p["id"] for p in phases]
    nxt = next_phase(st, phases, cur["id"])
    for p in phases[ids.index(cur["id"]) + 1:(ids.index(nxt) if nxt else len(ids))]:
        if st["phases"][p["id"]]["status"] != "optional":
            continue
        waiting = len(cat.open_extras(st, p["id"])) + len(workmod.open_tasks(st, p["id"]))
        print("passed over %s (%s)%s" % (p["id"], optional_hint(p),
                                         "; %d picked check%s or task%s wait there" % (waiting, "" if waiting == 1 else "s", "" if waiting == 1 else "s")
                                         if waiting else ""))
    idx = ids.index(nxt) if nxt else len(ids)
    if idx >= len(ids):
        st["current"] = None
        print("pipeline complete")
        activity.append(args.root, "advance", "Finished %s: the pipeline is complete" % cur["id"], phase=cur["id"], to="complete")
    else:
        st["current"] = ids[idx]
        st["phases"][ids[idx]]["status"] = "active"
        print("advanced: %s -> %s" % (cur["id"], ids[idx]))
        activity.append(args.root, "advance", "Finished %s, now in %s" % (cur["id"], ids[idx]), phase=cur["id"], to=ids[idx])
        me = sys.modules[__name__]
        gone = skills.release(me, args.root, st, cur["id"], keep=skills.wanted_next(me, args.root, st, ids[idx]))
        if gone:
            print("released at the end of %s: %s" % (cur["id"], ", ".join(gone)))
        print(skills.render(ids[idx], skills.plan(me, args.root, st, ids[idx]), short=True))
        picked = cat.brief(me, args.root, st, ids[idx])
        if picked:
            print(picked)
    save_state(args.root, st)


def cmd_skip(args):
    phases = load_gates()
    st = load_state(args.root)
    ph = phase_def(phases, args.phase)
    if not args.reason or not args.reason.strip():
        die("--reason is required to skip a phase.")
    if st["phases"][ph["id"]]["status"] == "done":
        die("phase already done.")
    st["phases"][ph["id"]]["status"] = "skipped"
    st["phases"][ph["id"]]["reason"] = args.reason.strip()
    if st["current"] == ph["id"]:
        st["current"] = next_phase(st, phases, ph["id"])
        if st["current"]:
            st["phases"][st["current"]]["status"] = "active"
    save_state(args.root, st)
    activity.append(args.root, "skip", "Skipped %s" % ph["id"], phase=ph["id"], reason=args.reason.strip())
    print("skipped %s; current: %s" % (ph["id"], st["current"]))


def cmd_optin(args):
    """Add an optional phase (scale) to this project's run. Its checks are then gated like any other phase."""
    phases = load_gates()
    st = load_state(args.root)
    ph = phase_def(phases, args.phase)
    if not ph.get("optional"):
        die("'%s' is not optional: it is part of every run." % ph["id"])
    if not args.reason or not args.reason.strip():
        die("--reason is required: say why this phase is needed now (the user asked, traffic grew, ...).")
    rec = st["phases"][ph["id"]]
    if rec["status"] in ("done", "active"):
        die("'%s' is already %s." % (ph["id"], "finished" if rec["status"] == "done" else "the current phase"))
    ids = [p["id"] for p in phases]
    if st["current"] and ids.index(ph["id"]) < ids.index(st["current"]):
        die("'%s' comes before the current phase (%s); finish the run first, then add it." % (ph["id"], st["current"]))
    rec["opted_in"] = {"at": now(), "reason": args.reason.strip()}
    rec.pop("reason", None)
    if st["current"] is None:
        st["current"] = ph["id"]
        rec["status"] = "active"
    else:
        rec["status"] = "pending"
    save_state(args.root, st)
    activity.append(args.root, "optin", "Added %s: %s" % (ph["id"], args.reason.strip()), phase=ph["id"], reason=args.reason.strip())
    print("added %s (%s); current: %s" % (ph["id"], args.reason.strip(), st["current"]))


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:50] or "decision"


def cmd_decide(args):
    st = load_state(args.root)
    n = len(st["decisions"]) + 1
    entry = {
        "n": n,
        "title": args.title,
        "choice": args.choice,
        "why": args.why,
        "phase": args.phase or st["current"],
        "at": now(),
    }
    st["decisions"].append(entry)
    ddir = os.path.join(args.root, "docs", "decisions")
    os.makedirs(ddir, exist_ok=True)
    fname = "%04d-%s.md" % (n, slugify(args.title))
    with open(os.path.join(ddir, fname), "w", encoding="utf-8") as f:
        f.write("# %04d. %s\n\n- Date: %s\n- Phase: %s\n\n## Decision\n%s\n\n## Why\n%s\n\n"
                "## Alternatives considered\n_Add here._\n\n## Consequences\n_Add here._\n"
                % (n, args.title, entry["at"], entry["phase"], args.choice, args.why))
    save_state(args.root, st)
    activity.append(args.root, "decision", "Decision %d: %s" % (n, args.title), phase=entry["phase"], n=n, choice=args.choice, why=args.why)
    print("recorded decision %d -> docs/decisions/%s" % (n, fname))


def cmd_log(args):
    st = load_state(args.root)
    st["log"].append({"at": now(), "text": args.text})
    save_state(args.root, st)
    activity.append(args.root, "note", args.text, phase=st["current"])
    print("logged")


KINDS = ("building", "testing", "reviewing", "waiting", "done")


def cmd_event(args):
    st = load_state(args.root)
    ok = activity.append(args.root, "progress", args.text, phase=st["current"], kind=args.kind)
    print("shown in the live view" if ok else "could not write the activity log (continuing)")


def cmd_live(args):
    import hs_live
    if args.stop:
        print("stopped" if hs_live.stop(args.root) else "no live view is running for this project")
        return
    if args.open:
        url = hs_live.ensure(args.root, args.port)
        path = hs_live.open_in_browser(args.root) if url else None
        import time
        time.sleep(0.4)  # let the opener thread start before this process exits
        print("opened %s in your browser (signed in)" % url if path else "could not open the live view; if one is running, open .hyperskill/open.html yourself")
        return
    if args.ensure:
        url = hs_live.ensure(args.root, args.port)
        print(url or "could not start the live view")
        return
    hs_live.serve(args.root, args.port, open_browser=not args.no_open, control=not args.read_only, idle_hours=args.idle_hours, allow_run=args.allow_run)


def cmd_skills(args):
    me = sys.modules[__name__]
    st = load_state(args.root)
    action = args.action or "list"
    phase = args.phase or (args.target if action in ("list", "release") else None) or st["current"]
    if action == "list":
        if not phase:
            die("pipeline complete; name a phase.")
        phase_def(load_gates(), phase)
        rows = skills.plan(me, args.root, st, phase)
        print(json.dumps(rows, indent=2) if args.json else skills.render(phase, rows))
        return
    if action == "pull":
        if not args.target:
            die("give a provider id.")
        copied, kept = skills.pull(me, args.root, st, args.target, args.why, args.user_approved)
        save_state(args.root, st)
        print("pulled %s: %s" % (args.target, ("installed " + ", ".join(copied)) if copied else "nothing new to install")
              + ("; left your own %s alone" % ", ".join(kept) if kept else ""))
        rb = load_integrations()["providers"][args.target].get("requires_binary")
        if rb and not shutil.which(rb):
            print("note: these skills drive the `%s` command, which is not installed. Tell the user to install it: %s" % (rb, "; ".join(load_integrations()["providers"][args.target].get("install", [])[-1:])))
        return
    if action in ("use", "skip"):
        if not args.target:
            die("give a slot name.")
        if not phase:
            die("pipeline complete; name a phase with --phase.")
        skills.record(me, args.root, st, phase, args.target, "used" if action == "use" else "skipped", args.provider if action == "use" else None, args.why)
        save_state(args.root, st)
        print("%s %s in %s" % ("using" if action == "use" else "skipping", args.target, phase))
        return
    if action == "release":
        if not phase:
            die("name a phase.")
        gone = skills.release(me, args.root, st, phase)
        save_state(args.root, st)
        print("released: %s" % (", ".join(gone) or "(nothing was pulled for this phase)"))


def cmd_brief(args):
    st = load_state(args.root)
    me = sys.modules[__name__]
    a, t = args.action or "show", args.target
    if a == "set":
        text = args.text
        if args.file:
            with open(args.file, encoding="utf-8") as f:
                text = f.read()
        v = brief.set_brief(me, args.root, st, text)
        save_state(args.root, st)
        print("brief saved (version %d). Now extract the requirements and any gaps, conflicts or suggestions." % v)
        return
    if a == "show":
        print(brief.summary(st, root=args.root) or "(no brief yet: paste one in the dashboard or `hyperskill.py brief set --file idea.md`)")
        return
    if a == "finding":
        sub = t
        if sub != "add":
            die("usage: brief finding add --kind gap|conflict|suggestion --text TEXT [--proposed TEXT] [--blocking|--non-blocking]")
        fid = brief.add_finding(me, args.root, st, args.kind, args.text, args.proposed, True if args.blocking else (False if args.non_blocking else None))
        save_state(args.root, st)
        print("finding %s added (%s)" % (fid, args.kind))
        return
    if a == "req":
        sub = t
        if sub == "add":
            rid = brief.add_req(me, args.root, st, args.text)
            print("requirement %s added" % rid)
        elif sub == "done":
            rid = args.rest[0] if args.rest else ""
            brief.finish_req(me, args.root, st, rid, args.evidence)
            print("requirement %s covered" % rid)
        else:
            die("usage: brief req add --text TEXT | brief req done ID --evidence TEXT")
        save_state(args.root, st)
        return
    if a == "resolve":
        brief.resolve(me, args.root, st, t, args.state, args.answer)
        save_state(args.root, st)
        print("%s %s" % (t, args.state))
        return
    if a == "list":
        for i, f in st.get("findings", {}).items():
            print("%-4s %-10s %-9s %s" % (i, f["kind"], f["state"], f["text"][:90]))
        for i, r in st.get("requirements", {}).items():
            print("%-4s requirement %-9s %s" % (i, r["state"], r["text"][:90]))


def cmd_inputs(args):
    import hs_inputs
    load_state(args.root)
    a = args.action or "list"
    try:
        if a == "add":
            if not args.target:
                die("give the path of a file to attach.")
            with open(args.target, "rb") as f:
                name = hs_inputs.add(args.root, os.path.basename(args.target), f.read())
            activity.append(args.root, "note", "Attached input file " + name)
            print("attached %s" % name)
        elif a == "remove":
            hs_inputs.remove(args.root, args.target or "")
            print("removed")
        else:
            rows = hs_inputs.listing(args.root)
            for r in rows:
                print("%-40s %8d bytes  %s" % (r["name"], r["size"], "text extracted" if r["text"] else "original only"))
            if not rows:
                print("(no attached files)")
    except (hs_inputs.InputError, OSError) as exc:
        die(str(exc))


def cmd_preview(args):
    st = load_state(args.root)
    a = args.action or "list"
    try:
        if a == "add":
            t = hs_preview.add(sys.modules[__name__], args.root, st, args.target, args.url, args.path)
            save_state(args.root, st)
            print("preview %s -> %s" % (t["name"], t.get("url") or t.get("path")))
        elif a == "remove":
            hs_preview.remove(sys.modules[__name__], st, args.target or "")
            save_state(args.root, st)
            print("removed")
        elif a == "detect":
            rows = hs_preview.detect()
            for r in rows:
                print("%-28s %s" % (r["url"], r["title"] or "(no title)"))
            if not rows:
                print("(no dev server found on the usual ports)")
        else:
            for t in hs_preview.targets(st):
                print("%-20s %s" % (t["name"], t.get("url") or t.get("path")))
            if not hs_preview.targets(st):
                print("(none yet: `preview add NAME --url http://localhost:3000` or `--path index.html`)")
    except hs_preview.PreviewError as exc:
        die(str(exc))


def cmd_repair(args):
    root = args.root
    kind, why = integrity(root)
    if kind == "missing":
        die(why)
    path = state_file(root)
    if args.accept:
        if kind == "damaged":
            die(why)
        with open(path, "rb") as f:
            data = f.read()
        st = json.loads(data.decode("utf-8"))
        st["signed"] = True
        save_state(root, st)
        activity.append(root, "note", "A person accepted state.json as it is (it had been changed outside HyperSkill commands)" if kind == "tampered" else "State re-signed by a person")
        print("accepted: state.json is signed again as it is now")
        return
    if args.restore:
        bak = path + ".bak"
        if not os.path.exists(bak):
            die("there is no earlier copy (state.json.bak) to restore.")
        with open(bak, "rb") as f:
            data = f.read()
        try:
            st = json.loads(data.decode("utf-8"))
        except ValueError:
            die("the earlier copy is damaged too.")
        st["signed"] = True
        if os.path.exists(path):
            shutil.copyfile(path, path + ".rejected")  # keep what was there, so nothing is lost by restoring
        save_state(root, st)
        activity.append(root, "note", "A person restored state.json from the last copy HyperSkill wrote")
        print("restored from state.json.bak (the file you replaced is kept as state.json.rejected)")
        return
    print("state: %s%s" % (kind, " - " + why if why else ""))
    if kind != "ok":
        print("fix: `repair --accept` (keep the file as it is now) or `repair --restore` (go back to the last copy HyperSkill wrote)")


def cmd_work(args):
    st = load_state(args.root)
    a = args.action or "list"
    ph = st["current"]
    lines = []
    say = lambda text: lines.append(str(text))  # printed after the state is saved, so a closed pipe cannot lose the change
    try:
        if a == "add":
            if not ph:
                die("the pipeline is complete.")
            t = workmod.add(st, ph, args.target, args.kind, args.paths, args.risk, args.unknown, args.depends, args.tier, args.why or "")
            activity.append(args.root, "note", "Task %s for %s: %s" % (t["id"], workmod.label(t, workmod.tiers(st)), t["title"]), task=t["id"])
            say("%s -> %s: %s\n  because: %s" % (t["id"], workmod.label(t, workmod.tiers(st)), t["title"], "; ".join(t["reasons"])))
        elif a == "plan":
            say(workmod.render_plan(st, ph))
            pol = workmod.policy(st)
            say("(up to %d at once; bias: %s; helpers %s)" % (pol["parallel"], pol["bias"], "on" if pol["helpers"] else "off: do the tasks yourself, one at a time"))
        elif a in ("start", "done", "fail", "drop"):
            tid = args.target or die("give the task id, e.g. T1")
            if a == "start":
                t = workmod.start(st, tid)
            elif a == "done":
                t = workmod.finish(st, tid, args.result)
            elif a == "fail":
                t = workmod.fail(st, tid, args.why)
            else:
                t = workmod.drop(st, tid, args.why)
            activity.append(args.root, "note", "Task %s %s" % (t["id"], t["status"] if a != "fail" else "failed -> " + (t["tier"] if t["status"] == "todo" else "needs a person")), task=t["id"])
            say("%s is %s%s" % (t["id"], t["status"], " (now %s)" % workmod.label(t, workmod.tiers(st)) if a == "fail" and t["status"] == "todo" else ""))
        elif a == "tier":
            if args.preset:
                workmod.apply_preset(st, args.root, args.preset)
                say("preset %s applied" % args.preset)
            elif args.target:
                t = workmod.set_tier(st, args.root, args.target, args.model, args.effort, args.reset)
                say("%s now uses %s, effort %s%s" % (t["label"], t["model"], t["effort"], " (this project's choice)" if t["custom"] else " (the shipped default)"))
            for t in workmod.tiers(st).values():
                say("  %-13s %-8s %-7s %s%s" % (t["label"], t["model"], t["effort"], workmod.agent_name(st, t["id"]), "  <- changed for this project" if t["custom"] else ""))
        elif a == "tune":
            r = workmod.tune(st, args.kind if args.score is not None else None, args.score, args.plus, args.value, args.reset)
            say("scores: " + ", ".join("%s %d" % (k, v) for k, v in r["kinds"].items()) + " | add-ons: " + ", ".join("%s +%d" % (k, v) for k, v in r["plus"].items()))
        elif a == "stats":
            rows, advice = workmod.stats(st)
            for r in rows:
                say("%-14s done %-3d right first time %-5s failed here %d" % (r["label"], r["done"], "-" if r["rate"] is None else "%d%%" % r["rate"], r["failed"]))
            for line in advice:
                say("note: " + line)
        elif a == "policy":
            pol = workmod.set_policy(st, {"on": True, "off": False}.get(args.helpers), args.parallel, args.bias)
            say("helpers %s, up to %d at once, bias %s" % ("on" if pol["helpers"] else "off", pol["parallel"], pol["bias"]))
        else:
            tr = workmod.tiers(st)
            for t in workmod.work(st)["tasks"]:
                say("%-4s %-8s %-30s %s%s" % (t["id"], t["status"], workmod.label(t, workmod.tiers(st))[:30], t["title"], "  -> " + t["result"] if t["result"] else ""))
            if not workmod.work(st)["tasks"]:
                say("(no tasks: `work add \"title\" --kind build --paths src/a.js`; tiers: %s)" % ", ".join(tr))
        save_state(args.root, st)
    except workmod.WorkError as exc:
        die(str(exc))
    if lines:
        print("\n".join(lines))


def cmd_catalog(args):
    me = sys.modules[__name__]
    st = load_state(args.root)
    data, items = cat.catalog()
    action = args.action or "list"
    chosen = set(cat.selected(st))
    if action == "list":
        if args.group:
            g = next((x for x in data["groups"] if x["id"] == args.group), None)
            if not g:
                die("unknown group. Valid: %s" % ", ".join(x["id"] for x in data["groups"]))
            if args.json:
                print(json.dumps([dict(i, selected=i["id"] in chosen) for i in g["items"]], indent=1))
                return
            for i in g["items"]:
                print("[%s] %-44s %-10s %s" % ("x" if i["id"] in chosen else " ", i["id"], i["phase"], i["name"]))
            return
        print("%-14s %5s %4s  %s" % ("group", "items", "picked", "title"))
        for g in data["groups"]:
            n = sum(1 for i in g["items"] if i["id"] in chosen)
            print("%-14s %5d %6d  %s" % (g["id"], len(g["items"]), n, g["title"]))
        return
    if action == "set":
        added, removed = cat.apply(me, args.root, st, set(args.ids))
        save_state(args.root, st)
        print("%d picked (%d added, %d removed)" % (len(args.ids), added, removed))
        return
    if action in ("select", "unselect"):
        ids = set(args.ids)
        if args.group:
            g = next((x for x in data["groups"] if x["id"] == args.group), None)
            if not g:
                die("unknown group.")
            pool = [i["id"] for i in g["items"] if (i.get("rec") if args.recommended else True)]
            if args.recommended and action == "select" or args.all:
                ids |= set(pool)
        new = (chosen | ids) if action == "select" else (chosen - ids)
        if action == "select":  # picking an alternative replaces the one picked before in the same exclusive set
            for i in ids:
                ex = items.get(i, {}).get("exclusive")
                if ex:
                    new -= {o for o in chosen if o != i and items.get(o, {}).get("exclusive") == ex}
        added, removed = cat.apply(me, args.root, st, new)
        save_state(args.root, st)
        print("%d picked (%d added, %d removed)" % (len(new), added, removed))
        return
    if action == "brief":
        phase = args.phase or st["current"]
        print(cat.brief(me, args.root, st, phase) or "(nothing picked for this phase)")
        return


def cmd_extras(args):
    me = sys.modules[__name__]
    st = load_state(args.root)
    action = args.action or "list"
    if action == "list":
        phase = args.phase
        rows = [(i, e) for i, e in st.get("extras", {}).items() if not phase or e["phase"] == phase]
        if args.json:
            print(json.dumps([dict(e, id=i) for i, e in rows], indent=1))
            return
        for i, e in rows:
            tag = {"done": "[x]", "waived": "[~]"}.get(e["state"], "[ ]")
            print("%s %-9s %-34s %s" % (tag, e["phase"], i, e["text"][:90]))
        if not rows:
            print("(no selected checks)")
        return
    if not args.target:
        die("give the check id.")
    cat.finish(me, args.root, st, args.target, "done" if action == "done" else "waived", args.evidence if action == "done" else args.reason)
    save_state(args.root, st)
    print("%s %s" % (args.target, "done" if action == "done" else "waived"))


def cmd_pause(args):
    load_state(args.root)
    control.set_paused(args.root, args.cmd == "pause")
    activity.append(args.root, "note", "Paused: Claude's writes and commands are refused until resume" if args.cmd == "pause" else "Resumed")
    print("paused" if args.cmd == "pause" else "resumed")


def cmd_say(args):
    load_state(args.root)
    rid = control.push(args.root, " ".join(args.text))
    if not rid:
        die("nothing queued (empty text, or 20 instructions are already waiting).")
    activity.append(args.root, "note", "Instruction queued for Claude: " + activity.redact(" ".join(args.text), 160))
    print("queued; Claude receives it on its next step")


# ---------------------------------------------------------------- integrations

def load_integrations():
    with open(INTEGRATIONS_PATH, encoding="utf-8") as f:
        return json.load(f)


DEFAULT_ON = "karpathy-skills"
PACKS_DIR = os.path.normpath(os.path.join(_HERE, "..", "packs"))
DESIGN_PACK_DIR = os.path.normpath(os.path.join(_HERE, "..", "design-pack"))
# Where bundled skills can be pulled from: core packs, the design pack's vendored packs, then the design pack's own skills
# (hs-logo, hs-design-review ...), which ship as one-skill packs so a project can pull them without installing the whole plugin.
PACK_DIRS = (PACKS_DIR, os.path.join(DESIGN_PACK_DIR, "packs"))
DESIGN_SKILLS_DIR = os.path.join(DESIGN_PACK_DIR, "skills")


def pack_source(pid):
    """(skills folder, names) for a bundled provider: a pack folder, or one of the design pack's own skills."""
    if not re.fullmatch(r"[a-z0-9-]+", pid):
        return None, []
    for d in PACK_DIRS:
        base = os.path.join(d, pid, "skills")
        if os.path.isdir(base):
            return base, sorted(n for n in os.listdir(base) if os.path.isfile(os.path.join(base, n, "SKILL.md")))
    if os.path.isfile(os.path.join(DESIGN_SKILLS_DIR, pid, "SKILL.md")):
        return DESIGN_SKILLS_DIR, [pid]
    return None, []


def pack_skills(pid):
    """Names of the skill folders a bundled pack carries (empty when the provider is not bundled)."""
    return pack_source(pid)[1]


def install_pack(root, st, pid):
    """Copy a bundled pack's skills into <project>/.claude/skills. Folders that already exist are left alone."""
    done = st["integrations"].setdefault("installed", {})
    mine = set(done.get(pid, []))
    dest = os.path.join(root, ".claude", "skills")
    copied, kept = [], []
    base, names = pack_source(pid)
    for name in names:
        target = os.path.join(dest, name)
        if os.path.exists(target) and name not in mine:
            kept.append(name)
            continue
        shutil.rmtree(target, ignore_errors=True)
        shutil.copytree(os.path.join(base, name), target, symlinks=False)
        copied.append(name)
    if copied:
        done[pid] = sorted(mine | set(copied))
    return copied, kept


def uninstall_pack(root, st, pid):
    """Remove only the folders this tool installed for the pack."""
    removed = []
    for name in st["integrations"].get("installed", {}).pop(pid, []):
        target = os.path.join(root, ".claude", "skills", name)
        if os.path.isdir(target):
            shutil.rmtree(target)
            removed.append(name)
    return removed


def skill_roots(root):
    home = os.path.expanduser("~")
    return [os.path.join(home, ".claude", "skills"), os.path.join(root, ".claude", "skills"),
            os.path.join(home, ".agents", "skills"), os.path.join(root, ".agents", "skills")]


def installed_skill_names(root):
    """Directory names and frontmatter names of every skill we can see on disk."""
    names = set()
    dirs = []
    for r in skill_roots(root):
        dirs += glob.glob(os.path.join(r, "*", "SKILL.md"))
    home = os.path.expanduser("~")
    dirs += glob.glob(os.path.join(home, ".claude", "plugins", "**", "skills", "*", "SKILL.md"), recursive=True)
    dirs += glob.glob(os.path.join(root, ".claude", "plugins", "**", "skills", "*", "SKILL.md"), recursive=True)
    for path in dirs:
        names.add(os.path.basename(os.path.dirname(path)))
        try:
            with open(path, encoding="utf-8") as f:
                m = re.search(r"^name:\s*(.+)$", f.read(2000), re.M)
            if m:
                names.add(m.group(1).strip().strip("\"'"))
        except OSError:
            pass
    return names


def provider_state(pid, prov, st, names):
    """Return (installed, allowed, reason)."""
    det = prov.get("detect", {})
    if prov.get("builtin") or st["integrations"].get("installed", {}).get(pid):
        installed = True
    else:
        installed = any(n in names for n in det.get("skills", [])) or \
            any(shutil.which(b) for b in det.get("binaries", []))
    if prov.get("requires_binary") and not shutil.which(prov["requires_binary"]):
        installed = False  # the skills alone do nothing: they drive a command-line tool that has to be on this computer
    enabled = pid in st["integrations"]["enabled"]
    disabled = pid in st["integrations"]["disabled"]
    policy = prov.get("policy", "unreviewed")
    if disabled:
        return installed, False, "disabled for this project"
    if prov.get("noncommercial") and st["commercial"]:
        return installed, False, "licence %s forbids commercial use (project is commercial)" % prov.get("license")
    if policy in ("reference-only", "unreviewed"):
        return installed, False, policy
    if policy == "opt-in" and not enabled:
        return installed, False, "opt-in: run `integrations enable %s` after reading its risks" % pid
    return installed, True, "ok"


def resolve_slot(slot, st, names, reg):
    sd = reg["slots"].get(slot)
    if sd is None:
        die("unknown slot '%s'. Valid: %s" % (slot, ", ".join(sorted(reg["slots"]))))
    rows, use, suggest = [], None, []
    for pid in sd["providers"]:
        prov = reg["providers"][pid]
        inst, ok, why = provider_state(pid, prov, st, names)
        rows.append({"id": pid, "installed": inst, "allowed": ok, "why": why})
        if inst and ok and use is None:
            use = pid
        if ok and not inst and not prov.get("builtin"):
            how = ["hyperskill.py integrations enable %s   (bundled pack, no download)" % pid] if pack_skills(pid) else prov.get("install", [])
            suggest.append({"id": pid, "install": how, "license": prov.get("license"),
                            "risks": prov.get("risks", [])})
    return {"slot": slot, "use": use, "providers": rows, "suggest_install": suggest, "fallback": sd["fallback"]}


def cmd_integrations(args):
    reg = load_integrations()
    st = load_state(args.root)
    names = installed_skill_names(args.root)
    action = args.action or "list"
    if action in ("enable", "disable"):
        targets = list(reg["providers"]) if args.all else [args.target]
        if args.all:
            targets = [t for t in targets if pack_skills(t) and (reg["providers"][t].get("policy") == "recommended" or args.include_opt_in)
                       and not (reg["providers"][t].get("noncommercial") and st["commercial"])]
        elif not args.target or args.target not in reg["providers"]:
            die("give a provider id (or --all). Valid: %s" % ", ".join(reg["providers"]))
        lst_in, lst_out = ("enabled", "disabled") if action == "enable" else ("disabled", "enabled")
        for t in targets:
            if t not in st["integrations"][lst_in]:
                st["integrations"][lst_in].append(t)
            if t in st["integrations"][lst_out]:
                st["integrations"][lst_out].remove(t)
            if action == "enable":
                copied, kept = install_pack(args.root, st, t)
                note = "installed %d skill%s into .claude/skills" % (len(copied), "" if len(copied) == 1 else "s") if copied else ""
                if kept:
                    note += ("; " if note else "") + "left your own %s alone" % ", ".join(kept)
            else:
                removed = uninstall_pack(args.root, st, t)
                note = "removed %d skill folder%s" % (len(removed), "" if len(removed) == 1 else "s") if removed else ""
            activity.append(args.root, "config", "%sd %s%s" % (action, t, " (" + note + ")" if note else ""))
            print("%sd %s%s" % (action, t, "  - " + note if note else ""))
        save_state(args.root, st)
        return
    if action == "resolve":
        if not args.target:
            die("give a slot name.")
        out = resolve_slot(args.target, st, names, reg)
        if args.json:
            print(json.dumps(out, indent=2))
        else:
            print_resolution(out)
        return
    if action == "phase":
        phases = load_gates()
        pid = args.target or st["current"]
        if not pid:
            die("pipeline complete; name a phase.")
        ph = phase_def(phases, pid)
        outs = [resolve_slot(s, st, names, reg) for s in ph.get("slots", [])]
        if args.json:
            print(json.dumps(outs, indent=2))
        else:
            print("phase %s slots:" % ph["id"])
            for o in outs:
                print_resolution(o, short=True)
        return
    # list
    rows = []
    for pid, prov in reg["providers"].items():
        inst, ok, why = provider_state(pid, prov, st, names)
        rows.append({"id": pid, "kind": prov.get("kind"), "license": prov.get("license"),
                     "policy": prov.get("policy"), "installed": inst, "allowed": ok, "why": why,
                     "bundled": bool(pack_skills(pid)), "skills": pack_skills(pid)})
    if args.json:
        print(json.dumps(rows, indent=2))
        return
    print("%-26s %-14s %-12s %-9s %-7s %s" % ("id", "kind", "policy", "installed", "allowed", "note"))
    for r in rows:
        print("%-26s %-14s %-12s %-9s %-7s %s" % (r["id"], r["kind"], r["policy"], "yes" if r["installed"] else "no",
                                                  "yes" if r["allowed"] else "no", "" if r["allowed"] else r["why"]))


def print_resolution(o, short=False):
    head = "%-22s -> %s" % (o["slot"], o["use"] or "fallback: " + o["fallback"])
    print(head)
    if short:
        for s in o["suggest_install"]:
            print("    could install %s (%s): %s" % (s["id"], s["license"], s["install"][0] if s["install"] else "see docs"))
        return
    for r in o["providers"]:
        print("    %-26s installed=%-5s allowed=%-5s %s" % (r["id"], r["installed"], r["allowed"], r["why"]))
    for s in o["suggest_install"]:
        print("    could install %s (%s): %s" % (s["id"], s["license"], "; ".join(s["install"]) or "see docs"))
        for risk in s["risks"]:
            print("       risk: " + risk)
    print("    fallback: " + o["fallback"])


def build_parser():
    ap = argparse.ArgumentParser(description="HyperSkill state and gate tracker")
    ap.add_argument("--root", default=os.getcwd())
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init")
    p.add_argument("--name")
    p.add_argument("--force", action="store_true")
    p.add_argument("--no-karpathy", dest="no_karpathy", action="store_true", help="do not switch on the bundled Karpathy coding guidelines")
    p.add_argument("--noncommercial", action="store_true", help="project is not commercial (unlocks noncommercial-licence tools)")
    p.add_argument("--tenancy", choices=TENANCIES, help="who owns data: organization (default), user, or none")
    p.add_argument("--unavailable", help="comma list of what this environment lacks: host,provider,device,human")
    p.add_argument("--adopt", action="store_true", help="the project already exists: read it, write docs/adopt/, and add the adopt-only checks")
    p.set_defaults(fn=cmd_init)

    p = sub.add_parser("adopt", help="start from an existing project: read it, write an inventory and a restructure plan, add the adopt-only checks")
    p.add_argument("what", nargs="?", choices=("scan", "plan", "status"), help="scan (default): read the project; plan: create the restructure plan skeleton; status: the adopt-only checks")
    p.set_defaults(fn=cmd_adopt)

    p = sub.add_parser("e2e", help="end-to-end tests with Playwright: init a starter, run the suite and record the result for the ship gate")
    p.add_argument("what", nargs="?", choices=("init", "run", "status"))
    p.add_argument("--grep", help="run only tests whose title matches")
    p.set_defaults(fn=cmd_e2e)

    p = sub.add_parser("config", help="show or change tenancy and what this environment lacks")
    p.add_argument("--tenancy", choices=TENANCIES)
    p.add_argument("--unavailable", help="comma list: host,provider,device,human (or 'none')")
    p.add_argument("--autolive", choices=("on", "off"), help="start the dashboard automatically when a session opens")
    p.set_defaults(fn=cmd_config)

    p = sub.add_parser("status")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_status)

    p = sub.add_parser("gate")
    p.add_argument("phase")
    p.add_argument("--pass", dest="pass_ids")
    p.add_argument("--evidence")
    p.add_argument("--waive", dest="waive_ids")
    p.add_argument("--reason")
    p.add_argument("--run", dest="run_id")
    p.add_argument("--cmd")
    p.add_argument("--timeout", type=int, default=600)
    p.add_argument("--confirm", dest="confirm_id", help="record the user's own confirmation of a check (dashboard only: needs its key)")
    p.add_argument("--waive-unavailable", dest="waive_unavailable", action="store_true",
                   help="waive every open item that needs something marked unavailable (recorded with the reason)")
    p.set_defaults(fn=cmd_gate)

    p = sub.add_parser("advance")
    p.set_defaults(fn=cmd_advance)

    p = sub.add_parser("skip")
    p.add_argument("phase")
    p.add_argument("--reason")
    p.set_defaults(fn=cmd_skip)

    p = sub.add_parser("optin", help="add an optional phase (scale) to the run, with the reason it is needed now")
    p.add_argument("phase")
    p.add_argument("--reason")
    p.set_defaults(fn=cmd_optin)

    p = sub.add_parser("decide")
    p.add_argument("--title", required=True)
    p.add_argument("--choice", required=True)
    p.add_argument("--why", required=True)
    p.add_argument("--phase")
    p.set_defaults(fn=cmd_decide)

    p = sub.add_parser("log")
    p.add_argument("text")
    p.set_defaults(fn=cmd_log)

    p = sub.add_parser("event", help="tell the live view what is happening right now")
    p.add_argument("text")
    p.add_argument("--kind", choices=KINDS, default="building")
    p.set_defaults(fn=cmd_event)

    p = sub.add_parser("brief", help="the pasted idea, what was found in it, and the user's answers")
    p.add_argument("action", nargs="?", choices=["show", "set", "finding", "req", "resolve", "list"])
    p.add_argument("target", nargs="?")
    p.add_argument("rest", nargs="*")
    p.add_argument("--text")
    p.add_argument("--file")
    p.add_argument("--kind", choices=list(brief.KINDS))
    p.add_argument("--proposed", default="")
    p.add_argument("--blocking", action="store_true")
    p.add_argument("--non-blocking", dest="non_blocking", action="store_true")
    p.add_argument("--evidence")
    p.add_argument("--state", choices=["accepted", "rejected", "answered"])
    p.add_argument("--answer", default="")
    p.set_defaults(fn=cmd_brief)

    p = sub.add_parser("inputs", help="files attached as project input (requirements, specs, notes)")
    p.add_argument("action", nargs="?", choices=["list", "add", "remove"])
    p.add_argument("target", nargs="?")
    p.set_defaults(fn=cmd_inputs)

    p = sub.add_parser("repair", help="check that the project's state is intact; accept an outside change or restore the last good copy")
    p.add_argument("--accept", action="store_true", help="keep state.json as it is and sign it again")
    p.add_argument("--restore", action="store_true", help="go back to state.json.bak, the last copy HyperSkill wrote")
    p.set_defaults(fn=cmd_repair)

    p = sub.add_parser("work", help="split a phase's work into tasks for helper agents: who does what, at which model and effort, what runs together")
    p.add_argument("action", nargs="?", choices=("add", "plan", "start", "done", "fail", "drop", "list", "policy", "tune", "stats", "tier"))
    p.add_argument("target", nargs="?", help="a title (add) or a task id")
    p.add_argument("--kind", choices=workmod.KINDS, default="build")
    p.add_argument("--paths", default="", help="comma-separated project paths this task may change")
    p.add_argument("--risk", choices=workmod.RISKS, default="none")
    p.add_argument("--unknown", action="store_true", help="the cause or the requirement is not clear yet")
    p.add_argument("--depends", default="", help="comma-separated task ids that must finish first")
    p.add_argument("--tier", help="override the suggested tier (needs --why)")
    p.add_argument("--why", default="")
    p.add_argument("--result", default="")
    p.add_argument("--model", help="tier: fable, opus, sonnet, haiku or a full model id")
    p.add_argument("--effort", choices=("low", "medium", "high", "xhigh", "max"), help="tier: effort level")
    p.add_argument("--preset", help="tier: balanced, economy (low cost) or quality")
    p.add_argument("--score", type=int, help="tune: the kind's starting score, 0 to 6 (uses --kind)")
    p.add_argument("--plus", help="tune: an add-on to change (files_4_or_more, risk, unknown)")
    p.add_argument("--value", type=int)
    p.add_argument("--reset", action="store_true", help="tune: back to the shipped scores")
    p.add_argument("--helpers", choices=("on", "off"))
    p.add_argument("--parallel", type=int)
    p.add_argument("--bias", choices=workmod.BIAS)
    p.set_defaults(fn=cmd_work)

    p = sub.add_parser("preview", help="what is being built, shown live in the dashboard")
    p.add_argument("action", nargs="?", choices=["list", "add", "remove", "detect"])
    p.add_argument("target", nargs="?", help="add|remove: the preview's name")
    p.add_argument("--url", help="a dev server on this computer, e.g. http://localhost:3000")
    p.add_argument("--path", help="a built page or SKILL.md inside the project")
    p.set_defaults(fn=cmd_preview)

    p = sub.add_parser("catalog", help="what you can pick from (styles, skills, checks, add-ons ...) and what you picked")
    p.add_argument("action", nargs="?", choices=["list", "select", "unselect", "set", "brief"])
    p.add_argument("ids", nargs="*", help="select|unselect: item ids such as concepts/rate-limiting")
    p.add_argument("--group")
    p.add_argument("--all", action="store_true", help="with --group: every item of the group")
    p.add_argument("--recommended", action="store_true", help="with --group: the recommended items of the group")
    p.add_argument("--phase")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_catalog)

    p = sub.add_parser("extras", help="the checks that came from your selection")
    p.add_argument("action", nargs="?", choices=["list", "done", "waive"])
    p.add_argument("target", nargs="?")
    p.add_argument("--phase")
    p.add_argument("--evidence")
    p.add_argument("--reason")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_extras)

    p = sub.add_parser("skills", help="which skill each phase should use, when and why; pull one, record the decision")
    p.add_argument("action", nargs="?", choices=["list", "pull", "use", "skip", "release"])
    p.add_argument("target", nargs="?", help="pull: provider id; use|skip: slot; list|release: phase")
    p.add_argument("--phase", help="phase (default: the current one)")
    p.add_argument("--why")
    p.add_argument("--provider", help="use: which provider you are using for the slot")
    p.add_argument("--user-approved", dest="user_approved", action="store_true", help="pull: the user said yes to this opt-in skill")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_skills)

    for name in ("pause", "resume"):
        p = sub.add_parser(name, help="stop / allow Claude's file writes and commands")
        p.set_defaults(fn=cmd_pause)
    p = sub.add_parser("say", help="queue an instruction for Claude")
    p.add_argument("text", nargs="+")
    p.set_defaults(fn=cmd_say)

    p = sub.add_parser("live", help="open the live dashboard (127.0.0.1 only; it can also control the flow)")
    p.add_argument("--read-only", dest="read_only", action="store_true", help="no buttons: show only")
    p.add_argument("--allow-run", dest="allow_run", action="store_true", help="let the dashboard's chat box start Claude on this project (off unless you ask)")
    p.add_argument("--stop", action="store_true", help="stop this project's running live view")
    p.add_argument("--open", action="store_true", help="open the dashboard in your browser, signed in (starts it if needed)")
    p.add_argument("--ensure", action="store_true", help="start it in the background if it is not running; print its address")
    p.add_argument("--idle-hours", dest="idle_hours", type=float, default=0, help="stop by itself after this long with no page open (0 = never)")
    p.add_argument("--port", type=int, default=4777)
    p.add_argument("--no-open", action="store_true", help="do not try to open a browser")
    p.set_defaults(fn=cmd_live)

    p = sub.add_parser("integrations")
    p.add_argument("--all", action="store_true", help="enable|disable: every bundled recommended provider")
    p.add_argument("--include-opt-in", dest="include_opt_in", action="store_true", help="with --all: also the bundled opt-in providers")
    p.add_argument("action", nargs="?", choices=["list", "resolve", "phase", "enable", "disable"])
    p.add_argument("target", nargs="?")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_integrations)
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.fn is cmd_live:  # the dashboard runs for hours and calls the tracker itself: it must not hold the lock
        return args.fn(args)
    with state_lock(args.root):
        args.fn(args)


if __name__ == "__main__":
    main()
