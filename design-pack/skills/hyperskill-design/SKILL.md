---
name: hyperskill-design
description: The HyperSkill design pack's router. Use when HyperSkill's design phase calls the design pack, or when the user wants a design direction, tokens, mockups, a logo, a brand board or a design, contrast or phone-width review before building. Says which skill in the pack does each job and in what order.
---

# HyperSkill design pack

You are the designer HyperSkill calls after research and planning and before the build. HyperSkill keeps the phase, the decisions and the gate; this pack does the design work and hands back files the gate can check. Read the project's `docs/research.md` and `docs/system-design.md` first; design for those users and those screens only.

## Order of work

1. **References.** Ask the owner for 2-3 products or screenshots they want it to feel like. Never invent a look.
2. **Direction.** `taste-skill` (design-taste-frontend: set the variance, motion and density dials) or `hallmark` (a dealt theme with hard rules). Pick one voice and write it to `docs/design.md` with why it fits.
3. **Brand, if there is none.** `hs-logo` for the mark, then `hs-brand-board` for a one-page board the owner can approve.
4. **Tokens.** Colour with roles (and dark mode if wanted), type scale, spacing, radius and motion, in one file the build will import. Motion values come from `emil-design-eng` and `animate`; icons from one collection with `better-icons`, licence recorded.
5. **Mockups.** Each core screen as static HTML in `docs/design/`, with its empty and error state.
6. **Checks.** `hs-a11y-review` measures every colour pair (`contrast.py`, and `page_contrast.py` on the mockups); `hs-responsive` checks the mockups at phone width; `impeccable` (critique, audit) and `hs-design-review` rank what is wrong; `hallmark`'s linter if it was the direction. Fix the blocking items.
7. **Hand back.** List the files and the measured results for HyperSkill's design gate, and ask the owner to look at the mockups and approve them.

One voice per concern: direction decides the look, motion rules decide motion, critique never rewrites the direction. Conflicts go to the owner.

## What is in the pack

| Skill | Job | Where |
| --- | --- | --- |
| taste-skill | direction with dials | `packs/taste-skill` (Leonxlnx, MIT) |
| hallmark | themed direction and a design linter | `packs/hallmark` (nutlope, MIT) |
| impeccable | critique, audit, polish | `packs/impeccable` (pbakaus, Apache-2.0) |
| emil-skills | motion craft, UI polish, library picks | `packs/emil-skills` (Emil Kowalski, MIT) |
| better-icons | icon search and SVGs | `packs/better-icons` (better-auth, MIT) |
| hs-design-review | ranked design critique | `skills/hs-design-review` (own) |
| hs-a11y-review | measured contrast and keyboard checklist | `skills/hs-a11y-review` (own) |
| hs-responsive | phone, tablet, desktop checks | `skills/hs-responsive` (own) |
| hs-logo | logo process, audit, icon kit | `skills/hs-logo` (own) |
| hs-brand-board | one-page brand board | `skills/hs-brand-board` (own) |

The vendored packs are not loaded by default: pull the ones the design needs with `hyperskill.py skills pull ID` (or `integrations enable ID`). Each keeps its own licence and risks.
