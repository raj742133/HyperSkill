"""The research phase: what the gate reads in docs/research.md, and the holes found when it was run end to end on a sample idea."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from _auth import FIXTURES, confirm_items  # noqa: E402
import hs_research  # noqa: E402

TRACKER = os.path.join(ROOT, "scripts", "hyperskill.py")
TEMPLATE = os.path.join(ROOT, "skills", "hs-research", "references", "research-template.md")
EMPTY_HOME = tempfile.mkdtemp()


def run(root, *args, env=None):
    return subprocess.run([sys.executable, TRACKER, "--root", root, *args], capture_output=True, text=True,
                          env=dict(os.environ, HOME=EMPTY_HOME, **(env or {})))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = self.tmp.name
        self.assertEqual(run(self.p, "init", "--name", "demo", "--tenancy", "user", "--no-karpathy").returncode, 0)
        os.makedirs(os.path.join(self.p, "docs"), exist_ok=True)

    def write(self, text):
        with open(os.path.join(self.p, "docs", "research.md"), "w", encoding="utf-8") as f:
            f.write(text)

    def fixture(self):
        with open(os.path.join(FIXTURES, "research.md"), encoding="utf-8") as f:
            return f.read()

    def state(self):
        with open(os.path.join(self.p, ".hyperskill", "state.json"), encoding="utf-8") as f:
            return json.load(f)

    def pass_(self, item, evidence="see docs/research.md, the section for this check"):
        return run(self.p, "gate", "research", "--pass", item, "--evidence", evidence)


class ContentTests(Base):
    def test_an_empty_or_template_only_file_passes_nothing(self):
        self.write("")
        r = self.pass_("problem-statement")
        self.assertNotEqual(r.returncode, 0)
        shutil.copy(TEMPLATE, os.path.join(self.p, "docs", "research.md"))
        for item in ("problem-statement", "alternatives-mapped", "user-evidence", "risks-listed"):
            r = self.pass_(item)
            self.assertNotEqual(r.returncode, 0, item)
            self.assertIn("cannot pass yet", r.stderr)
        self.assertEqual(self.state()["phases"]["research"]["gate"], {})

    def test_running_a_command_does_not_get_round_the_file_check(self):
        shutil.copy(TEMPLATE, os.path.join(self.p, "docs", "research.md"))
        r = run(self.p, "gate", "research", "--run", "problem-statement", "--cmd", "test -s docs/research.md")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Problem and user", r.stderr)

    def test_a_filled_file_passes_each_check(self):
        self.write(self.fixture())
        os.makedirs(os.path.join(self.p, "docs", "interviews"))
        with open(os.path.join(self.p, "docs", "interviews", "2026-12-14-owner-a.md"), "w", encoding="utf-8") as f:
            f.write("Owner A: the kennel stressed her dog.\n")
        for item in ("problem-statement", "alternatives-mapped", "user-evidence", "risks-listed"):
            r = self.pass_(item)
            self.assertEqual(r.returncode, 0, item + r.stderr)

    def test_alternatives_need_three_rows_and_a_link_for_each_real_product(self):
        text = self.fixture().replace("| Rover | US/UK owners | per visit | big supply | not in India | https://www.rover.com |\n", "")
        self.write(text)
        self.assertIn("2 rows", self.pass_("alternatives-mapped").stderr)
        self.write(self.fixture().replace("https://www.rover.com", "their site"))
        r = self.pass_("alternatives-mapped")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no source link: Rover", r.stderr)

    def test_demand_evidence_needs_a_link_or_a_real_interview_note(self):
        text = self.fixture().replace("https://example.com/forum/thread-1", "a forum thread")
        self.write(text)
        r = self.pass_("user-evidence")
        self.assertNotEqual(r.returncode, 0, "the interview note it cites does not exist yet")
        os.makedirs(os.path.join(self.p, "docs", "interviews"))
        open(os.path.join(self.p, "docs", "interviews", "2026-12-14-owner-a.md"), "w").close()
        self.assertNotEqual(self.pass_("user-evidence").returncode, 0, "an empty note is not an interview")
        with open(os.path.join(self.p, "docs", "interviews", "2026-12-14-owner-a.md"), "w", encoding="utf-8") as f:
            f.write("notes\n")
        self.assertEqual(self.pass_("user-evidence").returncode, 0)

    def test_each_risk_needs_a_cheapest_test(self):
        self.write(self.fixture().replace("| Post in two college groups |", "| |"))
        r = self.pass_("risks-listed")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no cheapest test: Sitters can be found in each area", r.stderr)

    def test_go_no_go_needs_the_critique_a_verdict_a_decision_and_the_users_confirm(self):
        no_critique = self.fixture().split("## 7. Critique")[0] + "## 8. Recommendation\n- **Go** for a small test.\n"
        self.write(no_critique)
        confirm_items(self.p, "research")
        r = self.pass_("go-no-go")
        self.assertIn("Critique", r.stderr)
        self.assertIn("no decision is recorded", r.stderr)
        self.write(self.fixture())
        run(self.p, "decide", "--title", "Build petsit", "--choice", "go", "--why", "small test first", "--phase", "research")
        self.assertEqual(self.pass_("go-no-go").returncode, 0)

    def test_the_checker_finds_sections_by_their_words_not_their_numbers(self):
        text = self.fixture().replace("## 3. Alternatives", "## Competitors and alternatives")
        self.write(text)
        self.assertEqual(hs_research.problems(self.p, "alternatives-mapped"), [])
        self.assertEqual(hs_research.problems(self.p, "not-a-research-check"), [])


class AdvanceTests(Base):
    def ready(self):
        self.write(self.fixture())
        os.makedirs(os.path.join(self.p, "docs", "interviews"))
        with open(os.path.join(self.p, "docs", "interviews", "2026-12-14-owner-a.md"), "w", encoding="utf-8") as f:
            f.write("notes\n")
        run(self.p, "decide", "--title", "Build petsit", "--choice", "go", "--why", "small test first", "--phase", "research")
        confirm_items(self.p, "research")
        for item in ("problem-statement", "alternatives-mapped", "user-evidence", "risks-listed", "go-no-go"):
            self.assertEqual(self.pass_(item).returncode, 0, item)

    def test_an_undecided_core_skill_stops_the_phase(self):
        self.ready()
        r = run(self.p, "advance")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("deep-research", r.stderr)
        self.assertEqual(self.state()["current"], "research")
        run(self.p, "skills", "use", "deep-research", "--why", "hs-researcher fallback, one at a time")
        self.assertEqual(run(self.p, "advance").returncode, 0)
        self.assertEqual(self.state()["current"], "plan")

    def test_a_check_that_passed_must_still_hold_when_the_phase_ends(self):
        self.ready()
        run(self.p, "skills", "use", "deep-research", "--why", "hs-researcher fallback")
        self.write(self.fixture().replace("| Post in two college groups |", "| |"))
        r = run(self.p, "advance")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no longer backs", r.stderr)
        self.assertIn("risks-listed", r.stderr)
        self.assertEqual(self.state()["current"], "research")


class SecretsAreIgnoredTests(Base):
    def test_the_signing_key_and_local_files_are_ignored_by_git(self):
        if not shutil.which("git"):
            self.skipTest("git not installed")
        subprocess.run(["git", "init", "-q", self.p], check=True)
        with open(os.path.join(self.p, ".hyperskill", "live.key"), "w") as f:
            f.write("k")
        for name in ("secret.key", "live.key", "state.sig", "state.json.bak", "state.lock", "activity.jsonl"):
            r = subprocess.run(["git", "-C", self.p, "check-ignore", "-q", os.path.join(".hyperskill", name)])
            self.assertEqual(r.returncode, 0, name + " would be committed")
        r = subprocess.run(["git", "-C", self.p, "check-ignore", "-q", os.path.join(".hyperskill", "state.json")])
        self.assertNotEqual(r.returncode, 0, "state.json stays committable so a new session can resume")

    def test_an_older_ignore_file_gets_the_missing_lines(self):
        gi = os.path.join(self.p, ".hyperskill", ".gitignore")
        with open(gi, "w", encoding="utf-8") as f:
            f.write("# old\nactivity.jsonl\nactivity.1.jsonl\n")
        run(self.p, "log", "anything")
        with open(gi, encoding="utf-8") as f:
            lines = [ln.strip() for ln in f]
        self.assertIn("secret.key", lines)
        self.assertEqual(lines.count("activity.jsonl"), 1)


class DashboardWaiveTests(Base):
    def test_the_dashboard_passes_its_key_so_the_person_can_waive_their_own_call(self):
        import hs_live
        with open(hs_live.key_file(self.p), "w", encoding="utf-8") as f:
            f.write("dash-key")
        out = hs_live.perform(self.p, "waive", {"phase": "research", "item": "go-no-go", "reason": "decided offline with my cofounder"})
        self.assertTrue(out["ok"], out)
        self.assertEqual(self.state()["phases"]["research"]["gate"]["go-no-go"]["state"], "waived")


if __name__ == "__main__":
    unittest.main()
