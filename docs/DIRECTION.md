# DIRECTION: the shorts loop (read at the start of every turn and after every compaction)

Source: Kamil 2026-12-04 / 2026-12-05 (brief `2026-12-05-video2-brief.md` of the orchestrator session). Kept here so the
direction survives compaction and new sessions.

## Goal in one line
Shorts cut from Kamil's recordings, edited so close to the reference creators (arjay_the_dev, morensaraev, David Zedan)
that we can honestly say "cloned", with drawings that follow what is said, not 2-3 fixed drawing modes.

## What Kamil wants to see
- Finished shorts, one per iteration: full 1080x1920 mp4, sound (voice + music + SFX), captions, end card
  ("Obejrzyj pełny odcinek" + @kamiljan11). Not previews, not designs, not questions.
- He watches how they change between iterations. Every iteration changes something you can SEE (no micro-tweaks).
- Real creativity: the drawing listens to the sentence and draws THAT (object, metaphor, comparison, proof), not a template
  card that fits any sentence. "rysuj, obserwuj, sprawdzaj i ulepszaj" until "sklonowane" is a fair word.
- 2026-12-05 restart: a NEW fragment of `~/Nagrania/2026-12-04_14-59-46.mp4` (not "AI zmyśla" v5-v13), so changes are
  visible on fresh material. Switch fragment again when changes become small.

## Loop (one iteration)
1. Read this file. Pick / keep the fragment (one complete thought, ~45-60 s, standalone value: setup + payoff).
2. Transcript -> thoughts -> per thought: picture + device (scene_map.json) -> specs.
3. Render full quality. Watch it at 10-12 fps frames vs the refs (rubric `style/REF-style-clone-rubric.md`).
4. Send to Kamil (SendUserFile) + 3 lines: what changed; rubric score vs refs; creativity numbers
   (distinct visual ideas, % drawings matching what was said = sync, template drawings %, repeats).
5. Fix the biggest gap seen, next iteration. If the last 2 iterations moved the numbers < ~5 %: change approach
   (another bake-off variant, other drawing engine, another fragment).
6. Branch into side sessions for independent experiments; merge the winner myself.

## Autonomy
- Do not ask Kamil. Decide, log the one-line reason in the report / style/NOTES_LOG.md.
- Ask only for: money, irreversible deletion of Kamil's files, push/publish, installs from a red-flag source.
- Local commits only, no push. Tests green before commit; pg-review T2 on significant changes, fix findings myself.
- Never delete `~/Nagrania/*`, `~/Dane/ref-styles`, `~/Dane/shorts-final-2026-11-30`.
- `df /` before each render; < 8 GB free = no render. Heavy jobs via `systemd-run --user` with MemoryMax.
- Use the whole weekly limit; checkpoint + HANDOVER (side-session-notes) about every 5 % and at 98 %.

## Standing taste rules (from Kamil's earlier corrections, see memory + style/NOTES_LOG.md)
- Every frame has a drawn element doing something; no empty paper beats; nothing hangs still.
- Props sit ON what they picture or fill their own beat; big (>= 40 % width) unless laid over a card.
- Mascot (guru, older Kamil look, paper style B) only with a job tied to the spoken beat; never random.
- A marker/underline never comes before its text. Real facts -> screenshot of the source, zoom/highlight.
- Music per short, >= 20 dB under voice; SFX on visual events. Retakes always cut.
- Short stands alone: full thought + payoff without the long.
- Captions never on faces or under the title.

## Baseline numbers (v13 "AI zmyśla", 2026-12-04, scene_map.py)
12 thoughts, 9 distinct ideas, sync 100 %, template drawings 37.5 % (22.2 % with Blender props in E2), 8 main kinds,
3 face-only thoughts. Sent as 360x640 preview; from now on full 1080x1920.
