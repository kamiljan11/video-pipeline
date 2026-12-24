# ADR-0052 — Music beds from channel style cards; the ACE engine tier is a plan choice

Data: 2026-12-13 | Status: cards + gate: accepted (Kamil's notes, NOTES_LOG 188); engine default: proposed (Kamil picks from the S1 A/B) | Doors: two-way | Review: after the first published short with a card bed

**Context:** Kamil 2026-12-13 on short S1 "Ile naprawdę kosztuje AI": the music is weak in style and production ("jak
stockowe muzyki"). Our files showed why: gen.py held a hand-typed caption ("soft warm synth pads, slow, no rhythm"), the
2026-12-05 accepted.py rule BUSY forbade drums, beats and plucks (so every bed was a drone), and ACE-Step ran as turbo
2B on the CPU without its LM. Prompt guides (ElevenLabs, Lyria, ACE-Step) agree: name genre, era, instruments, texture,
production, mood; put BPM, key and structure in their own fields.

**Options:**
- Keep hand captions, only add a lint: the decision of the style stays per film and per session, nothing reusable.
- Paid engines (Lyria 3, ElevenLabs Music via fal.ai): stronger on the leaderboard, a recurring cost; needs Kamil's yes.
- **A small channel palette of style cards (data, `music/style_cards.json`) turned into the ACE request by one module
  (`music/brief.py`), with the engine tier (turbo / XL-sft, LM, GPU) as plan fields in `music/ace_bed.py`.**

**Decision:** the third. `brief.py` owns the card -> request rule and the caption lint (`resolve()` is called by both
make_beds and film_check, so the gate checks what is generated). `ace_bed.py` owns the engine: new fields enter the cache key
only when they differ from the old request, so old films keep their beds. The GPU route goes through `gpu-job` with a
named lock wait; a timeout kills the job's scope too. accepted.py BUSY bans only a tune on top, glitches, drops and hype;
the level rule (-12 dB) stays. Adding a card = a JSON entry, no code.

**Consequences:** XL-sft on the GPU is ~15 min per 47 s bed at 50 steps (A/B 2026-12-13), and the GPU is shared through
gpu-job. Paid engines stay out until Kamil allows them (cost row then: per track, see the design doc).
Recurring cost: 0 (local).

Design and sources: docs/designs/2026-12-13-music-brief.md.

**Update 2026-12-13 (Kamil's A/B):** #11 (lo-fi hip hop, XL-sft 4B + LM 1.7B, GPU, 32 steps, ~11 min per 47 s bed) was
"całkiem spoko". That engine is `engine_default` in music/style_cards.json: `brief.resolve` applies it to every card, and a
plan's own tier/lm/device/steps still win. The style stays a per-video card choice. The level target (bed 18-25 dB under the
voice) comes from style/REF-music.md.
