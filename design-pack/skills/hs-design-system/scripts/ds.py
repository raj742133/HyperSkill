#!/usr/bin/env python3
"""hs-design-system: build, check and adapt the HyperSkill design system. Standard library only.

    ds.py build [--check]                 rewrite tokens/tokens.css and the token block of DESIGN.md from tokens/tokens.json
    ds.py contrast [--json]               measure every text, fill, border and focus pair the roles promise, light and dark
    ds.py palette --brand HEX [--json]    derive brand roles from one colour (golden-ratio rule) and measure them
    ds.py find [--theme T] [--font F] [--category C] [--near HEX] [--limit N]
                                          search the Sitepeel DESIGN.md library index (409 sites, CC BY 4.0) for references
    ds.py ref HOST [--out DIR] [--from FILE]
                                          save one library DESIGN.md as a credited reference (default docs/design-reference/)
    ds.py init PROJECT [--force]          copy DESIGN.md, tokens.json and tokens.css into a project (DESIGN.md at its root,
                                          the tokens in design/) so the build imports one file
    ds.py --project DIR build|contrast|palette ...
                                          the same, on a project's copy made by init

Exit status 1 when a check fails.
"""
import argparse
import colorsys
import json
import math
import os
import re
import shutil
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
TOKENS = os.path.join(SKILL, "tokens", "tokens.json")
CSS = os.path.join(SKILL, "tokens", "tokens.css")
DESIGN_MD = os.path.join(SKILL, "DESIGN.md")
INDEX = os.path.join(SKILL, "library", "design-md-index.json")
CREDIT = "Sitepeel (sitepeel.dev), https://sitepeel.dev, CC BY 4.0"


def load():
    with open(TOKENS, encoding="utf-8") as f:
        return json.load(f)


def public(d):
    return {k: v for k, v in d.items() if not k.startswith("_")}


# ---------- colour maths (WCAG 2.x) ----------

def parse(hexs):
    h = hexs.lstrip("#")
    if len(h) not in (6, 8) or not re.fullmatch(r"[0-9a-fA-F]+", h):
        raise ValueError("not a #RRGGBB or #RRGGBBAA colour: " + hexs)
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
    return r, g, b, a


def to_hex(rgb):
    return "#" + "".join("%02X" % max(0, min(255, round(c * 255))) for c in rgb)


def over(fg, bg):
    """Composite a possibly transparent colour over an opaque one."""
    r, g, b, a = parse(fg)
    br, bgg, bb, _ = parse(bg)
    return to_hex((r * a + br * (1 - a), g * a + bgg * (1 - a), b * a + bb * (1 - a)))


def luminance(hexs):
    def ch(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b, _ = parse(hexs)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def ratio(fg, bg):
    fg = over(fg, bg)
    a, b = luminance(fg), luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


# The promises the roles make. (foreground, backgrounds, minimum, what it is)
TEXT = 4.5
UI = 3.0
PAIRS = [
    ("text", ["background", "surface", "surface-sunken", "surface-raised"], TEXT, "body text"),
    ("text-muted", ["background", "surface", "surface-sunken", "surface-raised"], TEXT, "secondary text"),
    ("text-subtle", ["background", "surface", "surface-raised"], TEXT, "hints and captions"),
    ("primary-text", ["background", "surface", "primary-tint"], TEXT, "links and text in the brand colour"),
    ("on-primary", ["primary", "primary-hover", "primary-pressed"], TEXT, "label on a primary button"),
    ("on-accent", ["accent"], TEXT, "text on the accent"),
    ("on-success", ["success"], TEXT, "text on a success fill"),
    ("on-warning", ["warning"], TEXT, "text on a warning fill"),
    ("on-danger", ["danger"], TEXT, "text on a danger fill"),
    ("on-info", ["info"], TEXT, "text on an info fill"),
    ("success-text", ["background", "surface", "success-tint"], TEXT, "success message"),
    ("warning-text", ["background", "surface", "warning-tint"], TEXT, "warning message"),
    ("danger-text", ["background", "surface", "danger-tint"], TEXT, "error message"),
    ("info-text", ["background", "surface", "info-tint"], TEXT, "info message"),
    ("primary", ["background", "surface"], UI, "primary fill against the page (a control)"),
    ("border-strong", ["background", "surface"], UI, "input and control borders"),
    ("focus", ["background", "surface", "surface-raised"], UI, "focus ring"),
]


def measure(colors):
    rows = []
    for fg, bgs, need, what in PAIRS:
        for bg in bgs:
            base = colors[bg]
            if parse(base)[3] < 1:
                base = over(base, colors["background"])
            r = ratio(colors[fg], base)
            rows.append({"fg": fg, "bg": bg, "ratio": round(r, 2), "need": need, "ok": r >= need, "what": what})
    return rows


# ---------- springs ----------

def spring_curve(response, damping, points=40):
    """Sample a damped spring (unit step) into a CSS linear() easing and the time it takes to settle."""
    w0 = 2 * math.pi / response

    def x(t):
        if damping < 1:
            wd = w0 * math.sqrt(1 - damping * damping)
            return 1 - math.exp(-damping * w0 * t) * (math.cos(wd * t) + damping * w0 / wd * math.sin(wd * t))
        return 1 - math.exp(-w0 * t) * (1 + w0 * t)

    t, dt, end, quiet = 0.0, 0.001, None, 0
    while t < 5:
        if abs(1 - x(t)) < 0.001:
            quiet += 1
            if quiet > 50 and end is None:
                end = t - 0.05
        else:
            quiet, end = 0, None
        if end is not None:
            break
        t += dt
    end = end or 5
    vals = ["%s" % round(x(end * i / points), 4) for i in range(points + 1)]
    vals[0], vals[-1] = "0", "1"
    return "linear(" + ", ".join(vals) + ")", int(round(end * 1000 / 10.0)) * 10


# ---------- build ----------

def css_text(tok):
    out = ["/* Generated by scripts/ds.py build from tokens/tokens.json. Do not edit by hand. */",
           "/* HyperSkill design system " + tok["version"] + ": import this one file; components use only these variables. */", ""]

    def color_block(colors, shadows):
        lines = ["  --color-%s: %s;" % (k, v) for k, v in public(colors).items()]
        lines += ["  --shadow-%s: %s;" % (k, v) for k, v in shadows.items()]
        return lines

    m = tok["motion"]
    root = [":root {", "  color-scheme: light;"]
    root += color_block(tok["color"]["light"], tok["shadow"]["light"])
    root += ["  --font-%s: %s;" % (k, v) for k, v in tok["font"].items()]
    root += ["  --weight-%s: %s;" % (k, v) for k, v in tok["weight"].items()]
    for name, s in public(tok["type"]).items():
        root += ["  --text-%s-size: %s;" % (name, s["size"]), "  --text-%s-line: %s;" % (name, s["line"]),
                 "  --text-%s-tracking: %s;" % (name, s["tracking"])]
    root += ["  --space-%s: %s;" % (k.replace(".", "_"), v) for k, v in tok["space"].items()]
    root += ["  --radius-%s: %s;" % (k, v) for k, v in tok["radius"].items()]
    root += ["  --duration-%s: %s;" % (k, v) for k, v in m["duration"].items()]
    root += ["  --ease-%s: %s;" % (k, v) for k, v in m["ease"].items()]
    for name, s in public(m["spring"]).items():
        curve, ms = spring_curve(s["response"], s["damping"])
        root += ["  --ease-%s: %s;" % (name, curve), "  --duration-%s: %dms;" % (name, ms)]
    lay = tok["layout"]
    root += ["  --bp-%s: %s;" % (k, v) for k, v in lay["breakpoint"].items()]
    root += ["  --%s: %s;" % (k, v) for k, v in lay.items() if k != "breakpoint"]
    root += ["  --z-%s: %s;" % (k, v) for k, v in tok["z"].items()]
    root += ["}", ""]
    dark = color_block(tok["color"]["dark"], tok["shadow"]["dark"])
    out += root
    out += ["/* Dark: follows the system unless the page sets data-theme. */",
            "@media (prefers-color-scheme: dark) {", "  :root:not([data-theme=\"light\"]) {", "    color-scheme: dark;"]
    out += ["  " + l for l in dark] + ["  }", "}", ""]
    out += ["[data-theme=\"dark\"] {", "  color-scheme: dark;"] + dark + ["}", ""]
    out += ["/* A light island inside a dark page (and the light half of the gallery). */",
            "[data-theme=\"light\"] {", "  color-scheme: light;"] + color_block(tok["color"]["light"], tok["shadow"]["light"]) + ["}", ""]
    out += ["/* Reduced motion: movement becomes a short fade. Components read --motion-distance before moving anything. */",
            ":root { --motion-distance: 1; }",
            "@media (prefers-reduced-motion: reduce) {",
            "  :root {", "    --motion-distance: 0;"]
    for k in m["duration"]:
        out.append("    --duration-%s: %s;" % (k, "1ms" if k == "instant" else "120ms"))
    for name in public(m["spring"]):
        out += ["    --ease-%s: var(--ease-standard);" % name, "    --duration-%s: 120ms;" % name]
    out += ["  }", "}", ""]
    out += ["/* Type steps as classes, for pages without a framework. */"]
    for name, s in public(tok["type"]).items():
        out += [".t-%s { font-family: var(--font-%s); font-size: var(--text-%s-size); line-height: var(--text-%s-line); "
                "letter-spacing: var(--text-%s-tracking); font-weight: var(--weight-%s); }"
                % (name, s["family"], name, name, name, s["weight"])]
    return "\n".join(out) + "\n"


def yaml_block(tok):
    y = ["version: alpha", "name: " + tok["name"],
         "description: \"HyperSkill's own design system: role-based colour (light and dark), a 1.25 type scale, a 4px spacing grid, "
         "springs for motion and specs for every core component. Directions replace values, never roles.\"", "colors:"]
    y += ["  %s: \"%s\"" % (k, v) for k, v in public(tok["color"]["light"]).items()]
    y += ["colors-dark:"] + ["  %s: \"%s\"" % (k, v) for k, v in public(tok["color"]["dark"]).items()]
    y += ["typography:"]
    for name, s in public(tok["type"]).items():
        fam = tok["font"][s["family"]].split(",")[0].strip().strip('"')
        y += ["  %s:" % name, "    fontFamily: %s" % fam, "    fontSize: \"%s\"" % s["size"],
              "    fontWeight: %s" % tok["weight"][s["weight"]], "    lineHeight: %s" % s["line"],
              "    letterSpacing: \"%s\"" % s["tracking"]]
    y += ["rounded:"] + ["  %s: %s" % (k, v) for k, v in tok["radius"].items()]
    y += ["spacing:"] + ["  \"%s\": %s" % (k, v) for k, v in tok["space"].items()]
    y += ["motion:"] + ["  %s: %s" % (k, v) for k, v in tok["motion"]["duration"].items()]
    y += ["  ease-%s: \"%s\"" % (k, v) for k, v in tok["motion"]["ease"].items()]
    return "---\n" + "\n".join(y) + "\n---\n"


def design_md_text(tok):
    with open(DESIGN_MD, encoding="utf-8") as f:
        doc = f.read()
    body = doc.split("---\n", 2)[2] if doc.startswith("---\n") else doc
    return yaml_block(tok) + body


def cmd_build(a):
    tok = load()
    want = {CSS: css_text(tok), DESIGN_MD: design_md_text(tok)}
    stale = []
    for path, text in want.items():
        cur = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
        if cur != text:
            stale.append(os.path.relpath(path, SKILL))
            if not a.check:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)
    if a.check and stale:
        print("out of date: " + ", ".join(stale) + " (run ds.py build)")
        return 1
    print("up to date" if a.check else ("wrote " + ", ".join(stale) if stale else "nothing to change"))
    return 0


def cmd_contrast(a):
    tok = load()
    report, bad = {}, 0
    for theme in ("light", "dark"):
        rows = measure(tok["color"][theme])
        report[theme] = rows
        bad += sum(not r["ok"] for r in rows)
    if a.json:
        print(json.dumps(report, indent=1))
    else:
        for theme, rows in report.items():
            print("%s: %d pairs, %d below the minimum" % (theme, len(rows), sum(not r["ok"] for r in rows)))
            for r in rows:
                if not r["ok"] or a.all:
                    print("  %-4s %-14s on %-15s %5.2f (needs %.1f) %s" % ("OK" if r["ok"] else "FAIL", r["fg"], r["bg"], r["ratio"], r["need"], r["what"]))
    return 1 if bad else 0


# ---------- palette from one brand colour ----------

def hsv(hexs):
    r, g, b, _ = parse(hexs)
    return colorsys.rgb_to_hsv(r, g, b)


def from_hsv(h, s, v):
    return to_hex(colorsys.hsv_to_rgb(h % 1.0, max(0, min(1, s)), max(0, min(1, v))))


def darken_until(hexs, against, need, step=0.02):
    h, s, v = hsv(hexs)
    c = hexs
    while ratio(against, c) < need and v > 0:
        v -= step
        c = from_hsv(h, s, v)
    return c


def lighten_until(hexs, against, need, step=0.02):
    h, s, v = hsv(hexs)
    c = hexs
    while ratio(against, c) < need and (v < 1 or s > 0):
        v = min(1, v + step)
        if v >= 1:
            s = max(0, s - step)
        c = from_hsv(h, s, v)
    return c


def golden(brand):
    """The golden-ratio palette rule from a saved reel (thedzianis): accent = the brand hue turned by -137.5 degrees at 95%
    brightness; light = saturation cut to 0.382 (a tint); dark = brightness cut to 0.382."""
    h, s, v = hsv(brand)
    return {
        "accent": from_hsv(h - 137.5 / 360, s, 0.95),
        "light": from_hsv(h, s * 0.382, 0.97),
        "dark": from_hsv(h, s, v * 0.382),
    }


def cmd_palette(a):
    tok = load()
    light, dark = dict(tok["color"]["light"]), dict(tok["color"]["dark"])
    g = golden(a.brand)
    white, ink = "#FFFFFF", light["text"]
    primary = darken_until(a.brand.upper(), white, TEXT)
    h, s, v = hsv(primary)
    light.update({
        "primary": primary,
        "primary-hover": from_hsv(h, s, v * 0.88),
        "primary-pressed": from_hsv(h, s, v * 0.76),
        "on-primary": white,
        "primary-tint": from_hsv(h, s * 0.12, 0.99),
        "primary-text": darken_until(darken_until(primary, light["background"], TEXT), from_hsv(h, s * 0.12, 0.99), TEXT),
        "focus": primary,
        "accent": g["accent"],
        "on-accent": ink if ratio(ink, g["accent"]) >= ratio(white, g["accent"]) else white,
    })
    dprim = lighten_until(a.brand.upper(), dark["surface"], 7.0)
    dh, ds, dv = hsv(dprim)
    dark.update({
        "primary": dprim,
        "primary-hover": lighten_until(dprim, dark["surface"], ratio(dprim, dark["surface"]) + 0.8),
        "primary-pressed": from_hsv(dh, ds, dv * 0.92),
        "on-primary": dark["background"],
        "primary-tint": from_hsv(dh, ds * 0.5, 0.22),
        "primary-text": lighten_until(dprim, from_hsv(dh, ds * 0.5, 0.22), TEXT),
        "focus": lighten_until(dprim, dark["surface"], 7.0),
        "accent": lighten_until(g["accent"], dark["background"], 9.0),
        "on-accent": dark["background"],
    })
    keys = ["primary", "primary-hover", "primary-pressed", "on-primary", "primary-tint", "primary-text", "focus", "accent", "on-accent"]
    result = {"brand": a.brand.upper(), "golden": g,
              "light": {k: light[k] for k in keys}, "dark": {k: dark[k] for k in keys},
              "contrast": {"light": [r for r in measure(light) if not r["ok"]], "dark": [r for r in measure(dark) if not r["ok"]]}}
    if a.json:
        print(json.dumps(result, indent=1))
    else:
        print("brand %s  golden-ratio set: accent %s, light %s, dark %s" % (result["brand"], g["accent"], g["light"], g["dark"]))
        for theme in ("light", "dark"):
            print(theme + ":")
            for k in keys:
                print("  %-16s %s" % (k, result[theme][k]))
        fails = result["contrast"]["light"] + result["contrast"]["dark"]
        print("contrast: " + ("every pair passes" if not fails else "%d pair(s) fail: %s" % (len(fails), ", ".join("%s on %s %.2f" % (r["fg"], r["bg"], r["ratio"]) for r in fails))))
        print("Paste the values you keep into tokens/tokens.json, then run ds.py build and ds.py contrast.")
    return 1 if result["contrast"]["light"] or result["contrast"]["dark"] else 0


# ---------- the Sitepeel DESIGN.md library ----------

def library():
    with open(INDEX, encoding="utf-8") as f:
        return json.load(f)


def hue_distance(a, b):
    ha, sa, va = hsv(a)
    hb, sb, vb = hsv(b)
    dh = min(abs(ha - hb), 1 - abs(ha - hb))
    return dh * 2 + abs(sa - sb) * 0.5 + abs(va - vb) * 0.5


def cmd_find(a):
    lib = library()
    rows = lib["brands"]
    if a.theme:
        rows = [b for b in rows if b.get("theme") == a.theme]
    if a.category:
        rows = [b for b in rows if a.category.lower() in b.get("category", "").lower()]
    if a.font:
        rows = [b for b in rows if any(a.font.lower() in f.lower() for f in b.get("fonts", []))]
    if a.near:
        rows = [b for b in rows if b.get("accent")]
        rows.sort(key=lambda b: hue_distance(a.near, b["accent"]))
    for b in rows[: a.limit]:
        print("%-24s %-5s %-28s accent %-8s %s" % (b["host"], b.get("theme", ""), ", ".join(b.get("fonts", []))[:28], b.get("accent") or "-", b.get("category", "")))
    print("(%d match%s; library by %s. Save one with: ds.py ref HOST)" % (len(rows), "" if len(rows) == 1 else "es", CREDIT))
    return 0


def cmd_ref(a):
    lib = library()
    brand = next((b for b in lib["brands"] if b["host"] == a.host), None)
    if not brand:
        print("not in the library index: %s (try ds.py find)" % a.host)
        return 1
    if a.src:
        with open(a.src, encoding="utf-8") as f:
            text = f.read()
    else:
        url = brand["raw"]
        if not url.startswith("https://raw.githubusercontent.com/Josephbadigar/design-md/"):
            print("refusing an unexpected address in the index: " + url)
            return 1
        with urllib.request.urlopen(url, timeout=30) as r:
            text = r.read().decode("utf-8")
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, a.host + ".md")
    head = ("<!-- Reference only, not this project's design. DESIGN.md for %s from the Sitepeel DESIGN.md library: %s\n"
            "     Source: %s  Credit: %s. Measured from the public site; not the brand's official design system;\n"
            "     brand names and trademarks belong to their owners. Borrow structure and ratios, not the brand. -->\n\n"
            % (brand["name"], brand.get("sitepeel", ""), brand["raw"], CREDIT))
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + text)
    print("saved " + path)
    return 0


def cmd_init(a):
    dest = os.path.join(a.project, "design")
    os.makedirs(dest, exist_ok=True)
    plan = [(DESIGN_MD, os.path.join(a.project, "DESIGN.md")), (TOKENS, os.path.join(dest, "tokens.json")), (CSS, os.path.join(dest, "tokens.css"))]
    for src, dst in plan:
        if os.path.exists(dst) and not a.force:
            print("kept existing " + dst + " (use --force to replace)")
            continue
        shutil.copyfile(src, dst)
        print("wrote " + dst)
    return 0


def use_project(root):
    """Point build and contrast at a project's copy (DESIGN.md at its root, tokens in design/)."""
    global TOKENS, CSS, DESIGN_MD
    TOKENS = os.path.join(root, "design", "tokens.json")
    CSS = os.path.join(root, "design", "tokens.css")
    DESIGN_MD = os.path.join(root, "DESIGN.md")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--project", help="work on a project's copy made by init, instead of the system itself")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--check", action="store_true")
    c = sub.add_parser("contrast")
    c.add_argument("--json", action="store_true")
    c.add_argument("--all", action="store_true", help="list passing pairs too")
    pa = sub.add_parser("palette")
    pa.add_argument("--brand", required=True)
    pa.add_argument("--json", action="store_true")
    f = sub.add_parser("find")
    f.add_argument("--theme", choices=["light", "dark"])
    f.add_argument("--font")
    f.add_argument("--category")
    f.add_argument("--near", help="a hex colour; sorts by closeness of the site's accent")
    f.add_argument("--limit", type=int, default=15)
    r = sub.add_parser("ref")
    r.add_argument("host")
    r.add_argument("--out", default=os.path.join("docs", "design-reference"))
    r.add_argument("--from", dest="src", help="read a local copy instead of downloading (offline, tests)")
    i = sub.add_parser("init")
    i.add_argument("project")
    i.add_argument("--force", action="store_true")
    a = p.parse_args(argv)
    if a.project and a.cmd in ("build", "contrast", "palette"):
        use_project(a.project)
    return {"build": cmd_build, "contrast": cmd_contrast, "palette": cmd_palette, "find": cmd_find, "ref": cmd_ref, "init": cmd_init}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
