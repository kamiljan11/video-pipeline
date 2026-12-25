# A short, from its plan to YouTube

A short lives in a folder of its own with a `gen.py` that writes its plan, its cards and its map of thoughts
([ARCHITECTURE.md](ARCHITECTURE.md)). Four commands take it from there:

```bash
bash precheck_short.sh <work>     # 1. every check that needs no graphics card, on the processor
bash run_short.sh <work> dry      # 2. a small render, all checks on it, then the preview page opens
bash run_short.sh <work>          # 3. the full render, once the preview has a "Git"
python3 publish_check.py --live <out>   # 4. after the upload: the package is out, and YouTube shows it as it should
```

**1. Before the render.** `precheck_short.sh` makes every check of `run_short.sh` up to its first render, and four that used to come
only after it: the head in the face tile, doubled frames in the cut, the sound effects in the mix, the pace of the picture. It prints
`PRECHECK_OK` or every check that failed, and leaves the cards and the outline of the head for the render. It says OK only as the
commit has it: change a check, commit it, run it again.

**2. The preview.** The page at `http://127.0.0.1:8790` lists every short, the ones that wait first. Space plays and pauses, `T` opens a
note at that second, `G` or the button "Git" means: watched, nothing to fix, the full render may start. A sent note must be fixed
before that. Neither is a yes to publishing. The page is in Polish.

**3. The full render** starts only for the cut that was watched. The music and the cards are made at the same time.

**4. After the upload** `publish_check.py` proves that the whole package of a film is out, its long, its shorts and its posts. With `--live` it
first reads the long back from YouTube, with the token of `crosspost.py` (reading only): it needs captions of its own, not only the
automatic ones, and one link per line in the description. Without a token look at the film's page yourself and write the block `"live"`
into `publish.json`; its form is at the top of `publish_check.py`.

## Messages

| message | what happened | what to do |
|---|---|---|
| `FAIL busy` | another run or precheck works in this folder | wait for it. A script of your own that makes several runs in one folder takes `.run.lock` itself and passes `RUN_LOCK_HELD=1` |
| `FAIL copy` | `precheck_short.sh` or a file it calls was changed and not committed | commit the change, or take it back |
| `keeps_check: FAIL` | `gen.py` times its cards on another list of words than the plan keeps | change both lists together |
| `FAIL <card> ...: chin N px over the tile's bottom edge` | the speaker leans in, the chin reaches the edge of the tile | `build_edl.py` lowers the card's `face_anchor` by itself; when it says "no crop keeps": a lower zoom there, or another card |
| `HEADCHIN ... GREY` | it passed by less than 8 px | look at that second yourself |
| `head top`, `head side gap` | the hair or an ear leaves the frame | a lower zoom, or the plan's `"face"` where the speaker really sits |
| `asm_breakout`, "head touches the top of the crop" | the outline of the head is cut by the top of the tile | the line `tile_fit: ... set the plan's "breakout", "face_anchor"` names the values |
| `change_gap` | the camera comes back, or a card comes in, less than 0.7 s after another big change | move one of the two; `scene_fit.py` keeps this distance by itself |
| `sfx_audible`, "set the plan's sfx_db" | the effects are lost under the voice | the value it names |
| `style`, `style_diff` | the pace or the share of the formats is outside the 90 reference shorts | change the cut, or give the reason in the plan's `"style_ok"` |
| `short_shots` | a shot of 10 frames or fewer between two cuts | look at the frames around that second: a clip or a card that ends a moment too early |
| `accepted`: "px empty between the card and the head" | a gap between a short card and the face | `face_box` down to the bottom edge, a taller `breakout` |
| `accepted`: "spoken words in no caption or visible card" | words are said and nobody can read them | build the captions again; a card over them must show those words |
| broll: `szczelina przed kartą` | a clip ends up to 10 frames before a card, the face flashes between them | let the clip end on the card's first frame |
| `news_frame: card ... has no source` | a news card does not say where its claim comes from | the plan's `"card_source"` |
| `out.content_yield` | more than 200 words of a long are in no post, short or carousel | make one, or name the stretch in `posts.json` `"yield_skip"` with a reason |
| `live: ...` | the published film has no captions of its own, or several links in one line | upload the film's `.srt`; one link per line |

## The stranger's read

`content_review.py` writes a sheet with the words and cards of a short, and nothing else. Give it to somebody who has not seen the film,
person or model, and record the answer with `python3 content_review.py standalone <work> <short> <answer.json>`. The first read of a cut
counts: asking again until the answer is "ok" is refused. A new cut, or another word on a card, makes a new read possible; a change of
pace or of the camera does not void the old one.

## The picture of the channel

A subscribe card shows the picture of your channel, not a frame of the film: `python3 channel_avatar.py fetch` takes it from YouTube once
(or save it to `~/.local/state/vp/channel_avatar.jpg`), `copy <work>` puts it into the film's folder.

## News shorts

`"news": true` turns a 9:16 paper card (`"look": "paper"`, `"layout": "split_full"`) into a flat newspaper page. `"news_frame"` in the plan
draws one bar along the top of the whole film: the name of the series and the date for three seconds, then the topic and, running beside it,
the source of the card on screen. Every card must be such a page and must have a source. The keys are listed at the top of
`news_frame.py`; the colours are the theme `news` (`{"theme": "news"}` in the film's `theme.json`).
