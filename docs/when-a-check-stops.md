# When a check stops the film: words, captions, voice, music, private data

What the message means and what to do. Shorts are in [shorts.md](shorts.md), drawn cards in [drawings.md](drawings.md), sound effects and cut edges in
[sfx-library.md](sfx-library.md); the older checks are in the table "Bramki" of the [README](../README.md) and in the [RUNBOOK](RUNBOOK.md) (both Polish).

| message | what happened | what to do |
|---|---|---|
| `transcript_check`: "is cut as a retake but no kept words say it again" | the second take says it in other words, or it was said once | map it (below), or keep the words |
| `transcript_check`: "the moved edge cuts ..." | a keep's `t0` / `t1` skips words that are not said again next to it | move the edge to the other take, or keep the words |
| `edges`: C15, "said in two goes" | a word was started, broken off and said again, and the cut keeps both | start the shot from the second go (`t0`); a clean word: `c15_heard` (below) |
| `build_edl: caption_ban` | a caption would show a misheard form of a name | a `word_fix` row for the word named (below) |
| `captions_continuity`: "gone ... and back" | one caption goes out for under 0.5 s and returns, usually where a card leaves | the captions are made by `build_edl.py`: repair it there, not the limit |
| `words_check` names dozens of words in a film longer than about half an hour | whisper loses its way when it hears such a film in one go | `python3 words_windows.py <rough.mkv> <film.mp4>` hears both in windows of a minute: "sound differs" = the word really is gone at that time, "same sound" = whisper only heard it another way |
| `FAILED mic`, `FAIL mic` | more than 10 microphone pops in an hour of recording | plan `"voice_clean": "repair"` and `"mic_raw": "<what is wrong with this recording>"`; `mic_repair.py --scan <recording>` lists them |
| `voice_clean`: "pops left" | the repair did not get rid of them | listen to the times it names; a pop that covers a word cannot be repaired, cut it |
| `music_check`: too loud / not heard | the bed is not 14-28 dB under the voice (a long) or 24-31 dB (a short) | `music_db` in the plan |
| `music_check`: "leaves its level", "is gone under his words" | a long's bed is loud in one part and missing in another | one bed level, no dips by hand; another seed for the part named |
| `sfx_audible`: "minute(s) of the long with fewer than 2 heard" | a stretch of the long has no effect one can hear | give the drawn events of those minutes a sound, or raise `sfx_db` |
| `make_beds`: "production is off the reference scale" | the generated bed is too thin or too narrow (or the other way round) | another `seed` or `card`; when unsure, a lower `music_db` |
| `film_check`: `music_brief` | the plan does not say why this music fits this film | `"music_brief": {"style_reason": "...", "mood": ["tech", ...]}`; the words are in `music/style_cards.json` |
| `FAILED privacy_ocr`, `FAIL privacy.ocr` | client data can be read on a picture or a clip, or one cannot be read at all (on the web, missing, an unknown kind of file) | blur that field in the app and take the capture again (the same file name is fine, the card is drawn anew); save a picture from the web into the film's folder |
| `privacy.ocr`: "an svg is an icon or a prop" | the svg moves, holds html or a script, or is larger than a card, so its words cannot all be read | save the capture as PNG |
| `privacy.ocr`: "could not be understood", "a script can change the picture" | svg or html typed on a card holds a picture nobody could follow | write its address into `src` or `url()`, leave the script out, show a page with a `web` card |
| `film_check`: `music_palette`, "same ... as its neighbour", "... as the last film" | the bed is the one of the film before or after it. A plan with `publish_at` is compared with its neighbours in the schedule; without a date, or while no other film has one, with the last film made | another `music_palette`, or another caption in `music_engine` |
| `FAILED voice_only` | `MUSIC_CHECK=off`, and the music could not be taken out of the EDL | build the EDL again, the file is damaged |
| `FAILED gfx ...: shows ..., and the card's key does not know it` | Chrome loaded a file the card's key did not find, so a new picture there would not be drawn | put the address in quotes |
| `privacy.ocr`: "its page is not taken yet" | a `web` card's page has no capture | `node gfx/webshot.mjs gfx_specs.json gfx` (the shorts loop does it itself) |
| `privacy.ocr`: "no dated reason" | an exemption in the plan has no date or no reason | `"YYYY-MM-DD: why"` ([PRIVACY.md](PRIVACY.md)) |
| `privacy.ocr client names`: "no client list" | a film shows captures and the folder does not say whether client names can be on them | `privacy_names.txt` in the film's folder: the names, or one line `# none: <why no names can be there>` |

## A second take in other words: `retake_covered`

```json
"retake_covered": {"w120-164": [{"quote": "drill the hole and put in the hook", "kept": "w210-218", "same": {"put": "screw"}}]}
```

- `quote`: at least two words that carry content, from the take that is cut;
- `kept`: the kept words that say it again, at most three for each word of the quote plus 15;
- `same`: only synonyms you declare; the first word stands in the quote, the second in the kept range.

Every sentence of the cut take with four or more such words needs points that cover half of them. What you cannot map stays in
the film. Why it works this way: [ADR-0055](adr/0055-exceptions-need-proof.md).

## A clean word that C15 mishears: `c15_heard`

1. Repair the cut first. Only a word that is really said once goes on.
2. `python3 edges.py --heard-draft plan.json edl.json` prints an entry for each such word: a checksum of the sound the film keeps
   around it and what whisper hears there.
3. Copy into the plan's `c15_heard` only the entries where the word is heard as often as the plan says it, and write `why`.

The entry holds while that sound and that hearing stay the same; after another cut the check fails again. A word it lets through is
still listed as a note (C15h), so somebody listens to it after the render.

## A name the captions get wrong: `word_fix`, `caption_ban`

`style/terms.json` repairs a word in every film and knows nothing about the sentence around it. A name that sounds like an ordinary
word needs a decision in its place:

```json
"word_fix": {"905": [" \"clot\"", " \"Claude\""]},
"caption_ban": ["cloud\\w*", "clo[dt]\\w*"]
```

A `word_fix` row is the word's number, the word as it was heard (or as `style/terms.json` already repaired it) and the word to
show. If another word stands at that number (the recording was transcribed again), the build stops instead of overwriting it. `caption_ban` stops the build while any caption still
shows a banned form, and names the time. Check an address before you repair it: a wrong one may be somebody else's site.

## A film without music

`MUSIC_CHECK=off bash run_v4.sh ...` renders the voice alone, no bed and no effects. Like every check that can be switched off it
needs a dated reason in the plan: `"waivers": {"music_check": "Kamil YYYY-MM-DD: <his words>"}` ([ADR-0025](adr/0025-long-lite-process-boundaries.md)).

## Switches

| variable | meaning |
|---|---|
| `BED_QUALITY=off` | a bed off the reference scale is let through; the log says what was wrong with it |
| `ACE_PEAK_GB` | memory the music model declares to the graphics card queue (default 32) |
| `MIC_TIMEOUT` | seconds the scan for microphone pops may take (default 3600) |
| `PRIVACY_TIMEOUT` | seconds the reading of the pictures and clips may take (default 2400) |
| `VP_LIMITS` | a file with your own limits for music, effects and the microphone (`style/limits.json`) |
| `MUSIC_CHECK=off` | a film with no music and no effects, only with a waiver in the plan |
| `RUN_LOCK_HELD=1` | a script of your own already holds the folder's `.run.lock` ([shorts.md](shorts.md)) |
