# Personal data in films

What personal data the pipeline touches, where it lies and how to remove it. The gate is `privacy.py` (`privacy.ocr`,
[ADR-0053](adr/0053-own-tool-recorded-not-drawn.md)); it runs before the render of every film (`run_v4.sh`, `run_short.sh`) and
has no off switch.

## What it reads

Every picture and clip a film can show. One list says which keys of a card and of the EDL carry one: `SHOWN` in `privacy_shown.py`. A test
finds such keys in the code and fails when one is missing from the list.

| where | what is read |
|---|---|
| `<work>/app_screens/` | every file in it. One the gate cannot read (an unknown kind) stops the film: save it as .png or .mp4 |
| cards (`gfx_specs.json`) | the screens of a drawn phone, the picture of any piece or browser window, avatars, logos, a prop from a file, pictures inside inline svg or html |
| `web` cards | your own capture, or the page `gfx/webshot.mjs` took |
| source windows | the page or your tool as it was recorded, a frame each 0.25 s and at every change |
| b-roll | the part of each clip the film plays |

A picture on the web, one that is missing and one that cannot be decoded count as unread, and stop the film like a readable name. So does a
png or webp that moves (only its first picture could be read: save it as .mp4). A screen of an app must hold at least one readable word,
or it was not checked; a drawing, a face or a street may hold none.

An `.svg` is for icons and props. It is read as Chrome draws it, on white and on black, as large as a card can show it. One that moves, holds
html or a script, or is larger than a card stops the film, wherever it stands: save the capture as PNG. In svg and html typed on a card the
pictures are found however their address is written; Chrome is the referee of that in the tests, on some forty spellings, and a rare one
nobody thought of can still be missed. A picture tag without an address, a script, a page inside a card and an `@import` cannot be followed,
so they stop the film.

## What it looks for

Data, `style/privacy.json`: the OCR languages, which built-in patterns are on (e-mail; Polish and Icelandic phone numbers and plates;
NIP, PESEL, kennitala) and your own patterns under `extra`. Numbers are found glued to their label, in brackets, with dots or dashes;
times, dates, amounts and versions are left alone.

**Names of people are recognised from a list of Polish first names**, by the endings of Polish surnames and by Icelandic patronyms.
"Jan Kowalski" stops the film, "John Smith" does not. For another country put a list of its first names into `style/` and name it in
`style/privacy.json` (`first_names`), or write the names of your clients into the film's `privacy_names.txt`.

## Where personal data lies

| data | where | what for | how long, how to remove |
|---|---|---|---|
| captures of an app; they may show client data before it is blurred | `<work>/app_screens/`, recordings in `<work>/sources/` (the film's folder; `app_screens/` is ignored by git) | screens in the film | blur client data when the capture is taken; the film's folder goes when the film is done |
| list of client names | `<work>/privacy_names.txt` (ignored by git) | `privacy.ocr` looks for these names | needed as soon as the film shows a capture, a recorded window or a clip of your own; meant to stay empty: one line `# none: <why no names can be on the captures>`. If you do write names, it goes with the film's folder |
| list of first names | `style/first_names_pl.txt` (in git) | tells that two capitalised words are a person | statistics of the Polish PESEL register (dane.gov.pl dataset 1667, CC0), not personal data; the header says where it comes from |
| who may be read | `style/privacy_allow.txt`; in a plan `privacy_allow`, `privacy_public`, `privacy_people_public` | the author's own name, people a cited article names, public pages | edited by hand |

Nothing leaves the machine: OCR (tesseract) and ffmpeg run locally. The log shows the kind of data, the value masked, and its box.

## Exemptions

Each one carries a dated reason, `"YYYY-MM-DD: why"` with ten characters of why or more. Without it the row leaves nothing out, and
the report says so. With it the report and its JSON name the row, and every name that was let through (masked).

```json
"privacy_allow": {"Jan Kowalski": "2026-12-24: the author of the quoted book"},
"privacy_people_public": {"w_article": "2026-12-24: the byline of a newspaper article"},
"privacy_public": {"w_prices": "2026-12-24: the price page of a shop, open to everybody"}
```

`privacy_public` and `privacy_people_public` take the id of a source window or a `web` card, `privacy_public` also that of a stock clip.
Your own tool, a phone's screens and `app_screens/` are always read whole.

## What it cannot do

- It does not read **the main recording**: what stands behind the speaker, on a desk or on a monitor in the shot. Look at it yourself.
- It does not find a face, a logo, or a name OCR did not read, and names outside the lists above.
- It does not read what you type on a card yourself, and what is made beside the film: thumbnails, posts, articles.
- The news path (`news/`) does not run it.

Look at the captures yourself before the film goes out. A long recording takes a while; `PRIVACY_TIMEOUT` (seconds, 2400) gives it longer.
