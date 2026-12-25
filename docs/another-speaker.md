# Another speaker, another channel

The checks of this repository were set on one person, one microphone and films in Polish. What belongs to them is data. This page
says where, and how to measure your own.

| what | where | how |
|---|---|---|
| how loud music and effects may be, how many pops a recording may have | `style/limits.json`, your file in `VP_LIMITS` | by ear, on three films: change a value, render, listen on a phone |
| where the hair and the chin are | `style/limits.json` "speaker" | below |
| how much space a drawing may leave | `style/limits.json` "drawing" | keep it, unless you like more air |
| the music of the channels you like | `music/bed_refs.json` | [music-scale.md](music-scale.md) |
| first names, phone numbers and plates of your country | `style/first_names_pl.txt`, `style/privacy.json` | [PRIVACY.md](PRIVACY.md) |
| names your recogniser mishears | `style/terms.json`, `style/heard_names.json` | add a row when a caption is wrong |
| handles, colours, forbidden names | `style/brand.json`, `style/themes/` | write your own |

`python3 limits.py` prints every limit in force and the file it comes from.

## The hair and the chin

The checks see a face as five points: two eyes, the nose and the corners of the mouth. How far the hair reaches over the eyes and the
chin under the mouth differs from person to person, so it is measured once.

1. Take ten stills of the speaker from a recording: looking up, down, laughing, leaning in, head upright in most of them.
2. `.venv/bin/python tile_head.py --landmarks still01.png still02.png ...` prints the rows of the eyes, the nose and the mouth.
3. In an image viewer read two more rows of each still: the top of the hair and the bottom of the chin.
4. For each still count `(eyes - hair) / (nose - eyes)` and `(chin - mouth) / (mouth - eyes)`.

Write the largest first number, rounded up a little, and the middle second one into your own limits:

```json
{"speaker": {"hair_over_eyes": 3.4, "chin_under_mouth": 0.72}}
```

Then run `python3 tile_head.py <work dir>` on a short whose picture you like: it must say `ok` for every card.
