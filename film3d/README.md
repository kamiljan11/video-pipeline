# film3d: from a script to a finished film

You write a few sentences and describe a scene. The program speaks the text, puts captions at the words, renders the scene in
Blender, adds a sound to everything that happens in the picture, and then checks the result. A film with a fault is not called
finished: you get the reason instead, and the faulty picture under another name if there already is one.

![Four moments of the example: a lighthouse at night, its log on screen, a boat that comes home](example/lighthouse.jpg)

This is the example in `example/`. Nothing in it is bought or borrowed: the lighthouse is built from simple shapes by 100 lines
of Python, the voice is the free `espeak-ng` (it sounds like a robot, yours does not have to), the sounds and the music are
computed. The picture above is a render of this set, under the [licence of the repository](../LICENSE) like the code.

## Make the example

You need the setup from the [main README](../README.md) (Node, Chrome, ffmpeg, `.venv`) and two programs:

```bash
sudo apt install blender espeak-ng
.venv/bin/python film3d/make_film.py film3d/example --out /tmp/lighthouse --until check   # seconds: voice, captions, sounds
.venv/bin/python film3d/make_film.py film3d/example --out /tmp/lighthouse                 # the whole film: 26 minutes on 16 busy processor cores
```

The first run downloads the speech recognition model (about 0.5 GB). For a quick look add `--size 270x480` (too small to judge
whether every text can be read, the receipt says so). The result is
`film.mp4`, and `film.receipt.json` next to it says which checks it passed.

Without a voice program, write `{"narrator": {"engine": "murmur"}}` under `voices` in `film.json`: a hum takes the place of the
words. The receipt then says that nobody listened to the voice.

## How it works

```mermaid
flowchart LR
  script[script.json<br/>sentences with times] --> voice[voice.py<br/>speak, listen, fit]
  voice --> times[voice.json<br/>times of every word]
  times --> page[scene.html<br/>texts and captions]
  page --> gate1{captions<br/>readable?}
  page -->|what happens when| sound[sounds.py + mix.py]
  sound --> gate2{sounds on<br/>their events?}
  set[set.py] --> plate[Blender<br/>3D plate]
  gate1 --> film
  gate2 --> film
  plate --> film[make_film.py<br/>puts it together]
  times --> film
  film --> gate3{picture<br/>gates}
  gate3 -->|all passed| done[film.mp4<br/>+ receipt]
  gate3 -->|a fault| failed[film.FAILED.mp4]
  gate1 & gate2 & gate3 -->|a fault| why[refused.json<br/>the reason]
```

**Two clocks.** You draw the picture on written times: the boat appears at 13.6 s. The voice has times of its own. The program
keeps a map between the two and plays the picture a little faster or slower, so that it stays with the words. A new voice
therefore needs no new 3D render, and the render is the slow part.

**The camera flies.** `kit.camera` takes a list of framings. It holds each one with a slow push and a slight sway, and flies to
the next. A camera that only jumps between held pictures looks like a slide show.

**The scene says what happens, a table says how it sounds.** The page lists its events (`[8.4, 'card opens', 'the log']`), the
table gives each kind a sound, a level and a limit. The click of a button is placed with its first loud moment on the event, a
whoosh with its loudest one. Small sounds keep quiet while a word is spoken.

**Cheap checks first.** Voice, captions and sounds are checked before the first frame is rendered.

**The checks are strict, also with us.** The example was refused twice while it was being made: the log card lay over the harbour
sign while the camera flew past. It opens a moment later now.

## What stops a film

| exit code | gate | the film is refused when |
|---|---|---|
| 2 | fit | the text is longer than the film. The voice is never sped up |
| 3 | voice | speech recognition does not hear the script in the voice (under 85 % of the words, or three in a row missing) |
| 4 | speed | the picture would have to play slower than 0.45 or faster than 1.55 of its speed |
| 7 | captions | a spoken word can be read nowhere, a caption jumps in height, wraps, repeats a card, or a text is too small, too close to the side or on top of another |
| 13 | sounds | a sound is over 40 ms off its event, cannot be heard, is louder than the voice, or an important event is silent |
| 14 | playable | the file would start late in a player |
| 11 | first_frame | the film opens on a frame of another scene |
| 5 | jumps | the light jumps where no cut is planned |
| 10 | standing | the picture stands still for over a second (`max_still_s`), or where a reference film moves (`reference`) |
| 6 | colours | the picture leaves the film's colours (`colours`) by more than one accent |
| 12 | text_clear | a headline lies over a sign of the 3D set, or a word (captions too) cannot be read in the finished picture: too little contrast, or something over it |

The reason is printed and kept in `refused.json`. A quick check (`--until check`) leaves the film of an earlier run where it is. Exit code 1 means that something is missing or broken: no verdict on the film, and
never a pass. What was not checked, for example a hum instead of a voice, stands in the receipt under `not_checked`.

`--plate <folder>` takes finished pictures `f_0001.png`, `f_0002.png` and so on instead of rendering the set. Put the `signs.json` of
that render into the folder too, or nobody checks the headlines against the signs.

## Your own film

```bash
cp -r film3d/example film3d/my-film        # inside film3d/: the page loads ../film.js and ../../fonts
.venv/bin/python film3d/make_film.py film3d/my-film --out /tmp/my-film --until check
```

Change the five files, run the quick check until it passes, then leave `--until check` out.

**`script.json`**: `end` is the length of the picture in seconds. Every sentence is a beat: `at` = the second at which its part of
the picture starts, `text`, and `voice` if it is not the narrator. Write numbers as words, the way they are heard.

**`film.json`**: unknown keys are refused, so a typo cannot pass unnoticed.

| key | meaning |
|---|---|
| `title`, `script`, `scene`, `sounds` | the title and the names of the other files |
| `length_s` | length of the finished film. Give the voice about a second more than it needs |
| `voices` | one program per speaker, see below; `narrator` speaks beats without a `voice` |
| `language`, `listen` | language of the speech and the recognition model, `{"model": "small"}`; `"listen": null` = nobody checks the voice |
| `size`, `fps` | default `1080x1920` at 30; upright 9:16, 12 to 60 frames a second |
| `plate` | `{"set": "set.py", "engine": "cycles", "samples": 16}`; `"engine": "eevee"` renders on the graphics card, faster. Leave it out for a film without 3D. Pictures the set loads: `"uses": ["map.png"]`, so that a new one is rendered again |
| `signs` | names of the lettering in the 3D set that no headline may cover |
| `sfx_source` | `"library"` (default) = recorded sounds, [how to get them](../docs/sfx-library.md); a missing file stops the film. `"synth"` = computed ones |
| `music` | a file you may use, `"synth"` for a plain chord, or leave it out |
| `colours` | the film's own colours as a range of hue in degrees: `[165, 240]` is teal to blue, `[0, 60]` red to yellow. Leave it out to skip the check |
| `reference`, `max_still_s` | a film whose motion you like: yours may stand still only where that one does. Without it: no longer than `max_still_s` (1.0) |

Voices:

```json
"voices": {
  "narrator": {"engine": "command", "command": ["espeak-ng", "-w", "{out}", "{text}"]},
  "guest": {"engine": "files", "folder": "recordings"}
}
```

`command` runs any program that writes a wav file: put `{text}` and `{out}` where it expects them. `files` takes your own
recordings, named by the number of the beat, counted from 00: if the guest speaks the third one, `recordings/02.wav`. Use a cloned
voice only of a person who agreed to it.

**`scene.html`**: the page that is drawn over the 3D picture, 1080 x 1920. It needs an element `<div id="caption">` (the program
fills it), the script `../film.js`, and one call:

```js
Film.start({
  end: 17,                                          // as in script.json
  draw(t) { ... },                                  // sets the whole page for second t; Film.move(t, start, length) goes 0 to 1
  events: [[8.4, 'card opens', 'the log']],         // second, action (a row of sounds.json), what it is
  cuts: [9.0],                                      // seconds at which the picture is meant to jump
  cards: ['quote'],                                 // ids of texts that show the spoken words: the caption hides meanwhile
  texts: ['title', 'log'],                          // ids of other texts, checked for size, place and contrast
});
```

Without a 3D set the page paints the whole picture: drawn screens, photos, pictures from an image model. Give it a background then.

**`sounds.json`**: one row per action. An action without a row stops the film.

| key | meaning |
|---|---|
| `role` | which kind of sound. Computed: `click`, `toggle`, `keytick`, `card`, `ding`, `impact`, `swoosh`; the library has more (`music/sfx_lib.json`) |
| `db` | level: -8 is clear, -18 is small |
| `align` | `onset` = its first loud moment falls on the event (a click), `peak` = its loudest one does (a whoosh) |
| `class` | `main` = must be heard; `side` = may stay silent, for example under a spoken word |
| `limit`, `min_gap` | most sounds of this action in the film; seconds between two of them (optional) |

**`set.py`**: `build(kit, fps, end)` makes the 3D set with the blocks of `blender/kit.py` (`solid`, `material`, `haze`, `sign`, `lamp`,
`camera`). The example is the best guide.

If something breaks, the logs are in the output folder: `browser.log`, `blender.log`, `ffmpeg.log`.

## Words used here

| word | meaning |
|---|---|
| beat | one sentence of the script and the part of the picture that belongs to it |
| plate | the rendered pictures of the 3D set, without texts |
| written time, real time | the seconds in `script.json`; the seconds of the finished film |
| event | something that happens in the picture and should be heard |
| gate | a check that can stop the film |
| receipt | the file next to a finished film: the fingerprints of your files it was made from, which gates it passed, what was not checked |

## Where this comes from, and what is not here

The method and the limits come from the author's own short films. One of them had a set in Blender, another had pictures from an
image model inside drawn screens; both ran on the same two
clocks, the same way of placing sounds and most of these gates. This folder is that method written again in a
form that others can run. It is not the project those films were rendered in, and it leaves out:

- the author's voice, the model of it and the recordings it learned from;
- the scripts and scenes of his films, and the films of other creators he measured his against;
- the pictures and the music of those films.

Known limits: checked with Blender 5.0; an older version renders without the glow around lights and says so. Speech recognition
writes some numbers as digits, and the voice gate may then miss that word. Contrast is measured in the box of each word: a strong
pattern behind an unreadable word, or another text lying exactly over it, can still pass; so can a fault that lasts under a tenth
of a second. The gates find faults that can be measured. Whether a film is good is still yours to judge.
