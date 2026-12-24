# Music: a stronger engine and a professional style decision (design, 2026-12-13)

Kamil, 2026-12-13, about S1 koszt AI: „muzyka musi byc zdecydowanie robiona czyms mocnym bo wychodzi mega slaby efekt i styl
muzyki tez mega slaby musimy ulepszyc to w calym systemie dla wszystkich sciezek … pomysl jak generujesz wgl decyzje jaki
styl muzyki … jak to robia profesjonalnie ludzie”.

Research with sources: the table at the end.
A/B for S1: kept locally (index.html; the same short, voice and SFX, only the music changes).

## Why it sounds weak today (measured in our own files)

1. **The engine runs at its lowest setting.** `music/ace_bed.py` uses `acestep-v15-turbo` (2B DiT, 8 steps). It runs on the CPU, with no 5Hz LM planner (`thinking=False`). The ACE-Step paper reports its quality with the 1.7B LM, and the XL (4B) models are rated a step higher.
2. **Nobody decides the style; it gets typed in by hand.** Each film's `gen.py` carries a hand-written caption. S1's caption was „soft warm synth pads, slow, no rhythm, no melody up front”, which asks for a drone. A drone sounds weak in any engine.
3. **The music does not follow the film.** One bed runs under the whole short:
   - nothing drops out before the punchline or the payoff word;
   - no downbeat lands on the verdict;
   - no ending resolves on the last word.

## How professionals do it (summary, sources in the research file)

1. **Spotting:** go through the cut and mark the beats: hook, problem, story, turn, payoff, call to action. Give each beat an emotion and an energy level from 1 to 5.
2. **One style per video:** the genre, groove, instrument list and tempo come from a channel palette. They are not invented per film.
3. **Tempo against the voice:** a mid-tempo groove that does not race the speech. Business and tech explainers usually sit at 90-115 BPM.
4. **Arc:** a sparse start, then the groove builds. One bar drops out before the punchline, then a hit on its downbeat, a lift at the payoff, and a button (a resolved ending) on the last word.
5. **Mix:**
   - the music sits about 18-25 dB under the voice and is ducked by sidechain;
   - a high-pass on the music, and a small dip at 2-4 kHz so the speech stays clear;
   - music comes back up only in pauses.
6. **Temp, then pick:** generate several candidates (seeds or engines), listen against the picture, and choose by ear.

## State (2026-12-13, commit c906950 + pg-review fixes)

Built (ADR-0052): `music/brief.py` + `music/style_cards.json` (5 cards; `music_engine.card` replaces the hand caption,
`brief.lint` names a weak one), `music/ace_bed.py` tier (`turbo` / `xl-sft`), `lm`, `structure` and `device: gpu` (through
`gpu-job`), film_check `music_engine_ace` for shorts and longs (it is the "music.brief" gate below), accepted.py BUSY
narrowed (NOTES_LOG 188). Still proposed: the engine default (stays turbo/CPU until Kamil picks from the A/B), `fit.py`,
3-seed candidates ranked by `music_check`, the payoff marker. Evidence kept in the repo: the sources table below; the A/B
mixes themselves are local (47 s each) and not versioned (size).

## Proposed system (the rest is built after Kamil picks the engine from the A/B)

| piece | what | where |
|---|---|---|
| engine registry | name → DiT model, LM, steps, device/venv. The default is set from Kamil's A/B pick. | `music/engines.json`, `music/ace_bed.py` |
| GPU run | ACE in a ROCm venv (torch 2.11+rocm7.13, Radeon 8060S) through `gpu-job`, not the CPU | `music/ace_bed.py` |
| style cards | 5-6 channel cards (genre, groove, instruments, BPM band, key family, what never to use). No reuse within the last 3 films (the `music_palette` ledger already does this). | `music/style_cards.json` |
| brief | scene_map beats + words + speech rate → card, BPM, key, energy per beat, structure markers (dropout before the payoff word, button at the last word) → engine caption | `music/brief.py` (replaces the hand-written `music_engine.caption` in gen.py) |
| post-edit | beat tracking (librosa) on the bed. Shift the bed so a downbeat lands on the payoff word, mute 1 bar before it, and end on the button. | `music/fit.py` |
| candidates | 3 seeds of the brief. `music_check` metrics (BPM match, onset density = not a drone, no vocals) rank them; Kamil hears the top one on the hub. | `make_beds.py` |
| gates | film_check `music.brief`, which fails on: a caption with „no rhythm”/drone words, BPM outside the card band, an engine other than the approved one, or no payoff marker | `film_check.py`, `style/checklist.json` |

Open for Kamil (owner: Kamil; meanwhile the default is ACE-Step turbo on the CPU, no money spent):
- which engine (A/B);
- whether paid engines are allowed. ElevenLabs Music is ~0.15 USD/min. Lyria, Stable Audio 2.5 and MiniMax are a few cents per track via fal.ai.
- Stable Audio 3 Medium needs its Hugging Face licence accepted on his account.

## Sources (copied here so the decision does not depend on files outside the repo)

| claim | source |
|---|---|
| instrumental music leaderboard: Suno v6 > Lyria 3 > Eleven Music > Stable Audio 3 > MiniMax 3 > MusicGen; ACE-Step not listed | artificialanalysis.ai/music/leaderboard/instrumental (read 2026-12-13) |
| ACE-Step 1.5: turbo 2B (8 steps), XL-sft 4B (50 steps), 5Hz LM planner; MIT | github.com/ACE-Step/ACE-Step-1.5, arxiv.org/abs/2602.00744 |
| ACE prompt craft: BPM/key/time signature in their own fields; section tags in lyrics (`[Intro - sparse]`, `[Outro - fade out]`) for instrumentals; caption and tags must agree | ACE-Step 1.5 tutorial (repo docs) |
| decide genre, mood, instruments, tempo, era; what is left open comes out average; production words; "instrumental only" | ElevenLabs Music prompting guide; aistudio.google.com/docs/lyria-prompt-guide |
| paid engines on fal.ai: Lyria 2 $0.10/30 s, ElevenLabs Music $0.80/min, MiniMax 2.6 $0.15, Stable Audio 2.5 $0.20 | fal.ai/explore/text-to-music-apis, fal.ai/models/fal-ai/lyria2/llms.txt, fal.ai/models/fal-ai/elevenlabs/music/llms.txt |
| a bed under a voice: 18-25 dB under it, sidechain duck, no lead melody | Epidemic Sound / Descript creator guides [vendor figures, starting points] |
