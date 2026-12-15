# Video track, moved out of HyperSkill's Launch phase

Moved on 2026-12-15 so a separate video skill can own promo video work. Nothing here is loaded by HyperSkill; it is kept so nothing is lost.

## What is here

- `hs-launch-SKILL.md.before` - the Launch skill as it was, with Track B (promo content) in full: owner decisions, the seven steps (tooling, capture truth, storyboard, build, render and inspect, sound, variants) and the video pitfalls.
- `references/video-hyperframes.md` - the HyperFrames wrapper: workflow per deliverable, the brief, sound and voice, commands, verification. Its commands were read from HyperFrames' docs, never run. Its line about "the consent and disclosure rules in `SKILL.md`" means the old Launch skill above.
- `references/explainer-structure.md` - the four-beat 40-second explainer.
- `references/styles.md` - the four starting looks for a promo video.

## What changed in HyperSkill

- Launch is now the go-live audit only: `prelaunch.md`, legal pages, launch copy, licences.
- Gate `launch`: the `promo-rendered` check (a person had to confirm they watched the render) was removed. `claims-true` now covers launch copy and `asset-licences` covers any media, a handed-back video included.
- Launch slots: `video`, `video-analysis`, `video-captions`, `video-overlay` and `voiceover` were removed and `promo-video` was added. `promo-video` resolves to the provider `owner-video-skill`, detected as an installed skill named `video-skill`. If it is missing, Launch skips video. Change `detect.skills` in `skills/hyperskill/integrations.json` to the video skill's real name once it has one.
- The removed slots and their providers (HyperFrames, Hypit, Qwen3-TTS, onetake) are still defined in `integrations.json`, unused by any phase, so the resolver still knows their licences and keeps refusing onetake on commercial work. `video-analysis` (`hs-watch`) stays in the research phase.

## Removed orchestration entries (for the video skill to reuse)

| Slot | When | Why |
|---|---|---|
| video | only if the launch needs a promo or demo video | renders a video from a brief; our video file supplies brief and verification |
| video-captions | only with a video that has speech | captions rendered in sync |
| video-overlay | only with a video that needs titles or callouts | overlays on real footage |
| voiceover | only with written consent for any cloned voice | synthetic voice for narration; must be disclosed |
| video-analysis | to verify your own rendered video | frames and transcript prove the render says what the brief says |

Old hand-off chain: real screenshots (`browser-verify`) -> storyboard approved -> HyperFrames render -> `video-analysis` or `ffprobe` + frames on our own output -> gate. Claims must trace to real features.
