"""The design pack: HyperSkill's design skills live in design-pack/ as their own plugin, and the design phase calls it before the build."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)
import hyperskill as core  # noqa: E402

TRACKER = os.path.join(SCRIPTS, "hyperskill.py")
DESIGN_PACKS = ("impeccable", "taste-skill", "emil-skills", "hallmark", "better-icons")
DESIGN_SKILLS = ("hs-design-review", "hs-brand-board", "hs-logo", "hs-responsive", "hs-a11y-review", "hs-design-system")


def tracker(root, *args):
    return subprocess.run([sys.executable, TRACKER, "--root", root, *args], capture_output=True, text=True)


def load(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return json.load(f)


class Layout(unittest.TestCase):
    def test_the_design_items_were_moved_not_copied(self):
        for pid in DESIGN_PACKS:
            self.assertTrue(os.path.isdir(os.path.join(ROOT, "design-pack", "packs", pid)), pid)
            self.assertFalse(os.path.exists(os.path.join(ROOT, "packs", pid)), pid)
        for name in DESIGN_SKILLS:
            self.assertTrue(os.path.isfile(os.path.join(ROOT, "design-pack", "skills", name, "SKILL.md")), name)
            self.assertFalse(os.path.exists(os.path.join(ROOT, "skills", name)), name)

    def test_ui_ux_pro_max_is_gone_from_hyperskill_and_the_design_pack(self):
        for where in (("packs",), ("design-pack", "packs")):
            self.assertFalse(os.path.exists(os.path.join(ROOT, *where, "ui-ux-pro-max")), where)
            self.assertNotIn("ui-ux-pro-max", load(*where, "manifest.json")["packs"])
        integ = load("skills", "hyperskill", "integrations.json")
        self.assertNotIn("ui-ux-pro-max", integ["providers"])
        self.assertNotIn("design-system-generation", integ["slots"])
        for slot in integ["slots"].values():
            self.assertNotIn("ui-ux-pro-max", slot["providers"])
        for ph in load("skills", "hyperskill", "gates.json")["phases"]:
            self.assertNotIn("design-system-generation", ph.get("slots", []), ph["id"])
        groups = [g["id"] for g in load("skills", "hyperskill", "catalog.json")["groups"]]
        self.assertFalse([g for g in groups if g.startswith("uu-")], groups)

    def test_the_pack_is_its_own_plugin_in_the_same_marketplace(self):
        self.assertEqual(load("design-pack", ".claude-plugin", "plugin.json")["name"], "hyperskill-design")
        plugins = {p["name"]: p["source"] for p in load(".claude-plugin", "marketplace.json")["plugins"]}
        self.assertEqual(plugins, {"hyperskill": "./", "hyperskill-design": "./design-pack"})
        with open(os.path.join(ROOT, "design-pack", "skills", "hyperskill-design", "SKILL.md"), encoding="utf-8") as f:
            router = f.read()
        self.assertTrue(router.startswith("---\nname: hyperskill-design\n"))
        for name in DESIGN_PACKS + DESIGN_SKILLS:
            self.assertIn(name, router, "the router names every skill in the pack")

    def test_the_tracker_can_pull_every_design_item_from_the_pack(self):
        for pid in DESIGN_PACKS:
            self.assertTrue(core.pack_skills(pid), pid)
        for name in DESIGN_SKILLS:
            self.assertEqual(core.pack_skills(name), [name])
        self.assertEqual(core.pack_skills("../skills"), [])


class DesignPhase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name
        tracker(self.p, "init", "--name", "demo", "--no-karpathy")

    def tearDown(self):
        self.tmp.cleanup()

    def test_design_sits_after_plan_and_before_any_build(self):
        ids = [p["id"] for p in core.load_gates()]
        self.assertEqual(ids[ids.index("plan") + 1], "design")
        self.assertLess(ids.index("design"), ids.index("foundation"))
        design = next(p for p in core.load_gates() if p["id"] == "design")
        self.assertEqual(design["skill"], "hs-design")
        self.assertIn("design-pack", design["slots"])
        self.assertTrue(next(i for i in design["gate"] if i["id"] == "design-approved").get("confirm"))
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "skills", "hs-design", "SKILL.md")))
        self.assertIn("design", load("skills", "hyperskill", "orchestration.json")["phases"])
        self.assertIn("design", load("skills", "hyperskill", "models.json")["phases"])

    def test_without_the_pack_the_slot_falls_back_and_offers_it(self):
        out = json.loads(tracker(self.p, "integrations", "resolve", "design-pack", "--json").stdout)
        self.assertIsNone(out["use"])
        self.assertIn("hs-design", out["fallback"])

    def test_with_the_pack_installed_the_slot_calls_it(self):
        d = os.path.join(self.p, ".claude", "skills", "hyperskill-design")
        os.makedirs(d)
        with open(os.path.join(d, "SKILL.md"), "w", encoding="utf-8") as f:
            f.write("---\nname: hyperskill-design\ndescription: x\n---\n")
        out = json.loads(tracker(self.p, "integrations", "resolve", "design-pack", "--json").stdout)
        self.assertEqual(out["use"], "hyperskill-design")

    def test_a_design_skill_can_be_pulled_without_the_whole_plugin(self):
        r = tracker(self.p, "integrations", "enable", "hs-a11y-review")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.isfile(os.path.join(self.p, ".claude", "skills", "hs-a11y-review", "scripts", "contrast.py")))
        out = json.loads(tracker(self.p, "integrations", "resolve", "a11y-audit", "--json").stdout)
        self.assertIn(out["use"], ("impeccable", "chrome-devtools-agents", "hs-a11y-review"))
        tracker(self.p, "integrations", "disable", "hs-a11y-review")
        self.assertFalse(os.path.exists(os.path.join(self.p, ".claude", "skills", "hs-a11y-review")))


class OlderProjects(unittest.TestCase):
    """A project started before the design phase existed keeps working."""

    def make(self, current):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        tracker(tmp.name, "init", "--name", "old", "--no-karpathy")
        st = core.load_state(tmp.name)
        st["phases"].pop("design")
        for pid in ("research", "plan", "foundation"):
            if pid == current:
                break
            st["phases"][pid]["status"] = "done"
        st["phases"]["research"]["status"] = "done" if current != "research" else "active"
        st["phases"][current]["status"] = "active"
        st["current"] = current
        core.save_state(tmp.name, st)
        return tmp.name

    def test_a_project_still_planning_gets_the_design_phase_next(self):
        p = self.make("plan")
        self.assertEqual(tracker(p, "status").returncode, 0)
        self.assertEqual(core.load_state(p)["phases"]["design"]["status"], "pending")

    def test_a_project_already_building_has_it_skipped_with_a_reason(self):
        p = self.make("foundation")
        r = tracker(p, "status")
        self.assertEqual(r.returncode, 0, r.stderr)
        ps = core.load_state(p)["phases"]["design"]
        self.assertEqual(ps["status"], "skipped")
        self.assertIn("added to HyperSkill after", ps["reason"])


if __name__ == "__main__":
    unittest.main()
