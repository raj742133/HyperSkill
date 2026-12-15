# HyperSkill design pack (`hyperskill-design`)

The design skills that used to sit inside HyperSkill, moved into their own plugin. HyperSkill stays the orchestrator: after research and planning, and before any build, its **design phase** (`skills/hs-design`) calls this pack for the direction, tokens, mockups and design checks, then holds the gate. Without the pack, HyperSkill falls back to its built-in design guide (`skills/hs-product/references/design-system.md`).

Install: `/plugin install hyperskill-design@hyperskill` (same marketplace as HyperSkill), or pull single skills into one project with `hyperskill.py skills pull ID`.

## What moved here

| Item | Was | Now | Why it is design |
| --- | --- | --- | --- |
| Impeccable | `packs/impeccable` | `packs/impeccable` | critique, audit, polish of UI |
| Taste skill | `packs/taste-skill` | `packs/taste-skill` | design direction |
| Emil Kowalski's skills | `packs/emil-skills` | `packs/emil-skills` | motion and UI polish (also answers `ui-library-choice` in plan) |
| Hallmark | `packs/hallmark` | `packs/hallmark` | themed design direction and a design linter |
| Better Icons | `packs/better-icons` | `packs/better-icons` | icons for the screens |
| hs-design-review | `skills/hs-design-review` | `skills/hs-design-review` | ranked design critique |
| hs-brand-board | `skills/hs-brand-board` | `skills/hs-brand-board` | brand board |
| hs-logo | `skills/hs-logo` | `skills/hs-logo` | logo process and kit |
| hs-responsive | `skills/hs-responsive` | `skills/hs-responsive` | phone and tablet layout checks |
| hs-a11y-review | `skills/hs-a11y-review` | `skills/hs-a11y-review` | measured contrast, focus and keyboard checklist |

`skills/hyperskill-design` is new: the router HyperSkill loads, which says which skill does each job.

## What stayed in HyperSkill, and why

- **Hyperfigure** (`skills/hyperfigure`): explainer figures for ideas and architecture in plan and launch, not the product's own UI.
- **Diagram Design** (`packs/diagram-design`): architecture and flow diagrams for the plan phase.
- **Sitewright** (`packs/sitewright`): generates a working site and backend, so it is a build and scaffold tool, chosen in plan.
- **SlopMonster, Humanizer**: copy review, not visual design.
- **HyperFrames, watch, hs-watch**: video, handled by the separate video work for launch.
- **UI UX Pro Max** (`packs/ui-ux-pro-max`): left out of this pack on purpose and **proposed for removal**. It still answers `design-system-generation` and feeds the dashboard's style and font catalogue (`scripts/build_catalog.py`, `build_previews.py`, `fetch_font_css.py`), so removing it needs those replaced first.

## Licences

The pack's own skills are MIT, like HyperSkill. Each vendored pack keeps its upstream licence and a `NOTICE.md` with the commit it was copied from; `packs/manifest.json` lists them and `scripts/vendor_packs.py` rebuilds them.
