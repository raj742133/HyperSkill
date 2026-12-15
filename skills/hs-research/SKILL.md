---
name: hs-research
description: HyperSkill phase 0 - validate an idea before building. Researches the problem, users, alternatives and risks, and ends with a go / pivot / stop recommendation in docs/research.md. Use at the start of a new product, or when the user asks whether an idea is worth building.
---

# Phase 0 - Research

Goal: decide whether to build, and what the smallest valuable version is, **before** any code. Output: `docs/research.md` and a recorded go/pivot/stop decision.


**Slots:** run `hyperskill.py integrations phase research` and follow `hyperskill/references/integrations.md` for the providers it names.

## Owner decisions (ask, don't assume)

- Who is the first customer: individual, small team, or company? (this later decides the whole data model)
- What would make this a success in 6 months (revenue, users, learning)?
- Constraints: budget, solo vs team, regions, regulated data (health, finance, children)?

## Steps

1. **Frame the idea.** One paragraph: who, what painful job, what they do today. Restate it to the user and get a yes.
2. **Research in parallel.** Use the `deep-research` slot if installed (see `hyperskill/references/integrations.md`). When demand evidence is thin, `community-research` (last30days, opt-in) gathers what people said in the last 30 days with sources; treat it as evidence to weigh, not proof. `web-extraction` (Scrapling, opt-in) is for collecting public data in bulk within each site's terms, never for getting past bot protection. Otherwise use `hs-researcher` agents, one per angle. Run them one at a time unless the user has said parallel runs are fine: four at once can use up a usage limit quickly.
   - Alternatives and competitors (including spreadsheets and "do nothing")
   - Users and pain evidence (forums, reviews, job posts, communities)
   - Market size, pricing norms, and how competitors acquire customers
   - Legal / compliance / platform risk for this kind of product
   Each returns findings with **source URLs** and a confidence level. Instruct them to separate what a source says from what they infer.
3. **Synthesise** into `docs/research.md` using `references/research-template.md`. Keep claims tied to sources; mark anything unsourced as an assumption.
4. **Stress the idea.** List the 3-5 riskiest assumptions, and for each a cheap test (landing page, 5 interviews, a manual concierge version). Prefer tests that take days, not weeks.
5. **Critique.** Hand `docs/research.md` to the `hs-reviewer` agent (read-only, fresh context) and ask it to argue why this fails: weak evidence, a stronger alternative, a risk you played down. Put each objection in section 7 with your answer, or mark it open. If an answer needs new evidence, go back to step 2 for that point only. Repeat until a pass raises nothing new.
6. **Recommend** go / pivot / stop with reasons, plus a proposed v1 scope: the single workflow that must work, and a short list of what is out.
7. **Record the decision** with `hyperskill.py decide --title ... --choice go|pivot|stop --why ...` and ask the user to confirm it in the dashboard.
8. **Record the skill choices.** `hyperskill.py skills use deep-research --why ...` (say if you used the `hs-researcher` fallback) or `skills skip ... --why ...`. The phase does not advance while a core skill is undecided.

## Pitfalls

- Research that only confirms the idea. Actively search for why it would fail and who already tried.
- Invented numbers. Market sizes without a source are guesses; label them.
- Treating competitor marketing pages as evidence of demand.
- Scope creep: the output is a recommendation, not a spec (that's phase 1).

## Gate

Walk `hyperskill.py gate research`. Each check reads its own section of `docs/research.md` before it can pass, whether by `--pass` or `--run`:

| Check | What the file must show |
|---|---|
| `problem-statement` | Section 1 in your own words (who, the job, what they do today), not the template's prompts |
| `alternatives-mapped` | At least 3 rows in section 3; every row other than do nothing / spreadsheet / manual has a link |
| `user-evidence` | At least one row in section 2 with a link, or citing an interview note in the project (`docs/interviews/...`) |
| `risks-listed` | At least 3 rows in section 6, each with a cheapest test |
| `go-no-go` | Section 7 answers the critique, section 8 says go, pivot or stop, a research decision is recorded, and the user pressed Confirm |

`go-no-go` is the user's call: marking a person unavailable does not waive it. Only they can waive it, from the dashboard.
