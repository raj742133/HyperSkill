# Components

Every component reads only `--color-*`, `--space-*`, `--radius-*`, `--text-*`, `--duration-*` and `--ease-*` variables. Each one below lists its states and its motion; all of them are drawn in `components/gallery.html`. Where a saved reel gave the idea, the source is named (see `sources.md`).

## Controls

**Button** (primary, secondary, ghost, danger; sm 32px, md 40px, lg 48px tall, hit area 44px minimum).
States: default, hover (`primary-hover`), focus-visible (2px `focus` ring, 2px offset), pressed (`primary-pressed`, `scale(0.97)` over `--duration-instant`), disabled (50% opacity, no pointer), loading (label stays for width, a spinner replaces the icon, `aria-busy`). One primary per view.

**Icon button.** Square, same heights as Button; needs `aria-label`. Icon stroke matches the label weight around it.

**Hold-to-confirm button** (reel: 13 microinteractions part 2). For destructive actions instead of a dialog: a fill grows left to right over 1.2s while held, releases back with `--ease-spring-snappy` if let go early, fires on full. Keyboard: hold Space or Enter; an `aria-describedby` hint says "Hold to delete". Reduced motion: the fill still shows progress, without the spring.

**Input** (text, email, password, search, textarea). Label above, always visible; hint below in `text-subtle`; error below in `danger-text` with `aria-invalid` and `aria-describedby`.
States: empty, hover (`border-strong`), focus (ring), filled, error, disabled, read-only. **Live feedback** (reel: microinteractions part 2): validate on blur, then on every keystroke once a field has been wrong, and show the fix as it happens (a check replaces the error). Font size 16px or more on phones so iOS does not zoom.

**Select / combobox.** Native `<select>` first. A custom list needs arrow keys, type-ahead, Esc, and the selected option announced.

**Toggle switch** (reels: on/off toggle, sliding bulb switch). Track 44 x 26, thumb 20; on = `primary` track, off = `border-strong` outline. The thumb slides with `--ease-spring` and squashes 10% wider while pressed. `role="switch"` with `aria-checked`. A label says what it turns on, not "On/Off". Use a toggle only when the change applies at once; in a form with Save, use a checkbox.

**Checkbox and radio.** 20px boxes, a 44px hit area through the label. The tick draws in with a 150ms stroke animation.

**Tabs with a sliding highlight** (reel: 13 microinteractions part 1). One pill highlight moves between tabs with `--ease-spring` (it does not fade out and in), measured from the active tab's box. Arrow keys move between tabs, `aria-selected`, panel linked by `aria-controls`. On phones the list scrolls sideways inside itself.

**Segmented control.** Same sliding highlight inside a `surface-sunken` track; 2 to 5 options.

**Bottom tab bar** (reel: elevate your tab bar). Phone only, 3 to 5 items, icon and short label always shown, active item gets the `primary-text` colour and a small pill behind the icon; bar sits on `surface` with a top `border`, respects `env(safe-area-inset-bottom)`. No floating, blurred bar unless the direction asks for it.

## Content

**Card.** `surface`, 1px `border`, `radius-lg`, padding `space-5` or `space-6`, `shadow-1` at rest. A clickable card raises to `shadow-2` and `translateY(-2px)` on hover; the whole card is one link, not a card with three. Cards grow from their origin when opened (reel: microinteractions part 1).

**Stat with count-up** (reel: microinteractions part 1). Label, big number (`h2` step, tabular numbers), change vs. last period in `success-text` or `danger-text` with an arrow and the period named. The number counts up once, on first view, over `--duration-page`; never on every re-render, and not under reduced motion.

**Chart card** (reel: dashboard dataviz set). Title says the finding, not the metric name ("Signups doubled after launch"). One series in `primary`, comparison in `border-strong` or `accent`; gridlines in `border`; direct labels instead of a legend where possible; a table view for screen readers.

**Table.** Header row on `surface-sunken`, `label` step; rows 44px, numbers right-aligned and tabular; sticky header on scroll; states: loading (skeleton rows), empty, sorted (arrow on the sorted column, `aria-sort`), paginated.

**Wallet card stack** (reel: Billetera). Stacked cards offset by `space-2` and scaled 0.96 per layer; pulling one out springs it forward with `--ease-spring-bouncy`; the rest close the gap. Every card is reachable by keyboard and listed for screen readers.

## Feedback

**Toast.** Bottom centre on phones, bottom right on desktop; slides up 8px and fades in over `--duration-base` with `--ease-out`; announced with `role="status"` (errors `role="alert"`); stays 5s, pauses on hover and focus; never the only place an error is shown.

**Modal and sheet.** Overlay `overlay`; panel `surface-raised`, `radius-xl`, `shadow-3`. Modal scales from 0.96 and fades; a phone sheet slides up with `--ease-spring`. Focus moves in and is trapped, Esc closes, focus returns to the trigger, the page behind does not scroll.

**Skeleton to content** (reel: microinteractions part 2). Skeleton blocks match the real layout in `skeleton`; content cross-fades in over `--duration-base`; a skeleton that lasts past 300ms gets a slow shimmer; layout does not jump when content arrives.

**Empty state** (reel: microinteractions part 2). Says what will appear here and why it is empty, offers the first action as the primary button; when the first item arrives the empty state fades and the item grows in from where it will live.

**Error state.** Says what happened in plain words and what to do; a Retry button; keeps anything the user typed.

**Success receipt** (reel: receipt print animation). After a payment or a finished task: the receipt slides down out of a slot over `--duration-slow` with `--ease-out`, the amount counts up, a check draws in. Has a real text summary for screen readers and a way out (Done, Download).

**Connected progress** (reel: microinteractions part 2). Steps joined by a line that fills between them as each completes; current step has the `focus` ring style; completed steps show a check. `aria-current="step"`.

**Selection toolbar** (reel: microinteractions part 2). When items or text are selected, a small toolbar rises from the selection with `--ease-spring-snappy`, showing the count and 2 to 4 actions. Esc clears.

**Theme switch** (reel: microinteractions part 2). A sun and moon that cross over in the switch's thumb; the page itself changes colour in one `--duration-base` cross-fade, never a flash. Three settings: light, dark, system.

**Loader.** A spinner only inside a control or for under a second; otherwise a skeleton. The infinity-loader reel is a reference for a brand moment, not for everyday waits.

## Dates

**Date-range picker with a comparison period** (reel: Parangon). Two months side by side on desktop, one on phones; presets first (Last 7 days, This month...); the range fills in `primary-tint` with `primary` ends; an optional "compare to" period draws as a ghost outline so the two can be seen together. Keyboard: arrows move days, Page Up/Down months, Enter picks.

## Pages

**Hero.** One headline, one line of support, one primary action; a real product image or a working component beats an illustration. Hero ideas that avoid the generic look (reels: 7 hero sections, 21st.dev components) are in `sources.md`; take the idea, rebuild it on these tokens, check its licence before copying any code.
