# Sound effects: how loud, how many, when

Read on the web on 2026-12-14, for `sfx_audible.py` and the sound rules in `music/scene_sfx.py`. Most sources are blogs of companies
that sell sound libraries or editing software; none gives effects in LUFS. The limits marked "ours" are derived from these and
from our own films.

| question | what the sources say | what the checks hold |
|---|---|---|
| level against the voice | about 6 dB under speech for a whoosh, an impact as loud as speech, a riser about 12 dB under ([Zella](https://zellahq.com/blog/sound-design-at-cuts-whoosh-impact-riser/), [youtubesfx](https://youtubesfx.com/guides/how-to-add-sound-effects-to-youtube-videos/)) | peak against speech peak: heard when at most 16 dB under the voice around it, never louder than it, the film's median at least 7 dB under (ours) |
| how many, long film | 2-4 a minute "on purpose"; 80 in ten minutes is about half noise (youtubesfx) | 2-6 for sections, at most 12 a minute with the small ones, and at least 2 heard in every minute (ours) |
| how many, short | one or two strong ones | at most 24 a minute: a drawn short is cut faster (ours) |
| start of a whoosh | 2-4 frames before the cut, its peak on the cut | the same |
| impact, click | on the frame of the picture; 50 ms off already sounds sloppy (Zella) | on the event's time |
| riser | 1-3 s, ends on the cut or the claim; a riser that leads nowhere is a fault | left to the plan |
| repetition | several recordings for one event, never the same one twice in a row, an odd number of them ([MusicRadar](https://musicradar.com/tuition/tech/how-to-avoid-the-machine-gun-effect-using-round-robin-sampling-632302)); a change of pitch adds, it does not replace them | round-robin over a pool, one family at most 30 % of a film |
| speech stays clear | continuous background at least 20 dB under speech ([W3C G56](https://www.w3.org/WAI/WCAG20/Techniques/general/G56)); short effects are not covered by it | the music check, and "covers words" for effects |

Common mistakes named by the sources: too quiet or too loud, the whoosh exactly on the cut instead of before it, the hit a little
late, a sound on every cut (it becomes a drum), comic sounds under a serious claim, effects placed before the cut is final.

What to do about sounds that nobody hears and that repeat: measure the level against the voice at the peak, and give each kind of
event a pool of at least five recordings.

Where the sounds come from: only packs in the public domain, listed with their pages in [sfx-library.md](../sfx-library.md). Libraries that
ask for a credit, forbid commercial use or can register a sound for automatic claims were left out. "The licence allows it" is not
"nobody will claim it": keep the page and the licence of each file.
