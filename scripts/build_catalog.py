#!/usr/bin/env python3
"""Build skills/hyperskill/catalog.json: everything a person can pick from, in one list the dashboard shows.

  build_catalog.py [--check]

Reads the bundled packs (every pack's skills, Impeccable's commands, Hyperfigure's examples) and the hand-written lists in
catalog_data.py. `--check` exits 1 when the committed file is out of date. Standard library only.
"""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import catalog_data as data  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, ".."))
OUT = os.path.join(ROOT, "skills", "hyperskill", "catalog.json")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]


def item(gid, name, desc, phase, mode, **kw):
    it = {"id": "%s/%s" % (gid, kw.pop("key", None) or slug(name)), "name": name, "desc": desc, "phase": phase, "mode": mode}
    it.update({k: v for k, v in kw.items() if v not in (None, "", [], False)})
    return it


def group(gid, title, source, blurb, mode, items, **kw):
    g = {"id": gid, "title": title, "source": source, "blurb": blurb, "mode": mode, "items": items}
    g.update(kw)
    return g


# ---------------------------------------------------------------- skills of every pack, Impeccable commands, Hyperfigure examples
def frontmatter(path):
    with open(path, encoding="utf-8") as f:
        text = f.read(4000)
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    out = {}
    if m:
        cur = None
        for line in m.group(1).splitlines():
            kv = re.match(r"^([\w-]+):\s*(.*)$", line)
            if kv:
                cur = kv.group(1)
                out[cur] = kv.group(2).strip().strip("'\"")
            elif cur and line.startswith(" "):
                out[cur] += " " + line.strip()
    return out


PACK_PHASES = {
    "impeccable": "product", "taste-skill": "product", "emil-skills": "product", "better-icons": "product",
    "slopmonster": "launch", "hyperframes": "launch", "watch": "research", "cloudflare-security-audit": "harden",
    "superpowers": "foundation", "ponytail": "foundation", "karpathy-skills": "plan",
}


def pack_skill_group():
    its = []
    paths = glob.glob(os.path.join(ROOT, "packs", "*", "skills", "*", "SKILL.md")) + \
        glob.glob(os.path.join(ROOT, "design-pack", "packs", "*", "skills", "*", "SKILL.md"))
    for path in sorted(paths, key=lambda p: os.sep.join(p.split(os.sep)[-4:])):  # one list, ordered by pack and skill wherever the pack lives
        parts = path.split(os.sep)
        pack, name = parts[-4], parts[-2]
        fm = frontmatter(path)
        desc = (fm.get("description") or "").strip()
        its.append(item("skills", "%s: %s" % (pack, fm.get("name") or name), desc[:260], PACK_PHASES.get(pack, "product"), "build", key="%s-%s" % (pack, name),
                        sub=pack, pack=pack, skill=name))
    return group("skills", "Skills inside the bundled packs", "hyperskill",
                 "Every skill that ships in packs/ and in the design pack (design-pack/packs/). Mark the ones you want Claude to use (the pack is pulled when its phase starts).", "build", its)


def impeccable_group():
    path = os.path.join(ROOT, "design-pack", "packs", "impeccable", "skills", "impeccable", "SKILL.md")
    its = []
    with open(path, encoding="utf-8") as f:
        for ln in f:
            m = re.match(r"^\| `([\w-]+)(?: \[[^`]*\])?[^`]*` \| (\w+) \| ([^|]+) \|", ln)
            if m and m.group(1) not in ("craft",):
                its.append(item("impeccable", m.group(1), m.group(3).strip(), "product", "build", key=m.group(1), sub=m.group(2), cmd="/impeccable " + m.group(1)))
    return group("impeccable", "Impeccable: design commands", "impeccable", "Commands you can have Claude run on the interface: critique, audit, polish, animate, harden and more.", "build", its)


def hyperfigure_group():
    its = []
    for d in sorted(glob.glob(os.path.join(ROOT, "skills", "hyperfigure", "examples", "*"))):
        if os.path.isdir(d):
            name = os.path.basename(d)
            its.append(item("figures", name.replace("-", " ").title(), "Worked example of an interactive isometric figure (skills/hyperfigure/examples/%s)." % name, "plan", "build", key=name))
    return group("figures", "Hyperfigure: worked figure examples", "hyperfigure",
                 "Figures Claude can build for explaining an idea; pick the ones that match what the product needs explained.", "build", its)


# ---------------------------------------------------------------- hand-written lists
PREVIEWS_DIR = os.path.join(ROOT, "site", "live", "previews")


def curated_groups():
    g = []
    g.append(group("tells", "Vibe-coded design tells to avoid", "hyperskill",
                   "Each one you select becomes a check in its phase: fix it or waive it with a reason before the phase can end.", "track",
                   [item("tells", n, "Instead: " + fix, ph, "track", key=slug(n), text="No \"%s\" in the design or copy. %s" % (n, fix), rec=True) for n, ph, fix in data.TELLS]))
    g.append(group("concepts", "Production concepts people forget", "hyperskill",
                   "Backend and infrastructure topics, with the phase each belongs in. Select what applies: each becomes a check to build it, or to write down why it is not needed yet. Core = nearly every app.", "track",
                   [item("concepts", n, d, ph, "track", key=slug(n), tier=t, sub={"core": "Core: nearly every app", "growth": "Growth: once real users arrive", "scale": "Scale: only at real scale"}[t],
                         text="%s: %s Build it, or record in docs/decisions why it is not needed yet." % (n, d), rec=t == "core") for n, ph, t, d in data.CONCEPTS]))
    g.append(group("fixes", "Site fixes", "hyperskill", "Tidy-ups that make a site feel finished. Each one you select becomes a check.", "track",
                   [item("fixes", n, d, ph, "track", key=slug(n), text="%s: %s" % (n, d), rec=True) for n, ph, d in data.FIXES]))
    g.append(group("addons", "Features to add to the site", "hyperskill", "Things Claude can add while keeping your design. Each one you select becomes a check.", "track",
                   [item("addons", n, d, ph, "track", key=slug(n), text="%s: %s" % (n, d), tags=[h] if h else [], rec=False) for n, ph, d, h in data.ADDONS]))
    g.append(group("styles-popular", "Popular visual styles (with build rules)", "hyperskill",
                   "The ten styles people ask for by name. Claude follows the rules in skills/hs-product/references/style-recipes.md for the one you pick: the recipe, the traps and the checks. One style per product: a pick here replaces an earlier pick.", "build",
                   [item("styles-popular", n, d, "product", "build", key=slug(n), exclusive="styles-popular", media={"kind": "svg", "src": "styles-popular/%s.svg" % slug(n)},
                         demo="styles-popular/%s.html" % slug(n) if os.path.exists(os.path.join(PREVIEWS_DIR, "styles-popular", slug(n) + ".html")) else None) for n, d in data.POPULAR_STYLES],
                   exclusive=True))  # one style per product
    g.append(group("selfhost", "Self-hosted building blocks", "hyperskill",
                   "Open-source services you can run yourself. Each one you select becomes a check with a clear 'done' and its licence caveat, so you choose with the facts in front of you. None is installed for you.", "track",
                   [item("selfhost", n, d, ph, "track", key=slug(n), sub=lab, text=t) for n, ph, lab, d, t in data.SELFHOST]))
    return g


PREVIEWS = os.path.join(ROOT, "site", "live", "previews")


def attach_media(groups):
    """Point each item at its picture or clip under site/live/previews, when one exists."""
    for g in groups:
        folder = g["id"]
        for it in g["items"]:
            key = it["id"].split("/", 1)[1]
            base = os.path.join(PREVIEWS, folder, key)
            rel = "%s/%s" % (folder, key)
            if os.path.exists(base + ".mp4"):
                it["media"] = {"kind": "video", "src": rel + ".mp4", "poster": rel + ".webp"}
            elif os.path.exists(base + ".svg"):
                it["media"] = {"kind": "svg", "src": rel + ".svg"}
            elif os.path.exists(base + ".webp"):
                it["media"] = {"kind": "image", "src": rel + ".webp"}


def build():
    groups = [impeccable_group(), pack_skill_group(), hyperfigure_group()] + curated_groups()
    seen = set()
    for g in groups:
        for it in g["items"]:
            assert it["id"] not in seen, "duplicate id " + it["id"]
            seen.add(it["id"])
    attach_media(groups)
    order = ["tells", "concepts", "fixes", "addons"]
    groups.sort(key=lambda g: (0 if g["id"] in order else 1, order.index(g["id"]) if g["id"] in order else 0))
    return {"_about": "Generated by scripts/build_catalog.py. Do not edit by hand.", "groups": groups}


def main():
    text = json.dumps(build(), indent=1, ensure_ascii=False) + "\n"
    if "--check" in sys.argv:
        try:
            with open(OUT, encoding="utf-8") as f:
                same = f.read() == text
        except OSError:
            same = False
        if not same:
            print("skills/hyperskill/catalog.json is out of date: run python3 scripts/build_catalog.py", file=sys.stderr)
            sys.exit(1)
        return
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(text)
    cat = json.loads(text)
    print("wrote catalog.json: %d groups, %d items" % (len(cat["groups"]), sum(len(g["items"]) for g in cat["groups"])))
    for g in cat["groups"]:
        print("  %-14s %4d  %s" % (g["id"], len(g["items"]), g["title"]))


if __name__ == "__main__":
    main()
