import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _auth import confirm_items, decide_core, research_ready, seed_docs, write_state  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "hyperskill.py")
GATES = os.path.join(ROOT, "skills", "hyperskill", "gates.json")


def run(project, *args):
    return subprocess.run([sys.executable, SCRIPT, "--root", project, *args],
                          capture_output=True, text=True)


def gates():
    with open(GATES, encoding="utf-8") as f:
        return json.load(f)["phases"]


class GateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name
        seed_docs(self.p)
        self.assertEqual(run(self.p, "init", "--name", "demo").returncode, 0)

    def tearDown(self):
        self.tmp.cleanup()

    def state(self):
        with open(os.path.join(self.p, ".hyperskill", "state.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_cannot_advance_with_open_gate(self):
        r = run(self.p, "advance")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("problem-statement", r.stderr)

    def test_pass_requires_evidence(self):
        r = run(self.p, "gate", "research", "--pass", "problem-statement")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("evidence", r.stderr)

    def test_waive_requires_reason(self):
        r = run(self.p, "gate", "research", "--waive", "go-no-go")
        self.assertNotEqual(r.returncode, 0)

    def test_unknown_item_rejected(self):
        r = run(self.p, "gate", "research", "--pass", "nope", "--evidence", "docs/evidence.md: ran `make check`, 12 tests pass")
        self.assertNotEqual(r.returncode, 0)

    def walk(self, phase):
        ids = ",".join(i["id"] for i in phase["gate"])
        confirm_items(self.p, phase["id"])
        decide_core(self.p, phase["id"])
        self.assertEqual(run(self.p, "gate", phase["id"], "--pass", ids, "--evidence", "docs/evidence.md: ran `make check`, 12 tests pass").returncode, 0)
        r = run(self.p, "advance")
        self.assertEqual(r.returncode, 0, r.stderr)
        return r

    def test_full_walk_through_every_phase(self):
        research_ready(self.p)
        required = [ph for ph in gates() if not ph.get("optional")]
        self.assertEqual([ph["id"] for ph in required], ["research", "plan", "design", "foundation", "product", "ship", "harden", "launch"])
        for ph in required:
            r = self.walk(ph)
        self.assertIn("passed over scale", r.stdout)
        self.assertIsNone(self.state()["current"])
        status = run(self.p, "status").stdout
        self.assertIn("pipeline complete", status)
        self.assertIn("[?] scale", status)
        self.assertEqual(self.state()["phases"]["scale"]["status"], "optional")

    def test_scale_is_optional_and_can_be_added_after_the_run(self):
        research_ready(self.p)
        for ph in gates():
            if not ph.get("optional"):
                self.walk(ph)
        self.assertNotEqual(run(self.p, "optin", "scale").returncode, 0, "a reason is required")
        self.assertNotEqual(run(self.p, "optin", "ship", "--reason", "x").returncode, 0, "only optional phases can be added")
        r = run(self.p, "optin", "scale", "--reason", "traffic doubled in a week")
        self.assertEqual(r.returncode, 0, r.stderr)
        st = self.state()
        self.assertEqual(st["current"], "scale")
        self.assertEqual(st["phases"]["scale"]["status"], "active")
        self.assertEqual(st["phases"]["scale"]["opted_in"]["reason"], "traffic doubled in a week")
        self.walk(next(ph for ph in gates() if ph["id"] == "scale"))
        self.assertIsNone(self.state()["current"])
        self.assertEqual(self.state()["phases"]["scale"]["status"], "done")

    def test_scale_added_early_is_reached_by_advance_and_stays_added(self):
        self.assertEqual(run(self.p, "optin", "scale", "--reason", "the user asked for a load test").returncode, 0)
        self.assertEqual(self.state()["phases"]["scale"]["status"], "pending")
        self.assertEqual(self.state()["current"], "research")
        run(self.p, "status")  # reading the state again must not turn an added phase back into an optional one
        self.assertEqual(self.state()["phases"]["scale"]["status"], "pending")
        research_ready(self.p)
        for ph in gates():
            if not ph.get("optional"):
                r = self.walk(ph)
        self.assertIn("launch -> scale", r.stdout)
        self.assertEqual(self.state()["current"], "scale")

    def test_waived_items_clear_the_gate(self):
        research_ready(self.p)
        ids = [i["id"] for i in gates()[0]["gate"]]
        confirm_items(self.p, "research")
        run(self.p, "gate", "research", "--pass", ",".join(ids[:-1]), "--evidence", "docs/evidence.md: ran `make check`, 12 tests pass")
        run(self.p, "gate", "research", "--waive", ids[-1], "--reason", "n/a")
        self.assertEqual(run(self.p, "advance").returncode, 0)
        self.assertEqual(self.state()["current"], "plan")

    def test_skip_phase_moves_on_and_advance_jumps_over(self):
        self.assertEqual(run(self.p, "skip", "research", "--reason", "idea already validated").returncode, 0)
        self.assertEqual(self.state()["current"], "plan")
        run(self.p, "skip", "design", "--reason", "designed already")
        run(self.p, "skip", "foundation", "--reason", "static site")
        ids = ",".join(i["id"] for i in gates()[1]["gate"])
        confirm_items(self.p, "plan")
        decide_core(self.p, "plan")
        run(self.p, "gate", "plan", "--pass", ids, "--evidence", "docs/evidence.md: ran `make check`, 12 tests pass")
        run(self.p, "advance")
        self.assertEqual(self.state()["current"], "product")

    def test_decide_writes_record_with_sequential_numbers(self):
        run(self.p, "decide", "--title", "Auth provider", "--choice", "Clerk", "--why", "least code")
        run(self.p, "decide", "--title", "Hosting: Vercel!", "--choice", "Vercel", "--why", "managed")
        files = sorted(os.listdir(os.path.join(self.p, "docs", "decisions")))
        self.assertEqual(files, ["0001-auth-provider.md", "0002-hosting-vercel.md"])
        self.assertEqual(len(self.state()["decisions"]), 2)

    def test_init_refuses_to_overwrite(self):
        self.assertNotEqual(run(self.p, "init").returncode, 0)
        self.assertEqual(run(self.p, "init", "--force").returncode, 0)


class DataTests(unittest.TestCase):
    def test_gate_ids_unique_per_phase_and_skills_exist(self):
        for ph in gates():
            ids = [i["id"] for i in ph["gate"]]
            self.assertEqual(len(ids), len(set(ids)), ph["id"])
            self.assertTrue(os.path.isfile(os.path.join(ROOT, "skills", ph["skill"], "SKILL.md")),
                            "missing skill " + ph["skill"])


if __name__ == "__main__":
    unittest.main()


class DogfoodFixTests(unittest.TestCase):
    """Fixes that came out of running HyperSkill on a real project (a dogfood run on a small deadline-tracker app; the example folder has since been removed)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name
        seed_docs(self.p)

    def tearDown(self):
        self.tmp.cleanup()

    def state(self):
        with open(os.path.join(self.p, ".hyperskill", "state.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_vague_evidence_is_refused_but_concrete_evidence_passes(self):
        run(self.p, "init")
        for vague in ("done", "looks fine to me, all good here", "e"):
            r = run(self.p, "gate", "research", "--pass", "problem-statement", "--evidence", vague)
            self.assertNotEqual(r.returncode, 0, vague)
            self.assertIn("checkable", r.stderr)
        self.assertNotIn("problem-statement", self.state()["phases"]["research"]["gate"])
        for good in ("docs/research.md section 1", "41 tests passed in the suite", "see `docs/research.md`, section 1"):
            r = run(self.p, "gate", "research", "--pass", "problem-statement", "--evidence", good)
            self.assertEqual(r.returncode, 0, good + r.stderr)

    def test_a_command_written_in_the_evidence_is_not_evidence_because_nothing_ran_it(self):
        run(self.p, "init")
        for unrun in ("ran `npm test`: all green", "see `curl https://example.com/x` output and more"):
            r = run(self.p, "gate", "research", "--pass", "problem-statement", "--evidence", unrun)
            self.assertNotEqual(r.returncode, 0, unrun)
            self.assertIn("--run ID --cmd", r.stderr)
        self.assertNotIn("problem-statement", self.state()["phases"]["research"]["gate"])

    def test_a_backticked_file_must_exist_and_an_empty_file_is_not_evidence(self):
        run(self.p, "init")
        r = run(self.p, "gate", "research", "--pass", "problem-statement", "--evidence", "written up in `docs/nowhere.md` today")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("docs/nowhere.md", r.stderr)
        open(os.path.join(self.p, "docs", "blank.md"), "w").close()
        r = run(self.p, "gate", "research", "--pass", "problem-statement", "--evidence", "written up in docs/blank.md today")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("docs/blank.md (empty)", r.stderr)

    def test_negated_grep_without_a_guard_is_refused(self):
        run(self.p, "init")
        r = run(self.p, "gate", "research", "--run", "problem-statement", "--cmd", "! grep -rn TODO nonexistent-dir")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("positive guard", r.stderr)
        self.assertNotIn("problem-statement", self.state()["phases"]["research"]["gate"])

    def test_negated_grep_with_a_guard_runs(self):
        run(self.p, "init")
        os.makedirs(os.path.join(self.p, "src"))
        ok = run(self.p, "gate", "research", "--run", "problem-statement", "--cmd", "test -d src && ! grep -rn TODO src")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        # and a guard on a missing directory fails instead of passing vacuously
        bad = run(self.p, "gate", "research", "--run", "alternatives-mapped", "--cmd", "test -d nope && ! grep -rn TODO nope")
        self.assertNotEqual(bad.returncode, 0)

    def test_acting_on_one_item_prints_only_that_item(self):
        run(self.p, "init")
        out = run(self.p, "gate", "research", "--pass", "problem-statement", "--evidence", "docs/research.md section 1").stdout
        self.assertIn("problem-statement", out)
        self.assertNotIn("alternatives-mapped", out)
        full = run(self.p, "gate", "research").stdout
        self.assertIn("alternatives-mapped", full)

    def test_user_tenancy_marks_org_items_not_applicable_and_swaps_wording(self):
        run(self.p, "init", "--tenancy", "user")
        out = run(self.p, "gate", "harden").stdout
        self.assertIn("[n/a]", out)
        self.assertIn("cache-two-org-test", out)
        self.assertIn("per-user cache key includes user_id", out)
        self.assertNotIn("organization_id", run(self.p, "gate", "foundation").stdout.split("tenant-scoping")[1].split("\n")[0])
        # the n/a item does not block the gate
        harden = next(p for p in gates() if p["id"] == "harden")
        ids = [i["id"] for i in harden["gate"] if i["id"] != "cache-two-org-test"]
        r = run(self.p, "gate", "harden", "--pass", ",".join(ids), "--evidence", "docs/security/audit.md: 10 findings fixed")
        self.assertEqual(r.returncode, 0, r.stderr)
        status = run(self.p, "status").stdout
        self.assertIn("harden", status)
        self.assertIn("gate 9/9", status)

    def test_default_tenancy_is_organization_and_nothing_is_not_applicable(self):
        run(self.p, "init")
        self.assertEqual(self.state()["tenancy"], "organization")
        self.assertNotIn("[n/a]", run(self.p, "gate", "harden").stdout)

    def test_existing_state_without_new_fields_still_loads(self):
        run(self.p, "init")
        st = self.state()
        del st["tenancy"], st["unavailable"], st["signed"]  # a project made before state signing existed
        with open(os.path.join(self.p, ".hyperskill", "state.json"), "w", encoding="utf-8") as f:
            json.dump(st, f)
        os.remove(os.path.join(self.p, ".hyperskill", "state.sig"))
        self.assertEqual(run(self.p, "status").returncode, 0)
        self.assertEqual(run(self.p, "gate", "research", "--pass", "problem-statement", "--evidence", "docs/research.md section 1").returncode, 0)
        self.assertTrue(self.state()["signed"], "the first command that saves state signs it")
        self.assertEqual(run(self.p, "status").returncode, 0)

    def test_waive_unavailable_records_each_waiver_with_its_reason(self):
        run(self.p, "init", "--unavailable", "host,provider")
        r = run(self.p, "gate", "ship", "--waive-unavailable")
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = self.state()["phases"]["ship"]["gate"]
        self.assertEqual(sorted(rec), ["alert-fires", "backups-and-billing", "ci-blocks", "env-separation", "error-tracker",
                                       "preview-and-staging", "rollback-practised"])
        for gid, v in rec.items():
            self.assertEqual(v["state"], "waived")
            self.assertIn("provider" if gid == "error-tracker" else "host", v["reason"])
        self.assertNotIn("e2e-critical", r.stdout)

    def test_waive_unavailable_needs_something_marked_unavailable(self):
        run(self.p, "init")
        self.assertNotEqual(run(self.p, "gate", "ship", "--waive-unavailable").returncode, 0)

    def test_config_changes_and_validates(self):
        run(self.p, "init")
        self.assertEqual(run(self.p, "config", "--tenancy", "none", "--unavailable", "device").returncode, 0)
        self.assertEqual((self.state()["tenancy"], self.state()["unavailable"]), ("none", ["device"]))
        self.assertNotEqual(run(self.p, "config", "--unavailable", "moon").returncode, 0)
        self.assertNotEqual(run(self.p, "config", "--tenancy", "team").returncode, 0)
        run(self.p, "config", "--unavailable", "none")
        self.assertEqual(self.state()["unavailable"], [])

    def test_every_needs_and_tenancy_value_in_gates_json_is_known(self):
        for ph in gates():
            for g in ph["gate"]:
                for n in g.get("needs", []):
                    self.assertIn(n, ("host", "provider", "device", "human"), g["id"])
                for t in g.get("tenancy", []):
                    self.assertIn(t, ("organization", "user", "none"), g["id"])
                for t in g.get("text_by_tenancy", {}):
                    self.assertIn(t, ("organization", "user", "none"), g["id"])


class IntegrationBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name
        seed_docs(self.p)
        self.home = os.path.join(self.p, "home")
        os.makedirs(self.home)
        self.proj = os.path.join(self.p, "proj")
        os.makedirs(self.proj)
        run(self.proj, "init", "--name", "x")

    def tearDown(self):
        self.tmp.cleanup()

    def irun(self, *args, root=None):
        env = dict(os.environ, HOME=self.home, PATH="/usr/bin:/bin")
        return subprocess.run([sys.executable, SCRIPT, "--root", root or self.proj, *args],
                              capture_output=True, text=True, env=env)

    def resolve(self, slot, root=None):
        r = self.irun("integrations", "resolve", slot, "--json", root=root)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def install_fake_skill(self, name):
        d = os.path.join(self.home, ".claude", "skills", name)
        os.makedirs(d)
        with open(os.path.join(d, "SKILL.md"), "w", encoding="utf-8") as f:
            f.write("---\nname: %s\ndescription: fake\n---\n" % name)


class IntegrationTests(IntegrationBase):
    def test_missing_provider_falls_back_and_suggests_install(self):
        out = self.resolve("design-direction")
        self.assertIsNone(out["use"])
        self.assertEqual(out["suggest_install"][0]["id"], "taste-skill")
        self.assertIn("design-system", out["fallback"])

    def test_installed_provider_is_detected_and_used(self):
        self.install_fake_skill("impeccable")
        self.assertEqual(self.resolve("design-critique")["use"], "impeccable")

    def test_noncommercial_licence_blocked_for_commercial_project(self):
        self.install_fake_skill("onetake")
        out = self.resolve("video-continuous")
        self.assertIsNone(out["use"])
        self.assertIn("commercial", out["providers"][0]["why"])

    def test_noncommercial_project_unlocks_it(self):
        self.install_fake_skill("onetake")
        nc = os.path.join(self.p, "nc")
        os.makedirs(nc)
        run(nc, "init", "--noncommercial")
        self.assertEqual(self.resolve("video-continuous", root=nc)["use"], "onetake")

    def test_bundled_provider_answers_first_and_the_opt_in_one_stays_off(self):
        self.install_fake_skill("watch")
        self.assertEqual(self.resolve("video-analysis")["use"], "hs-watch")
        self.assertEqual(self.irun("integrations", "enable", "watch").returncode, 0)
        self.assertEqual(self.resolve("video-analysis")["use"], "hs-watch", "the bundled one keeps its place; the upstream one is an alternative")
        self.irun("integrations", "disable", "watch")
        self.assertEqual(self.resolve("video-analysis")["use"], "hs-watch")

    def test_gstack_stays_off_unless_enabled(self):
        self.install_fake_skill("office-hours")
        self.assertIsNone(self.resolve("product-interrogation")["use"])

    def test_unknown_slot_and_provider_rejected(self):
        self.assertNotEqual(self.irun("integrations", "resolve", "nope").returncode, 0)
        self.assertNotEqual(self.irun("integrations", "enable", "nope").returncode, 0)

    def test_every_phase_slot_and_provider_is_defined(self):
        with open(os.path.join(ROOT, "skills", "hyperskill", "integrations.json"), encoding="utf-8") as f:
            reg = json.load(f)
        for ph in gates():
            for slot in ph["slots"]:
                self.assertIn(slot, reg["slots"], "%s: slot %s" % (ph["id"], slot))
        for slot, sd in reg["slots"].items():
            self.assertTrue(sd["fallback"], slot)
            for pid in sd["providers"]:
                self.assertIn(pid, reg["providers"], "%s -> %s" % (slot, pid))
        for pid, prov in reg["providers"].items():
            self.assertIn("policy", prov, pid)
            self.assertIn("license", prov, pid)

    def test_phase_view_resolves_all_slots(self):
        r = self.irun("integrations", "phase", "harden")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("security-audit", r.stdout)


class RunGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name
        seed_docs(self.p)
        run(self.p, "init")

    def tearDown(self):
        self.tmp.cleanup()

    def test_passing_command_records_evidence(self):
        r = run(self.p, "gate", "research", "--run", "problem-statement", "--cmd", "test -f docs/research.md && cat docs/research.md")
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(os.path.join(self.p, ".hyperskill", "state.json"), encoding="utf-8") as f:
            rec = json.load(f)["phases"]["research"]["gate"]["problem-statement"]
        self.assertTrue(rec["ran"])
        self.assertIn("## 8. Recommendation", rec["evidence"])

    def test_failing_command_leaves_item_open(self):
        r = run(self.p, "gate", "research", "--run", "problem-statement", "--cmd", "exit 3")
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("[x] problem-statement", run(self.p, "gate", "research").stdout)

    def test_run_needs_cmd_and_valid_item(self):
        self.assertNotEqual(run(self.p, "gate", "research", "--run", "problem-statement").returncode, 0)
        self.assertNotEqual(run(self.p, "gate", "research", "--run", "nope", "--cmd", "true").returncode, 0)


class NewProviderTests(IntegrationBase):
    def test_reference_only_is_never_used(self):
        out = json.loads(self.irun("integrations", "list", "--json").stdout)
        row = [r for r in out if r["id"] == "mirofish"][0]
        self.assertFalse(row["allowed"])

    def test_superpowers_needs_enable_even_if_installed(self):
        self.install_fake_skill("test-driven-development")
        self.assertIsNone(self.resolve("implementation-discipline")["use"])
        self.irun("integrations", "enable", "superpowers")
        self.assertEqual(self.resolve("implementation-discipline")["use"], "superpowers")

    def test_project_level_agents_dir_is_detected(self):
        d = os.path.join(self.proj, ".agents", "skills", "design-taste-frontend")
        os.makedirs(d)
        with open(os.path.join(d, "SKILL.md"), "w", encoding="utf-8") as f:
            f.write("---\nname: design-taste-frontend\ndescription: x\n---\n")
        self.assertEqual(self.resolve("design-direction")["use"], "taste-skill")

    def test_hosted_and_remote_fetching_providers_are_opt_in(self):
        out = {r["id"]: r for r in json.loads(self.irun("integrations", "list", "--json").stdout)}
        for pid in ("uizze", "vercel-web-interface-guidelines", "better-icons", "symphony", "qwen3-tts"):
            self.assertEqual(out[pid]["policy"], "opt-in", pid)
            self.assertFalse(out[pid]["allowed"], pid)

    def test_product_gate_has_icon_licence_item(self):
        ids = [i["id"] for ph in gates() if ph["id"] == "product" for i in ph["gate"]]
        self.assertIn("icon-set-licence", ids)


class SixMoreProviderTests(IntegrationBase):
    def test_reference_only_entries_are_refused(self):
        out = {r["id"]: r for r in json.loads(self.irun("integrations", "list", "--json").stdout)}
        for pid in ("openui", "rea", "api-anything", "mirofish"):
            self.assertFalse(out[pid]["allowed"], pid)

    def test_hypit_and_ponytail_are_opt_in(self):
        out = {r["id"]: r for r in json.loads(self.irun("integrations", "list", "--json").stdout)}
        for pid in ("hypit", "ponytail"):
            self.assertEqual(out[pid]["policy"], "opt-in")
            self.assertFalse(out[pid]["allowed"])

    def test_copy_review_resolves_to_slopmonster_when_installed(self):
        self.assertIsNone(self.resolve("copy-review")["use"])
        self.install_fake_skill("slopmonster")
        self.assertEqual(self.resolve("copy-review")["use"], "slopmonster")

    def test_launch_hands_promo_video_to_the_owners_video_skill_or_skips_it(self):
        out = self.resolve("promo-video")
        self.assertIsNone(out["use"])
        self.assertIn("skip the promo video", out["fallback"])
        self.install_fake_skill("video-skill")
        self.assertEqual(self.resolve("promo-video")["use"], "owner-video-skill")

    def test_launch_is_the_go_live_audit_only(self):
        launch = next(p for p in gates() if p["id"] == "launch")
        self.assertNotIn("promo-rendered", [i["id"] for i in launch["gate"]])
        for slot in ("video", "video-analysis", "video-captions", "video-overlay", "voiceover"):
            self.assertNotIn(slot, launch["slots"], slot)
        self.assertIn("promo-video", launch["slots"])
        refs = os.listdir(os.path.join(ROOT, "skills", "hs-launch", "references"))
        self.assertEqual(refs, ["prelaunch.md"])
        with open(os.path.join(ROOT, "skills", "hs-launch", "SKILL.md"), encoding="utf-8") as f:
            text = f.read()
        for gone in ("ffprobe", "renders/", "HyperFrames", "styles.md", "video-hyperframes.md", "explainer-structure.md"):
            self.assertNotIn(gone, text, gone)
        self.assertIn("integrations resolve promo-video", text)

    def test_video_prefers_hyperframes_over_hypit(self):
        self.install_fake_skill("hypit")
        self.irun("integrations", "enable", "hypit")
        self.assertEqual(self.resolve("video")["use"], "hypit")
        self.install_fake_skill("hyperframes")
        self.assertEqual(self.resolve("video")["use"], "hyperframes")


class PhaseMergeTests(unittest.TestCase):
    """A project started when operate was its own phase and scale was required keeps every record after the merge."""
    EV = "docs/evidence.md: ran `make check`, 12 tests pass"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name
        seed_docs(self.p)
        self.assertEqual(run(self.p, "init", "--name", "old").returncode, 0)

    def tearDown(self):
        self.tmp.cleanup()

    def state(self):
        with open(os.path.join(self.p, ".hyperskill", "state.json"), encoding="utf-8") as f:
            return json.load(f)

    def old_state(self, current, operate_status, ship_status="done", operate_gate=None, operate_reason=None):
        st = self.state()
        ids = [p["id"] for p in gates()]
        for pid in ids[:ids.index("harden") + 1]:
            st["phases"][pid]["status"] = "done"
        st["phases"]["ship"]["status"] = ship_status
        st["phases"]["ship"]["gate"] = {"git-hygiene": {"state": "passed", "evidence": self.EV, "at": "2026-12-01T00:00:00Z"}}
        st["phases"]["operate"] = {"status": operate_status, "gate": operate_gate or {}}
        if operate_reason:
            st["phases"]["operate"]["reason"] = operate_reason
        st["phases"]["scale"]["status"] = "pending"
        st["current"] = current
        st["extras"] = {"selfhost/glitchtip": {"phase": "operate", "name": "GlitchTip", "group": "g", "text": "t", "state": "open", "at": "x"}}
        st["work"] = {"tasks": [{"id": "T1", "phase": "operate", "status": "todo", "title": "alerts"}]}
        st["skillplan"] = {"operate": {"canary": {"decision": "skip", "why": "no gstack"}}}
        write_state(self.p, st)

    def migrated(self):
        r = run(self.p, "status", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_a_project_in_operate_goes_back_to_ship_with_its_records(self):
        self.old_state("operate", "active", operate_gate={"redaction": {"state": "passed", "evidence": self.EV, "at": "2026-12-02T00:00:00Z"}})
        st = self.migrated()
        self.assertNotIn("operate", st["phases"])
        self.assertEqual(st["current"], "ship")
        self.assertEqual(st["phases"]["ship"]["status"], "active")
        self.assertEqual(st["phases"]["harden"]["status"], "done")
        self.assertEqual(st["phases"]["ship"]["gate"]["redaction"]["state"], "passed")
        self.assertEqual(st["phases"]["ship"]["gate"]["git-hygiene"]["state"], "passed")
        self.assertIn("structured-logs", st["next_open_items"])
        self.assertEqual(st["extras"]["selfhost/glitchtip"]["phase"], "ship")
        self.assertEqual(st["work"]["tasks"][0]["phase"], "ship")
        self.assertEqual(st["skillplan"]["ship"]["canary"]["decision"], "skip")
        self.assertEqual(st["phases"]["scale"]["status"], "optional")
        run(self.p, "log", "saved once")
        self.assertNotIn("operate", self.state()["phases"])
        self.assertEqual(len(self.state()["migrations"]), 1, "the merge is recorded once and not repeated")

    def test_finishing_ship_after_the_merge_moves_on_to_launch_not_harden_again(self):
        self.old_state("operate", "active")
        ship = next(p for p in gates() if p["id"] == "ship")
        confirm_items(self.p, "ship")
        decide_core(self.p, "ship")
        run(self.p, "work", "drop", "T1", "--why", "test")
        run(self.p, "extras", "waive", "selfhost/glitchtip", "--reason", "test")
        self.assertEqual(run(self.p, "gate", "ship", "--pass", ",".join(i["id"] for i in ship["gate"]), "--evidence", self.EV).returncode, 0)
        r = run(self.p, "advance")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.state()["current"], "launch")
        self.assertEqual(self.state()["phases"]["harden"]["status"], "done")

    def test_a_skipped_operate_waives_its_moved_checks_with_the_same_reason(self):
        self.old_state("launch", "skipped", operate_reason="static site, nothing to monitor")
        st = self.migrated()
        self.assertEqual(st["current"], "launch")
        rec = st["phases"]["ship"]["gate"]["alert-fires"]
        self.assertEqual(rec["state"], "waived")
        self.assertIn("static site, nothing to monitor", rec["reason"])

    def test_the_old_phase_name_points_to_ship(self):
        r = run(self.p, "gate", "operate")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("part of 'ship'", r.stderr)
