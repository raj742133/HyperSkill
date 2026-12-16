# Polish pass

Run before the design gate and again before the product gate, on screenshots at 375px and desktop, light and dark.

1. **Edges.** Align everything to as few vertical lines as possible; one stray edge reads as a mistake (reel: UI polish checklist).
2. **Borders.** Use the alpha `border` tokens, not a fixed grey, so they sit right on every surface (reel: 10 more design hacks).
3. **Icons.** One set (`better-icons` picks it), stroke width matched to the weight of the text beside it, optically centred in buttons, sized to the line height (reel: 10 more design hacks).
4. **Spacing.** Every gap is a `--space-*` step; inner gaps smaller than outer gaps; no element touches a card edge.
5. **Type.** Only scale steps; no orphan word on a headline's last line (`text-wrap: balance` on headings, `pretty` on body); numbers tabular where they change.
6. **States.** Hover, focus, pressed, disabled, loading, empty, error, success exist for everything on screen.
7. **Nested radius.** Inner radius = outer radius minus padding.
8. **Dark mode.** No pure black page, no black shadows, no logo that vanishes.
9. **Motion.** One easing family per screen, nothing that moves without a reason, reduced motion checked.
10. **AI-slop tells.** Run `impeccable` (audit) and, when Hallmark set the direction, its linter; Taste skill's `references/tells.md` lists the patterns. Fix before asking the owner to look.
