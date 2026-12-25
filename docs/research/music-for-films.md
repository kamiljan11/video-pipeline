# Generated music under a talking head: engines, prompts, mix

Read on the web on 2026-12-13, before the style cards ([ADR-0052](../adr/0052-music-style-cards-and-engine-tiers.md)). Facts from a
vendor's own page, a model card or a paper are marked **(P)**; the rest comes from blogs of companies that sell music or
software, so treat those numbers as starting points. Prices and licences change: read them again before you rely on them.

## Which model

| model | licence of the weights | what speaks for it, what against |
|---|---|---|
| ACE-Step 1.5, 4B "XL" with its language model (used here) | MIT **(P)** | tempo, key and length as separate fields, up to 10 min, runs on ROCm and on the CPU; no blind votes for instrumentals; about 19 GB on disk |
| ACE-Step 1.5, 2B turbo | MIT **(P)** | small and fast (8 steps); less variety, sounded weak in our own comparison |
| Stable Audio 3 Medium | free under 1 million USD of yearly revenue, access on request **(P)** | made for instrumentals and effects, up to 6:20, good blind votes; no field for the key |
| MiniMax-Music3 | its own community licence; sources disagree, read the file | best open score in blind votes; 57 GB, the card asks for CUDA |
| YuE2, MusicGen, LeVo 2 | not for commercial use **(P for YuE2)** | left out for the licence |

Paid services looked at: ElevenLabs Music, Google Lyria, Suno (no public API found), Stable Audio by API. None is used here; the
pipeline needs no paid account.

Blind votes: [Artificial Analysis, instrumental](https://artificialanalysis.ai/music/leaderboard/instrumental). ACE-Step is not listed
there. Sources: [ACE-Step 1.5](https://github.com/ACE-Step/ACE-Step-1.5), [its paper](https://arxiv.org/abs/2602.00744),
[Stable Audio 3 Medium](https://huggingface.co/stabilityai/stable-audio-3-medium), [MiniMax-Music3](https://huggingface.co/MiniMaxAI/MiniMax-Music3).

## What to ask for

- "Soft warm synth pads" asks for a drone and gets one. Name the genre, the groove, two or three instruments, the texture, the
  production, the mood. What you leave open comes out average (ElevenLabs' guide, **P**).
- Tempo, key and time signature belong in their own fields, not in the description (ACE-Step tutorial, **P**). Common keys and 4/4 hold best.
- An instrumental wants `[Instrumental]` or a short chain of section tags where the words would be; tags and description must agree (**P**).
- Ask for one style per film. A change of style in the middle is a sequence ("starts with..., then..."), not two genres at once (**P**).
- Compare one thing at a time with the seed held (**P**). Make a few and let an ear choose: measurements throw out the bad ones, they do not
  find the good one.
- The model does not hit a bar on a word. Place hits and pauses afterwards.

What we measured ourselves: [REF-music.md](../../style/REF-music.md) (tempo and level under the voice on reference channels),
[ADR-0054](../adr/0054-music-bed-quality-against-reference-stems.md) (balance and width).

## Under the voice

- Most guides put the bed 18-25 dB under the voice, ducked by it, back up only in pauses longer than about 1.5 s. Here: 14-28 dB in
  a long, 24-31 dB in a short (`music_check.py`).
- Tempo for explainers: 90-115 BPM in most guides, 95-123 on our reference channels.
- A high-pass on the music and a shallow dip at 2-4 kHz leave room for speech.
- A generated track has no fingerprint registered, so claims come from likeness, not from the licence. No source with numbers was
  found; check each published track.
