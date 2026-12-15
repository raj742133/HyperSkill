"""Test helper: the dashboard now answers only a signed-in browser, so every test client sends the session cookie of the server it talks to.

Importing this module patches `hs_live.make_server` to remember each server's cookie, and `http.client.HTTPConnection.request` to attach
it. A test that wants to be anonymous passes the header `X-Anonymous: 1` (it is removed before sending).
"""
import http.client
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import hs_live  # noqa: E402

COOKIES = {}
_make = hs_live.make_server
_request = http.client.HTTPConnection.request


def make_server(*a, **kw):
    srv, port = _make(*a, **kw)
    COOKIES[port] = "%s=%s" % (hs_live.COOKIE % port, srv.session)
    return srv, port


def request(self, method, url, body=None, headers=None, **kw):
    headers = dict(headers or {})
    if headers.pop("X-Anonymous", None) is None and self.port in COOKIES and "Cookie" not in headers:
        headers["Cookie"] = COOKIES[self.port]
    return _request(self, method, url, body=body, headers=headers, **kw)


if hs_live.make_server is _make:
    hs_live.make_server = make_server
    http.client.HTTPConnection.request = request


def confirm_items(root, phase=None):
    """Play the person: confirm every item that needs the user's own word, the way the dashboard's Confirm button does (with its key)."""
    import json
    import subprocess
    key_path = os.path.join(root, ".hyperskill", "live.key")
    had = os.path.exists(key_path)
    if not had:
        with open(key_path, "w", encoding="utf-8") as f:
            f.write("test-confirm-key")
    with open(key_path, encoding="utf-8") as f:
        key = f.read().strip()
    tracker = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "hyperskill.py")
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills", "hyperskill", "gates.json"), encoding="utf-8") as f:
        phases = json.load(f)["phases"]
    for ph in phases:
        if phase and ph["id"] != phase:
            continue
        for it in ph["gate"]:
            if it.get("confirm"):
                subprocess.run([sys.executable, tracker, "--root", root, "gate", ph["id"], "--confirm", it["id"]], check=True, capture_output=True,
                               env=dict(os.environ, HYPERSKILL_CONFIRM_KEY=key))
    if not had:
        os.remove(key_path)


FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def seed_docs(root):
    """The files that tests cite as evidence, so a pass really can point at something that exists.
    docs/research.md is a filled-in research file, because the research gate reads its sections."""
    for rel in ("docs/evidence.md", "docs/security/audit.md", "docs/system-design.md", "docs/launch.md", "docs/interviews/2026-12-14-owner-a.md"):
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("test evidence\n")
    with open(os.path.join(FIXTURES, "research.md"), encoding="utf-8") as src, open(os.path.join(root, "docs", "research.md"), "w", encoding="utf-8") as f:
        f.write(src.read())


def decide_core(root, phase):
    """Record a decision on every core skill of a phase, as the conductor must before `advance` lets the phase end."""
    import json
    import subprocess
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(base, "skills", "hyperskill", "orchestration.json"), encoding="utf-8") as f:
        rows = json.load(f)["phases"].get(phase, [])
    for r in rows:
        if r["need"] == "core":
            subprocess.run([sys.executable, os.path.join(base, "scripts", "hyperskill.py"), "--root", root, "skills", "skip", r["slot"],
                            "--phase", phase, "--why", "test: not needed here"], check=True, capture_output=True)


def research_ready(root):
    """Seed the files, then do what the research gate wants besides them: a recorded go decision and a decision on the core skill.
    Use it in tests that are about something else and only need the research phase to be passable."""
    import subprocess
    seed_docs(root)
    tracker = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "hyperskill.py")
    for argv in (("decide", "--title", "Build it", "--choice", "go", "--why", "test", "--phase", "research"),
                 ("skills", "use", "deep-research", "--phase", "research", "--why", "test: hs-researcher fallback")):
        subprocess.run([sys.executable, tracker, "--root", root, *argv], check=True, capture_output=True)


def write_state(root, st):
    """Save a hand-built state the way the tracker would (signed), for tests that need a state no command can reach."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
    import hyperskill as core
    core.save_state(root, st)
