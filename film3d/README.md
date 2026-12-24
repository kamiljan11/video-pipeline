# film3d: from a script to a finished film

You write a few sentences and describe a scene. The program speaks the text, puts captions at the words, renders the scene in
Blender, adds a sound to everything that happens in the picture, and then checks the result. A film with a fault is not called
finished: it is saved under another name, with the reason.

![Four moments of the example: a lighthouse at night, its log on screen, a boat that comes home](example/lighthouse.jpg)

This is the example in `example/`. Nothing in it is bought or borrowed: the lighthouse is built from simple shapes by 100 lines
of Python, the voice is the free `espeak-ng` (it sounds like a robot, yours does not have to), the sounds and the music are
computed.

## Make the example

You need the setup from the [main README](../README.md) (Node, Chrome, ffmpeg, `.venv`) and two programs:

```bash
sudo apt install blender espeak-ng
.venv/bin/python film3d/make_film.py film3d/example --out /tmp/lighthouse --until check   # seconds: voice, captions, sounds
.venv/bin/python film3d/make_film.py film3d/example --out /tmp/lighthouse                 # the whole film: @@TIME@@
```

The first run downloads the speech recognition model (about 0.5 GB). For a quick look add `--size 270x480`. The result is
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
  gate3 -->|a fault| failed[film.FAILED.mp4<br/>+ the reason]
```

**Two clocks.** You draw the picture on written times: the boat appears at 13.6 s. The voice has times of its own. The program
keeps a map between the two and plays the picture a little faster or slower, so that it stays with the words. A new voice
therefore needs no new 3D render, and the render is the slow part.

**The camera flies.** `kit.camera` takes a list of framings. It holds each one with a slow push and a slight sway, and flies to
the next. A camera that only jumps between held pictures looks like a slide show.

**The scene says what happens, a table says how it sounds.** The page lists its events (`[7.6, 'card opens', 'the log']`), the
table gives each kind a sound, a level and a limit. The click of a button is placed with its first loud moment on the event, a
whoosh with its loudest one. Small sounds keep quiet while a word is spoken.

**Cheap checks first.** Voice, captions and sounds are checked before the first frame is rendered.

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
| 12 | text_clear | a headline lies over a sign of the 3D set or has too little contrast |

Exit code 1 means that something is missing or broken. That is no verdict on the film, and never a pass.

## Your own film

Copy `example/`, then change four files:

| file | what is in it |
|---|---|
| `script.json` | the sentences (`beats`), the written time of each, the end |
| `scene.html` | what is drawn over the plate, as a function `draw(t)`, with its events and planned `cuts` |
| `set.py` | the 3D set: `build(kit, fps, end)` with the blocks of `blender/kit.py` |
| `film.json` | length, size, voices, colours, music, names of the signs in the set |

- **Your voice.** `"engine": "command"` runs any program that writes a wav file: put `{text}` and `{out}` where it expects them.
  `"engine": "files"` takes your own recordings, `00.wav`, `01.wav` and so on, one per sentence. Two speakers: give a beat a
  `"voice"` and add it under `voices`. Use a cloned voice only of a person who agreed to it.
- **Without 3D.** Leave `plate` out and let the page paint the whole picture: drawn screens, photos, pictures from an image model.
  Everything else stays the same.
- **Better sounds.** `"sfx_source": "library"` plays recorded effects ([how to get the library](../docs/sfx-library.md)). If a file is
  missing the film stops; computed effects are used only when you ask for them with `"synth"`.
- **Music.** The path of a file you may use, `"synth"` for a plain chord, or leave it out.
- **Faster.** `"engine": "eevee"` in `plate` renders on the graphics card. `cycles` works on every computer.

## Where this comes from, and what is not here

The method and the limits come from the author's own short films. One of them had a set in Blender, another had pictures from an
image model inside drawn screens; both ran on the same clocks, sounds and gates. This folder is that method written again in a
form that others can run. It is not the project those films were rendered in, and it leaves out:

- the author's voice, the model of it and the recordings it learned from;
- the scripts and scenes of his films, and the films of other creators he measured his against;
- the pictures and the music of those films.

Known limits: checked with Blender 5.0; an older version renders without the glow around lights and says so. Speech recognition
writes numbers as digits, so spell them in the script the way they are heard, or the voice gate may not match them. The gates
find faults that can be measured. Whether a film is good is still yours to judge.
