"""What the research gate reads in docs/research.md before a check can pass.

Before this, any research check passed with a sentence that named docs/research.md, even when the file was empty or still the
template. Now each check looks at its own section of the file, whichever way it is recorded (--pass or --run):

  problem-statement    section 1 (Problem and user) has text of its own, not the template's prompts
  alternatives-mapped  section 3 (Alternatives) has at least 3 rows, and every row other than do-nothing / spreadsheet / manual has a link
  user-evidence        section 2 (Evidence of demand) has at least one row with a link, or one that cites an interview note in the project
  risks-listed         section 6 (Riskiest assumptions) has at least 3 rows, each with a cheapest test filled in
  go-no-go             section 7 (Critique) answers the case against, section 8 (Recommendation) says go, pivot or stop,
                       and the call is recorded with `hyperskill.py decide` in the research phase

Headings are found by their words, not their numbers, so a reordered file still works. Standard library only.
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "skills", "hs-research", "references", "research-template.md")
DOC = os.path.join("docs", "research.md")
URL = re.compile(r"https?://[^\s|)>\]]+")
NO_SOURCE_OK = re.compile(r"do[\s-]*nothing|spreadsheet|excel|google sheets|pen and paper|paper|manual|status quo|nothing", re.I)
VERDICT = re.compile(r"\b(go|pivot|stop|no[\s-]?go)\b", re.I)
SECTIONS = {  # check id -> words that find its heading
    "problem": ("problem",),
    "evidence": ("evidence", "demand"),
    "alternatives": ("alternative", "competitor"),
    "risks": ("riskiest", "assumption"),
    "critique": ("critique", "case against", "devil"),
    "recommendation": ("recommendation", "verdict"),
}


def _template_lines():
    try:
        with open(TEMPLATE, encoding="utf-8") as f:
            return {ln.strip() for ln in f if ln.strip()}
    except OSError:
        return set()


def sections(text):
    """{lowercased heading: body} for every `## ` heading."""
    out, cur, buf = {}, None, []
    for line in text.splitlines():
        m = re.match(r"^##\s+(.*)$", line)
        if m:
            if cur is not None:
                out[cur] = "\n".join(buf)
            cur, buf = m.group(1).strip().lower(), []
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        out[cur] = "\n".join(buf)
    return out


def find(secs, key):
    words = SECTIONS[key]
    for head, body in secs.items():
        if any(w in head for w in words):
            return body
    return None


def own_lines(body, template):
    """Lines the author wrote: not blank, not a table rule, not a line copied from the template, not a placeholder."""
    keep = []
    for ln in (body or "").splitlines():
        s = ln.strip()
        if not s or s in template or re.fullmatch(r"\|?[\s|:-]+\|?", s) or re.fullmatch(r"_.*_", s):
            continue
        if re.fullmatch(r"[-*]\s*", s) or "<" in s and ">" in s and len(re.sub(r"<[^>]*>", "", s).strip(" -*#:")) < 3:
            continue
        keep.append(s)
    return keep


def rows(body, template):
    """Data rows of the first table in a section: cells, with the header and the rule row left out and empty rows dropped."""
    out, seen_header = [], False
    for ln in (body or "").splitlines():
        s = ln.strip()
        if not s.startswith("|"):
            if seen_header and out:
                break
            continue
        if re.fullmatch(r"\|?[\s|:-]+\|?", s):
            continue
        if not seen_header:
            seen_header = True
            continue
        if s in template:
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if any(cells):
            out.append(cells)
    return out


def _cites_note(root, cell_text):
    """An interview or call note in the project that is not empty."""
    for m in re.finditer(r"[\w./-]+\.(?:md|txt|pdf)", cell_text):
        p = os.path.join(root, m.group(0))
        if os.path.isfile(p) and os.path.getsize(p) > 0:
            return True
    return False


def problems(root, item, st=None):
    """Why `item` cannot pass yet, as a list of sentences. Empty means the file backs the check. Unknown items return []."""
    if item not in ("problem-statement", "alternatives-mapped", "user-evidence", "risks-listed", "go-no-go"):
        return []
    path = os.path.join(root, DOC)
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return ["docs/research.md does not exist yet: write it from skills/hs-research/references/research-template.md"]
    if not text.strip():
        return ["docs/research.md is empty"]
    secs, tpl = sections(text), _template_lines()
    out = []
    if item == "problem-statement":
        body = find(secs, "problem")
        words = sum(len(x.split()) for x in own_lines(body, tpl))
        if body is None:
            out.append("docs/research.md has no 'Problem and user' section")
        elif words < 25:
            out.append("the 'Problem and user' section says too little of its own (%d words; write who, the job, and what they do today)" % words)
    elif item == "alternatives-mapped":
        body = find(secs, "alternatives")
        rs = rows(body, tpl)
        if body is None:
            out.append("docs/research.md has no 'Alternatives' section")
        elif len(rs) < 3:
            out.append("the 'Alternatives' table has %d row%s; it needs at least 3 (one may be do nothing / a spreadsheet)" % (len(rs), "" if len(rs) == 1 else "s"))
        else:
            unsourced = [r[0] for r in rs if not URL.search(" ".join(r)) and not NO_SOURCE_OK.search(r[0])]
            if unsourced:
                out.append("these alternatives have no source link: %s" % ", ".join(unsourced[:5]))
    elif item == "user-evidence":
        body = find(secs, "evidence")
        rs = rows(body, tpl)
        if body is None:
            out.append("docs/research.md has no 'Evidence of demand' section")
        elif not any(URL.search(" ".join(r)) or _cites_note(root, " ".join(r)) for r in rs):
            out.append("the 'Evidence of demand' table has no row with a link or an interview note in the project; reasoning alone is not evidence")
    elif item == "risks-listed":
        body = find(secs, "risks")
        rs = rows(body, tpl)
        if body is None:
            out.append("docs/research.md has no 'Riskiest assumptions' section")
        elif len(rs) < 3:
            out.append("the 'Riskiest assumptions' table has %d row%s; list at least 3" % (len(rs), "" if len(rs) == 1 else "s"))
        else:
            untested = [r[0] for r in rs if len(r) < 3 or not r[2]]
            if untested:
                out.append("these risks have no cheapest test: %s" % ", ".join(untested[:5]))
    elif item == "go-no-go":
        crit = find(secs, "critique")
        if crit is None or sum(len(x.split()) for x in own_lines(crit, tpl)) < 15:
            out.append("the 'Critique' section is missing or too thin: argue the case against before recommending (the hs-reviewer agent can do it)")
        rec = find(secs, "recommendation")
        if rec is None or not VERDICT.search(" ".join(own_lines(rec, tpl))):
            out.append("the 'Recommendation' section does not say go, pivot or stop")
        if st is not None and not any(d.get("phase") == "research" for d in st.get("decisions", [])):
            out.append("no decision is recorded for the research phase: run `hyperskill.py decide --title ... --choice go|pivot|stop --why ...`")
    return out
