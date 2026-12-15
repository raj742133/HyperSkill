---
name: hs-launch
description: HyperSkill phase 7 - go-live audit - runs the pre-launch checklist, publishes legal pages, checks launch claims and asset licences, and hands any promo video to the owner's separate video skill when it is installed. Use when preparing a launch or doing a final pre-launch audit.
---

# Phase 7 - Launch (go-live audit)

Goal: confirm nothing was forgotten before real users arrive, and tell the truth about the product.


**Slots:** run `hyperskill.py integrations phase launch` and follow `hyperskill/references/integrations.md` for the providers it names.

## Go-live audit
Work through `references/prelaunch.md`. Every unticked item is either fixed or waived with a reason. Publish terms of service and a privacy policy (have the owner or counsel review; do not present generated legal text as legal advice).

### Launch copy
Landing text, README, store listing and announcement copy go through the `copy-review` slot. Every claim maps to a real feature or number. **Never** invent metrics, testimonials, customers or features.

## Promo video (hand-off, not part of this phase)
HyperSkill does not make videos. Run `hyperskill.py integrations resolve promo-video`:
- **The owner's video skill is installed:** offer to hand it the promo work. Give it the brief: real screenshots (via the `browser-verify` slot, saved under `launch/screenshots/`), the three things the product does best, the real numbers, the call to action, and the honesty rule above. Its rendering, checks and licences are its own; bring back only the final video's path and its licence list for the `asset-licences` check.
- **Not installed:** skip the video and say so in one line. Do not build one here and do not install anything unasked.

## Pitfalls
- Claims the product can't back up.
- Legal pages generated and published without the owner reading them.
- Ticking a prelaunch item with no evidence (test output, URL or file).
- Fonts, icons, images or any media used without a recorded licence.

## Gate
`hyperskill.py gate launch`. Evidence: the legal page URLs, the copy review, the licence list, the completed prelaunch checklist.
