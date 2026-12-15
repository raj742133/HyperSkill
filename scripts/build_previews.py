#!/usr/bin/env python3
"""Draw the picture previews for the catalogue into site/live/previews/ (the videos come from capture_previews.mjs).

  build_previews.py [--only GROUP]

Generates, from scratch and without a network: before/after SVGs for the design tells, diagrams for the production concepts, mock-ups for
the site fixes and add-ons. The cards for the popular visual styles are kept as files in styles-popular/.
The Hyperfigure example screenshots need a browser and are made by render_pages.mjs. Standard library only.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import catalog_data as data  # noqa: E402
from preview_svg import *  # noqa: E402,F403
import preview_concepts as pc  # noqa: E402
import preview_tells as pt  # noqa: E402
import preview_ui as pu  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, ".."))
OUT = os.path.join(ROOT, "site", "live", "previews")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]


def write(group, name, svg):
    os.makedirs(os.path.join(OUT, group), exist_ok=True)
    with open(os.path.join(OUT, group, name + ".svg"), "w", encoding="utf-8") as f:
        f.write(svg)


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    def want(g): return only in (None, g)
    count = 0
    if want("tells"):
        for name, (b, g) in pt.TELLS.items():
            write("tells", name, pt.tell_svg(name, b, g)); count += 1
    if want("concepts"):
        for n, _, _, _ in [(c[0], 0, 0, 0) for c in data.CONCEPTS]:
            write("concepts", slug(n), pc.render(n, pc.V[n])); count += 1
    if want("fixes"):
        for n, _, _ in data.FIXES:
            write("fixes", slug(n), pu.render_fix(n)); count += 1
    if want("addons"):
        for n, _, _, _ in data.ADDONS:
            write("addons", slug(n), pu.render_addon(n)); count += 1
    print("wrote %d svg previews" % count)


if __name__ == "__main__":
    main()
