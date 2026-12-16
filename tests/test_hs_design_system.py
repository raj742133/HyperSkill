"""The design system in the design pack (design-pack/skills/hs-design-system): generated files in step, every role pair
measured, credit for the DESIGN.md library, and the design and front-end phases calling it."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DS = os.path.join(ROOT, "design-pack", "skills", "hs-design-system")
SCRIPT = os.path.join(DS, "scripts", "ds.py")
sys.path.insert(0, os.path.join(DS, "scripts"))
import ds  # noqa: E402


def run(*args, cwd=None):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, cwd=cwd)


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


class Generated(unittest.TestCase):
    def test_tokens_css_and_design_md_are_what_the_tokens_build_to(self):
        r = run("build", "--check")
        self.assertEqual(r.returncode, 0, "run python3 design-pack/skills/hs-design-system/scripts/ds.py build and commit: " + r.stdout)

    def test_both_themes_define_the_same_roles(self):
        tok = ds.load()
        self.assertEqual(list(tok["color"]["light"]), list(tok["color"]["dark"]))
        self.assertEqual(list(tok["shadow"]["light"]), list(tok["shadow"]["dark"]))

    def test_every_role_is_a_css_variable_in_light_dark_and_the_light_island(self):
        css = read(DS, "tokens", "tokens.css")
        for role in ds.load()["color"]["light"]:
            self.assertEqual(css.count("--color-%s:" % role), 4, role)  # :root, media dark, [data-theme=dark], [data-theme=light]
        self.assertIn("prefers-reduced-motion: reduce", css)
        self.assertIn("--ease-spring: linear(0,", css)

    def test_design_md_has_the_token_block_then_the_rules(self):
        doc = read(DS, "DESIGN.md")
        self.assertTrue(doc.startswith("---\nversion: alpha\nname: HyperSkill design system\n"))
        head = doc.split("---\n")[1]
        for key in ("colors:", "colors-dark:", "typography:", "rounded:", "spacing:", "motion:"):
            self.assertIn("\n" + key, "\n" + head, key)
        self.assertIn("## Rules", doc)


class Contrast(unittest.TestCase):
    def test_every_promised_pair_passes_in_light_and_dark(self):
        tok = ds.load()
        for theme in ("light", "dark"):
            bad = [r for r in ds.measure(tok["color"][theme]) if not r["ok"]]
            self.assertEqual(bad, [], theme)
        self.assertEqual(run("contrast").returncode, 0)

    def test_the_ratio_maths_matches_wcag(self):
        self.assertAlmostEqual(ds.ratio("#000000", "#FFFFFF"), 21.0, places=2)
        self.assertAlmostEqual(ds.ratio("#777777", "#FFFFFF"), 4.48, places=2)
        self.assertEqual(ds.over("#00000080", "#FFFFFF"), "#7F7F7F")

    def test_a_palette_from_one_brand_colour_passes(self):
        for brand in ("#E4572E", "#0F9D58", "#7C3AED", "#F5B700", "#111111", "#2B45D8"):
            r = run("palette", "--brand", brand, "--json")
            self.assertEqual(r.returncode, 0, brand + r.stdout[-300:])
            out = json.loads(r.stdout)
            self.assertEqual(out["contrast"], {"light": [], "dark": []}, brand)

    def test_springs_start_at_zero_end_at_one_and_settle(self):
        for response, damping in ((0.5, 0.85), (0.35, 0.9), (0.6, 0.6), (0.4, 1.0)):
            curve, ms = ds.spring_curve(response, damping)
            vals = [float(v) for v in curve[len("linear("):-1].split(", ")]
            self.assertEqual((vals[0], vals[-1]), (0.0, 1.0))
            self.assertTrue(100 <= ms <= 2000, ms)
        bouncy = [float(v) for v in ds.spring_curve(0.6, 0.6)[0][7:-1].split(", ")]
        self.assertGreater(max(bouncy), 1.0, "a bouncy spring overshoots")


class Library(unittest.TestCase):
    def test_the_index_is_credited_under_its_licence(self):
        notice = read(DS, "library", "NOTICE.md")
        self.assertIn("Sitepeel (sitepeel.dev)", notice)
        self.assertIn("https://sitepeel.dev", notice)
        self.assertIn("CC BY 4.0", notice)
        self.assertIn("Attribution 4.0 International", read(DS, "library", "LICENSE-CC-BY-4.0"))
        idx = json.loads(read(DS, "library", "design-md-index.json"))
        self.assertEqual(idx["license"], "CC-BY-4.0")
        self.assertEqual(idx["count"], len(idx["brands"]))
        self.assertIn("Sitepeel (sitepeel.dev)", read(DS, "references", "sources.md"))

    def test_find_and_a_saved_reference_carry_the_credit(self):
        r = run("find", "--theme", "dark", "--limit", "3")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Sitepeel", r.stdout)
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "in.md")
            with open(src, "w", encoding="utf-8") as f:
                f.write("---\nname: Linear\n---\n")
            out = os.path.join(d, "refs")
            self.assertEqual(run("ref", "linear.app", "--out", out, "--from", src).returncode, 0)
            saved = read(out, "linear.app.md")
            self.assertTrue(saved.startswith("<!-- Reference only"))
            self.assertIn("CC BY 4.0", saved)
            self.assertIn("name: Linear", saved)
        self.assertEqual(run("ref", "not-in-the-index.example").returncode, 1)

    def test_only_the_library_address_is_downloaded(self):
        for b in json.loads(read(DS, "library", "design-md-index.json"))["brands"]:
            self.assertTrue(b["raw"].startswith("https://raw.githubusercontent.com/Josephbadigar/design-md/"), b["host"])


class Project(unittest.TestCase):
    def test_init_then_build_and_contrast_on_the_projects_copy(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run("init", d).returncode, 0)
            for p in ("DESIGN.md", os.path.join("design", "tokens.json"), os.path.join("design", "tokens.css")):
                self.assertTrue(os.path.isfile(os.path.join(d, p)), p)
            tj = os.path.join(d, "design", "tokens.json")
            tok = json.loads(read(tj))
            tok["color"]["light"]["text-subtle"] = "#AAAAAA"  # too light on white
            with open(tj, "w", encoding="utf-8") as f:
                json.dump(tok, f)
            self.assertEqual(run("--project", d, "build").returncode, 0)
            self.assertIn("--color-text-subtle: #AAAAAA;", read(d, "design", "tokens.css"))
            self.assertIn('text-subtle: "#AAAAAA"', read(d, "DESIGN.md"))
            bad = run("--project", d, "contrast")
            self.assertEqual(bad.returncode, 1)
            self.assertIn("FAIL text-subtle", bad.stdout)
            again = run("init", d)
            self.assertIn("kept existing", again.stdout)
        self.assertEqual(run("build", "--check").returncode, 0, "the system's own files are untouched")


class Wiring(unittest.TestCase):
    def test_gallery_uses_only_the_tokens(self):
        html = read(DS, "components", "gallery.html")
        self.assertIn('href="../tokens/tokens.css"', html)
        style = re.search(r"<style>(.*?)</style>", html, re.S).group(1)
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,8}\b", style), [], "colours come from tokens, not hex")
        for used in set(re.findall(r"var\((--[a-z0-9_-]+)\)", style)):
            self.assertIn(used + ":", read(DS, "tokens", "tokens.css"), used)
        self.assertIn('data-theme="dark"', html)

    def test_every_component_named_in_design_md_has_a_spec(self):
        specs = read(DS, "references", "components.md").lower()
        for name in ("button", "hold-to-confirm", "input", "toggle switch", "tabs with a sliding highlight", "bottom tab bar",
                     "card", "stat with count-up", "chart card", "table", "date-range picker", "toast", "modal", "skeleton",
                     "empty state", "error state", "success receipt", "connected progress", "selection toolbar", "theme switch"):
            self.assertIn(name, specs, name)

    def test_the_phases_and_the_router_call_it(self):
        router = read(ROOT, "design-pack", "skills", "hyperskill-design", "SKILL.md")
        self.assertIn("hs-design-system", router)
        self.assertIn("ds.py init", router)
        self.assertIn("hs-design-system", read(ROOT, "skills", "hs-design", "SKILL.md"))
        self.assertIn("hs-design-system", read(ROOT, "skills", "hs-product", "SKILL.md"))
        reg = json.loads(read(ROOT, "skills", "hyperskill", "integrations.json"))
        self.assertEqual(reg["slots"]["design-system"]["providers"], ["hs-design-system"])
        self.assertEqual(reg["providers"]["hs-design-system"]["pack"], "design-pack")
        phases = {p["id"]: p for p in json.loads(read(ROOT, "skills", "hyperskill", "gates.json"))["phases"]}
        self.assertIn("design-system", phases["design"]["slots"])
        self.assertIn("design-system", phases["product"]["slots"])

    def test_no_ui_ux_pro_max(self):
        for base, _, files in os.walk(DS):
            for name in files:
                if name.endswith((".md", ".py", ".html", ".css")):
                    text = read(base, name).lower()
                    self.assertNotIn("ui-ux-pro-max", text, name)
                    self.assertNotIn("ui ux pro max", text.replace("ui ux pro max is not used anywhere", ""), name)


if __name__ == "__main__":
    unittest.main()
