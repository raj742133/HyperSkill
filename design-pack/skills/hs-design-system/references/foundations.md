# Foundations: colour, type, motion

## Colour

- **Roles, light and dark.** Page `background`, `surface` (cards, panels), `surface-sunken` (wells, table heads), `surface-raised` (menus, dialogs). Text in three strengths. Brand: `primary` with hover, pressed, tint and a `primary-text` for links. One `accent`. Four statuses, each with a fill, `on-*`, `*-tint` and `*-text`. `focus`, `overlay`, `skeleton`.
- **60/30/10** (reel: three product pages in three palettes). Neutrals carry the page; the brand is what you click.
- **Golden-ratio palette from one colour** (reel: thedzianis). Accent = brand hue turned -137.5 degrees at 95% brightness; tint = saturation x 0.382; deep = brightness x 0.382. `ds.py palette --brand HEX` does this, then pushes each role just far enough to pass contrast in both themes, and lists anything that still fails.
- **Premium palettes** (reels: classy colour palettes, colour combos). Deep, slightly greyed hues (royal blue, wine, plum, forest) on warm off-white read as expensive; pure saturated hues on pure white read as a template. The default neutrals are warm for that reason.
- **Dark mode is its own palette,** not an inversion: lighter, less saturated brand; surfaces step up in lightness for depth; text is off-white.
- **Measure, never eyeball.** `ds.py contrast` for the tokens; `hs-a11y-review` (`contrast.py`, `page_contrast.py`) for the built pages.

## Type

- Scale 1.25 from 16px: caption 12, label/body-sm 14, body 16, body-lg 18, h4 20, h3 25, h2 to 39, h1 to 49, display to 61 (h2, h1, display are fluid with `clamp()`).
- Families are roles: `--font-sans`, `--font-display`, `--font-mono`. The defaults (Geist, Geist Mono) are placeholders the direction replaces; Taste skill and Hallmark both flag one typeface on every generated page as a tell, so pick per product.
- Line height falls as size rises (1.55 body, 1.05 display). Tracking tightens on big type, loosens slightly on small caps and captions.
- Style vocabulary for prompts and for the direction (reel: graphic design style keywords): skeuomorphism, neumorphism, glassmorphism, claymorphism, brutalism, Swiss, editorial, bento, Y2K, minimal, maximal. Name the style in `docs/design.md`; the tokens carry it out.

## Motion

- **Why iOS feels good** (reel: justinbuilds.mov): things move on springs, not timed curves, so they keep velocity from your finger and settle instead of stopping; interruptions retarget from where the thing is. The tokens ship three springs (`spring`, `spring-snappy`, `spring-bouncy`) as CSS `linear()` curves sampled from a damped spring, with matching durations. In JS (Motion, Anime.js) use the same response and damping from `tokens.json`.
- **Durations:** instant 90ms (press), fast 150ms (hover, small fades), base 220ms (most UI), slow 320ms (panels), page 450ms (route changes, count-ups). Exits are about 30% faster than entrances.
- **Twenty-four microinteractions** (reels: 13 microinteractions parts 1 and 2), as a menu, not a quota: spring physics on controls; a sliding tab highlight; count-up numbers; cards that grow from their origin; an animated theme switch; connected progress; skeleton to content; live input feedback; elastic overscroll; swipe to act; hold to confirm; a toolbar for selections; a particle burst for a real win; stacking for multi-select; an empty state that hands over to the first item. Pick the few that explain this product; the rest is noise.
- **Rules from Emil Kowalski's skills** (in this pack): animate transform and opacity, never layout; nothing over 500ms in everyday UI; no animation on things that happen hundreds of times a day; respect reduced motion.
- **Libraries.** CSS first. For sequences and scroll: Motion or Anime.js (reel: Anime.js engine). For an anime-style playful set: Sakuga VFX (reel; MIT, shadcn CLI). Pick one per project and record it.
