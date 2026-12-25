# Drawn cards: what is checked, and what to do when a card is refused

A drawn card is a `"type": "scene"` spec: pieces (`els`) that come in on their words, and a camera. Before any frame is rendered
the card is laid out in Chrome, its camera is played, and four programs judge it: `gfx/scene_check.mjs` (how it looks),
`gfx/compose_check.mjs` (how a 9:16 card uses its space), `card_camera.py` (where the camera goes) and `scene_map.py` (whether each
piece comes on its words). `run_short.sh` runs all four; `run_v4.sh` runs the first and, through `film_check.py`, the last.

## Messages

| message | what happened | what to do |
|---|---|---|
| `props.supported: ... rests in the air` | a drawn thing at rest stands on nothing | put it on the ground line, on another thing, or draw what it hangs from in `class="anchor"`. A thing that belongs in the air: `"airborne": true` and `"airborne_why"` (clouds, birds, speech bubbles and the like are known) |
| `orphan_label: ... stays hanging` | the thing a label names fell or left, the label stayed | draw the label in the same moving part, or give a tag a `"gone"` |
| `the words ... lie under ...` | something is painted over words: a bar over its own label, a drawing over a quote | give the words room, or move one of the two |
| `... sits N px from the edge of its plate` | words fill their tag edge to edge | smaller type, a shorter word, a wider plate |
| `... grown 1.3x on its verb` | a title that grows on its word comes down over the line under it | a smaller `"size"`, or more room under the title |
| `panel ... is N % empty` | a capture fills less than 60 % of its window | give the panel the height of the capture, or capture more of the page |
| `the value N is shown twice at once` | the same number stands in two pieces | show it once: the marked line of the source, or the number drawn big |
| `phone screen ... would be cut off` | a capture has another shape than the phone's screen (390 x 844) | capture the app at the phone's shape |
| `number ... in <font>, a font with old-style digits` | a 0 in such a font reads as the letter o | any other font; the built-in serif texts take their digits from Noto Serif |
| `COMPOSE ...: composition com` / `orphan` / `used` / `empty` / `cut` | the drawing stands to one side, a piece stands alone off the middle, a row is too narrow, a large part is bare, a piece runs off the side | on a card with `"cam": "grow"` the layout is done for you; a card with a ring, a line, a check or a stamp is left as you typed it: move its pieces. `node gfx/compose_check.mjs gfx_specs.json <id> --json` prints the numbers |
| `CAMERA ... goes back to ...`, `closes in on ... while the words are ...` | the camera visits a piece twice, or closes in on a piece nobody is naming | fewer camera stops; write no `"focus"` by hand, `scene_fit.py` places it |
| `the numbers in ... could not be read` | tesseract or its Polish data is missing, or it took more than a minute | `bash install/check.sh` names what to install |
| `scene_fit: card ... would leave after ...` | the next screen cannot come later and this card is not drawn by then | start the card earlier, take a piece out, or move the next screen |
| `CAMERA ... has it out of frame` | the piece being talked about is outside the picture | frame it, or let the camera stay wide |
| `the board is up N s before its first mention` | the card comes too early | plan `gfx`: `"word"` = the first word of its first thought |
| `piece ... shows ... before he says it` | a value stands on screen before it is said | the time of its word; if the screen must stay longer, merge two cards |
| `piece ... marks "..."`: none of its words said | the marker sweeps over words nobody is saying | mark the words that are said, when they are said |
| `the words name ...: show its official logo` | a named product and no logo | see "Names and logos" |
| `scene_hold` | the finished drawing leaves in under 2.5 s | see "Time on screen" |

## What a card may say

| key | where | meaning |
|---|---|---|
| `"compose": false` | card | keeps a 9:16 card exactly where you typed its pieces; it is still judged |
| `"ground": <y>` | card | the line things stand on, when the check guesses it wrong |
| `"step_w"`: 180-300 | `flow` piece | a narrower step, so four steps fit a 9:16 row without the camera making the words small |
| `"shots"`, `"show"` | `phone` piece | one to six real captures and the seconds they change; a phone never shows a drawn screen |
| `"focus"`, `"accent_at"` | card, `head` piece | written by `scene_fit.py`; do not type them |

## Time on screen

`scene_fit.py` is called by the script that writes a film's cards, once the cut exists. It holds a finished screen for 2.5 s by
starting the next card later, and moves the times inside that card so that every piece still lands on its word.

```python
import json
import scene_fit, timeline

words = json.load(open("base.cw.json"))["transcription"]
cut = json.load(open("edl.json"))["segments"]  # the cut comes first: python3 build_edl.py plan.json

def film_t(n):  # film second of word n
    return timeline.src2out(words[n]["offsets"]["from"] / 1000, cut, False)

last = scene_fit.last_sentence_word(words, [k[:2] for k in plan["keeps"]])
leads, log = scene_fit.hold_short(specs, starts, film_t, -0.12, film_t(last), thoughts, word_text=lambda n: words[n]["text"])
```

`specs` and `starts` (the word each card starts on) are in the order of the film, `thoughts` are those of `scene_map.json`. The
lengths and times inside `specs` are changed in place; `leads` goes into the plan as each card's `"lead"`. Then the cut is made again. A line `HOLD SHORT <card>: <why>` means no time was left: let the last piece land on an earlier word. A long film uses
`scene_fit.hold` in the same way.

## Names and logos

`style/names.json` lists products as a speech recogniser may hear them. When one is said, the film shows its official logo
(plan `"logos": {"<name>": "logos/<file>.svg"}`) or says why not (`"logo_why"` in the thought). No logo file comes with this
repository, they belong to their owners: [style/logos/README.md](../style/logos/README.md).

## The language of the film

`style/camera_words.json` holds the words that name nothing ("only", "through") and fixed phrases ("in the meantime"), in Polish.
For another language replace them there. Two forms of a word count as one when they start alike.

## Limits

- The four limits of the composition (`style/limits.json`, "drawing"; your own file in `VP_LIMITS`) come from 28 cards of one channel: 20
  that a person called good and 8 that were not.
- The digits read off a capture need tesseract; without it a doubled number is not seen.
- A drawing that moves all the time is not measured for support.
- All of this is about where things are and when. Whether the drawing is a good idea is for a person to see.
