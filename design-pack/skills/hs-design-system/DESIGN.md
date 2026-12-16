---
version: alpha
name: HyperSkill design system
description: "HyperSkill's own design system: role-based colour (light and dark), a 1.25 type scale, a 4px spacing grid, springs for motion and specs for every core component. Directions replace values, never roles."
colors:
  background: "#FBFAF7"
  surface: "#FFFFFF"
  surface-sunken: "#F3F2EE"
  surface-raised: "#FFFFFF"
  text: "#16161A"
  text-muted: "#4E4E57"
  text-subtle: "#66666F"
  border: "#16161A1A"
  border-strong: "#16161A80"
  primary: "#2B45D8"
  primary-hover: "#2239BC"
  primary-pressed: "#1B2F9E"
  on-primary: "#FFFFFF"
  primary-tint: "#E8ECFD"
  primary-text: "#2339B8"
  accent: "#C9D63B"
  on-accent: "#16161A"
  success: "#17804B"
  on-success: "#FFFFFF"
  success-tint: "#E3F4EA"
  success-text: "#126A3E"
  warning: "#F2B13A"
  on-warning: "#16161A"
  warning-tint: "#FDF1DA"
  warning-text: "#7A4F00"
  danger: "#C8312F"
  on-danger: "#FFFFFF"
  danger-tint: "#FBE6E5"
  danger-text: "#A52725"
  info: "#1F6FB8"
  on-info: "#FFFFFF"
  info-tint: "#E4EFF9"
  info-text: "#195C99"
  focus: "#2B45D8"
  overlay: "#16161A66"
  skeleton: "#16161A12"
colors-dark:
  background: "#0E0E11"
  surface: "#16161A"
  surface-sunken: "#09090B"
  surface-raised: "#1E1E23"
  text: "#F2F2F4"
  text-muted: "#B2B2BB"
  text-subtle: "#94949E"
  border: "#FFFFFF1A"
  border-strong: "#FFFFFF73"
  primary: "#8C9CFF"
  primary-hover: "#A3B0FF"
  primary-pressed: "#7486F5"
  on-primary: "#0E0E11"
  primary-tint: "#1D2246"
  primary-text: "#A9B5FF"
  accent: "#D7E356"
  on-accent: "#0E0E11"
  success: "#46C483"
  on-success: "#0E0E11"
  success-tint: "#10291C"
  success-text: "#6BD69D"
  warning: "#F5C05A"
  on-warning: "#0E0E11"
  warning-tint: "#2E2210"
  warning-text: "#F7CB74"
  danger: "#FF7A75"
  on-danger: "#0E0E11"
  danger-tint: "#341414"
  danger-text: "#FF9A96"
  info: "#6CB0F0"
  on-info: "#0E0E11"
  info-tint: "#0F2438"
  info-text: "#8DC3F5"
  focus: "#A3B0FF"
  overlay: "#000000A6"
  skeleton: "#FFFFFF14"
typography:
  display:
    fontFamily: Geist
    fontSize: "clamp(2.5rem, 1.6rem + 3.6vw, 3.815rem)"
    fontWeight: 650
    lineHeight: 1.05
    letterSpacing: "-0.03em"
  h1:
    fontFamily: Geist
    fontSize: "clamp(2rem, 1.5rem + 2vw, 3.052rem)"
    fontWeight: 650
    lineHeight: 1.1
    letterSpacing: "-0.025em"
  h2:
    fontFamily: Geist
    fontSize: "clamp(1.6rem, 1.3rem + 1.2vw, 2.441rem)"
    fontWeight: 650
    lineHeight: 1.15
    letterSpacing: "-0.02em"
  h3:
    fontFamily: Geist
    fontSize: "1.563rem"
    fontWeight: 650
    lineHeight: 1.25
    letterSpacing: "-0.015em"
  h4:
    fontFamily: Geist
    fontSize: "1.25rem"
    fontWeight: 500
    lineHeight: 1.35
    letterSpacing: "-0.01em"
  body-lg:
    fontFamily: Geist
    fontSize: "1.125rem"
    fontWeight: 400
    lineHeight: 1.6
    letterSpacing: "0"
  body:
    fontFamily: Geist
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.55
    letterSpacing: "0"
  body-sm:
    fontFamily: Geist
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "0"
  label:
    fontFamily: Geist
    fontSize: "0.875rem"
    fontWeight: 500
    lineHeight: 1.3
    letterSpacing: "0.005em"
  caption:
    fontFamily: Geist
    fontSize: "0.75rem"
    fontWeight: 500
    lineHeight: 1.4
    letterSpacing: "0.01em"
  code:
    fontFamily: Geist Mono
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "0"
rounded:
  sm: 6px
  md: 10px
  lg: 16px
  xl: 24px
  pill: 999px
spacing:
  "0": 0
  "0.5": 2px
  "1": 4px
  "2": 8px
  "3": 12px
  "4": 16px
  "5": 20px
  "6": 24px
  "8": 32px
  "10": 40px
  "12": 48px
  "16": 64px
  "20": 80px
  "24": 96px
motion:
  instant: 90ms
  fast: 150ms
  base: 220ms
  slow: 320ms
  page: 450ms
  ease-standard: "cubic-bezier(0.2, 0, 0, 1)"
  ease-out: "cubic-bezier(0.16, 1, 0.3, 1)"
  ease-in: "cubic-bezier(0.7, 0, 0.84, 0)"
  ease-in-out: "cubic-bezier(0.65, 0, 0.35, 1)"
---

# HyperSkill design system

The design system every HyperSkill front end starts from. The token block above is generated from `tokens/tokens.json` (`scripts/ds.py build`); the build imports `tokens/tokens.css`. Agents: follow this file for every UI change.

**Roles are fixed, values are not.** A project's direction (Taste skill or Hallmark, in the design phase) replaces colour, font, radius and motion *values*. It never renames, drops or adds roles, so every component spec below keeps working.

## Rules

1. **60 / 30 / 10.** About 60% neutral page (`background`), 30% surfaces and text (`surface*`, `text*`), 10% `primary`, and the 10% is what you click. `accent` is rarer still: one highlight, a chart series, a badge. Never two brand colours fighting for the same job.
2. **Colour by role, never by hex.** Components read `--color-*` variables only. Status always pairs a fill with its `on-*` text, or a `*-tint` background with its `*-text`. Every pair in `ds.py contrast` passes (4.5:1 text, 3:1 controls and focus) in light and dark, and must keep passing after any change.
3. **Borders are alpha.** `border` and `border-strong` are the text colour at low opacity, so they sit right on any surface and in both themes. Hairlines are 1px.
4. **One type scale.** Eleven steps on a 1.25 ratio from a 16px body; display, h1 and h2 are fluid. Use the steps, never a one-off size. Three weights: 400, 500, 650. Headings get negative tracking, captions slightly positive. Body text lines stay under `--prose-max` (68ch). Numbers that change get `font-variant-numeric: tabular-nums`.
5. **4px grid.** Spacing comes from `--space-*` only. Related things sit closer than unrelated ones; a group's inner gap is at most half its outer gap.
6. **Radius nests.** An inner corner = outer radius minus the padding between them. Pills (`--radius-pill`) are for chips, toggles and tab highlights, not for cards.
7. **Depth is quiet.** Three shadow levels in light; in dark, depth comes from a lighter surface plus a 1px light edge, not from black shadows.
8. **Motion explains, then gets out of the way.** Interface moves use `--duration-fast`/`--duration-base` with `--ease-out`; anything that follows a finger or settles into place uses a spring (`--ease-spring` with `--duration-spring`). Animate `transform` and `opacity` only. Under reduced motion every move becomes a short fade (`--motion-distance: 0`).
9. **Every state is designed.** Loading (skeleton shaped like the content), empty (says what goes here and offers the first action), error (says what happened and offers a retry), success. Controls: default, hover, focus-visible, pressed, disabled, loading.
10. **Focus is always visible.** A 2px `--color-focus` outline offset by 2px, never removed, never the same as the border.
11. **Touch targets are 44px** at least, even when the visible control is smaller.
12. **Polish pass before hand-off:** align edges to as few lines as possible, match icon stroke width to the text weight beside it, optical-centre icons in buttons, no stray one-off value. See `references/polish.md`.

## Components

Specs, states and motion for each are in `references/components.md`; every one of them is drawn, in every state, light and dark, in `components/gallery.html`.

Button, icon button, hold-to-confirm button, input with live feedback, select, toggle switch, checkbox and radio, tabs with a sliding highlight, segmented control, bottom tab bar, card, stat with count-up, chart card, table, date-range picker with a comparison period, toast, modal and sheet, skeleton-to-content, empty state, error state, success receipt, connected progress steps, selection toolbar, theme switch.

## Do not

- Gradients as a substitute for hierarchy, glass on everything, rows of identical cards with emoji icons.
- Purple-to-blue "AI" gradients, centred everything, three-column feature grids by default.
- Invented numbers, logos or testimonials. Mark placeholders as placeholders.
- A second icon set, a second easing curve per screen, a colour outside the tokens.
