---
name: hs-design
description: HyperSkill phase 2 - design the product after research and planning and before any build: a written direction, design tokens, mockups of the core screens, measured contrast and the owner's approval. Calls the HyperSkill design pack (hyperskill-design) when it is installed and falls back to the built-in design system guide when it is not. Use after the plan phase, or when the user wants a look, tokens or mockups before code.
---

# Phase 2 - Design (direction, tokens, screens)

Goal: decide how the product looks and feels **before** the foundation and product phases write code, so the build follows a design the owner approved instead of inventing one screen by screen. Output: `docs/design.md`, one tokens file, mockups in `docs/design/`, and the owner's approval. No product code yet.

HyperSkill stays the conductor here: this phase does not design anything itself. It hands the work to the design pack and keeps the gate.

## 1. Call the design pack

Run `hyperskill.py integrations resolve design-pack`.

- **It resolves to `hyperskill-design`** (the design pack plugin is installed): load the `hyperskill-design` skill and follow it. It says which of its skills to use for each gate item below (direction, tokens, mockups, critique, contrast, phone width, logo, brand board). The tokens come from the pack's design system, `hs-design-system`: the project gets its `DESIGN.md` and `design/tokens.css` from it, with the direction's values. Its advice ranks below the owner and below the gate, as for any external skill.
- **It does not resolve, but the pack is bundled** (`design-pack/` sits next to this plugin): offer it once. The owner either installs the plugin (`/plugin install hyperskill-design@hyperskill`) or pulls single skills for this phase only (`hyperskill.py skills pull hs-logo`, `impeccable`, `taste-skill` ...). Record the choice with `skills use|skip design-pack --why ...`.
- **Neither** (the owner said no, or the pack is not there): use the fallback below. The gate is the same either way.

## 2. Fallback (no design pack)

Work from `../hs-product/references/design-system.md`: "Direction before pixels", "Tokens", "Motion" and "Screen checklist". Resolve each other design slot on its own (`hyperskill.py integrations phase design`) and use what is installed; otherwise do it by hand:

1. Ask for 2-3 reference products or screenshots; never invent a look. Write the direction to `docs/design.md`.
2. Write the tokens (colour with roles, type scale, spacing, radius, motion) to one file the build will import. If only the design system can be pulled (`hyperskill.py skills pull hs-design-system`), start from it.
3. Mock up each core screen from `docs/system-design.md` as static HTML in `docs/design/`, with its empty and error state and a phone-width view.
4. Measure every text and focus colour pair (WCAG relative luminance; 4.5:1 text, 3:1 large text and focus rings) and record the ratios in `docs/design.md`.
5. Critique the mockups against the screen checklist, rank what you find, fix the blocking items.

## Owner decisions

- The direction: references, mood, density, how much motion.
- Brand: existing logo and colours, or new ones (the `logo-design` slot).
- Which screens get a mockup now; the rest follow the tokens in the product phase.

## Gate

`hyperskill.py gate design`. Evidence: `docs/design.md`, the tokens file, the mockup paths, the contrast output. `design-approved` is the owner's: ask them to press **Confirm** on it in the dashboard after they have looked at the mockups. A project with no user interface skips this phase with a reason (`hyperskill.py skip design --reason ...`).

## Hand-off

The product phase builds from `docs/design.md`, the tokens and the mockups instead of choosing a direction again. Video work for launch is not part of this phase.
