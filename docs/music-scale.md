# A scale of your own references

`music/bed_quality.py` holds a generated bed to the music under 40 videos ([ADR-0054](adr/0054-music-bed-quality-against-reference-stems.md)).
Their numbers are in `music/bed_refs.json`, so nothing here is needed to make a film. Follow this page when the music you like is
produced another way.

You need [Demucs](https://github.com/adefossez/demucs), which separates a voice from the music. Its code is MIT; its authors say the
licence of the weights is not clear, so decide for yourself. It brings PyTorch along (about 700 MB) and gets a home of its own:

```bash
python3.12 -m venv ~/.local/share/vp-demucs
~/.local/share/vp-demucs/bin/pip install demucs==4.1.0
```

**1. The references.** The sound of the first minute of at least five videos (better 30 or more), one file each, and a line about each:

```bash
mkdir -p refs/audio beds
ffmpeg -i video.mp4 -t 60 -vn refs/audio/ref01.wav
echo '{"id": "ref01", "channel": "first channel", "music_frac": 1.0}' > refs/ref01.json
```

`music_frac` is the share of that minute with music under it; below 0.5 the video is left out. The channel's name is not kept.

**2. Two or more beds of your own**, raw and as they sound in a finished film. They tell which measures survive being mixed and
separated again:

```bash
cp <work>/music.wav beds/first.bed.wav
ffmpeg -i <work>/final.mp4 -t 60 -vn refs/audio/mix__first.wav
echo '{"id": "mix__first"}' > refs/mix__first.json
```

**3. Separate and measure:**

```bash
~/.local/share/vp-demucs/bin/demucs --two-stems vocals -o refs/sep refs/audio/*.wav
python3 music/bed_quality.py --build-refs music/bed_refs.json refs beds
```

The folder then looks like this:

```text
refs/ref01.json                               one line about each reference
refs/mix__first.json                          one for each bed of your own
refs/audio/ref01.wav                          what went into Demucs
refs/sep/htdemucs/ref01/no_vocals.wav         what came out (vocals.wav beside it is not used)
beds/first.bed.wav                            the raw bed of mix__first
```

With fewer than five references or two beds of your own no scale is written, and the message says what is missing.
