"""beds.py: music bed + sound effects for the episode, timed to what is on screen.

Uses the video-pipeline generator (music/make_beds.py: our own synthesis, nothing for Content ID to match) with an
EDL built here from video/meta.json (segment lengths) and the intro cues the recorder logged:
  - intro: a sound for each element the voice draws (Kamil 2026-12-11: "efekt dźwiękowy jak te elementy wchodzą")
  - every later segment: a soft whoosh where the picture changes
  - music: louder under the intro and after the last words, quiet under the voice (levels: build.sh)

    python3 beds.py            # -> out/beds/music.wav, out/beds/sfx.wav, out/beds/levels.json
"""
import json
import subprocess
import sys

import paths

ROOT = paths.EPISODE  # episode folder (ADR-0050)
MAKE_BEDS = paths.MAKE_BEDS
GAP_S = 0.5             # = build.sh GAP_S (pause between segments)
OUTRO_TAIL_S = 20       # = record.mjs: the end plate stays 20 s after the last words
PALETTE = {"name": "tech", "key": -2}   # a different one from the last films (video-pipeline music_ledger.json)
# Kamil 2026-12-11: the bed sounded "duchowa" (the numpy synth, PALETTE above); a news show wants news music from the
# strong engine. ACE-Step 1.5 (music/ace_bed.py, CPU, ~2.5x the bed length) with one news caption; the seed follows the
# month, so every episode gets its own piece in the same style. The synth stays only as make_beds' ACE_FALLBACK.
NEWS_MUSIC = {"name": "ace", "bpm": 112, "key": "A minor",
              "caption": "modern TV news broadcast background music, driving electronic pulse, punchy synth bass, tight "
                         "drums, ticking hi-hats, short brass stabs, confident and energetic, instrumental, no vocals"}


def news_music(month):
    """music_engine for the episode of month "YYYY-MM": the news caption, a seed of its own per month."""
    y, m = (int(x) for x in month.split("-"))
    return {**NEWS_MUSIC, "seed": y * 100 + m}
CUE_SFX = {"hello": "swoosh", "title": "type", "month": "pop", "pl": "whoosh", "world": "whoosh",
           "more": "pop", "go": "impact"}  # chips c0..c5: "pop"
GO_RISER_S = 0.9


def timeline(script, meta):
    """[(segment, start second in the episode, length)] in film order."""
    out, t = [], 0.0
    for s in script["segments"]:
        m = meta[s["id"]]
        out.append((s, t, m["seconds"] + GAP_S))
        t += m["seconds"] + GAP_S
    return out


def edl_for(script, meta, work):
    tl = timeline(script, meta)
    total = tl[-1][1] + tl[-1][2]
    specs, overlays = [], []
    for k, (s, start, length) in enumerate(tl):
        cues = meta[s["id"]].get("cues")
        if cues:
            sfx = []
            for name, t in cues:
                if name == "go":
                    sfx.append([max(0.0, t - GO_RISER_S), "riser"])
                sfx.append([t, CUE_SFX.get(name, "pop")])
            specs.append({"id": f"cues-{s['id']}", "type": "float", "sfx": sfx})
            overlays.append({"id": f"cues-{s['id']}", "at": start, "dur": length})
        elif k > 0:
            specs.append({"id": f"cut-{s['id']}", "type": "scene"})
            overlays.append({"id": f"cut-{s['id']}", "at": start, "dur": length})
    intro_end = tl[0][1] + tl[0][2]
    outro = tl[-1]
    words_end = outro[1] + meta[outro[0]["id"]]["seconds"] - OUTRO_TAIL_S
    (work / "specs.json").write_text(json.dumps(specs, ensure_ascii=False, indent=1))
    edl = {"name": script.get("title", "nowosci-ai"), "segments": [{"id": "all", "in": 0, "out": total}],
           "overlays": overlays, "gfx_specs": str(work / "specs.json"), "sfx_style": "v2", "music_palette": PALETTE,
           "music_engine": news_music(script["month"]),
           "music_seed": 11, "music_moods": [[0, "upbeat"], [round(intro_end, 2), "story"], [round(words_end, 2), "resolve"]]}
    levels = {"intro_end": round(intro_end, 3), "words_end": round(words_end, 3), "total": round(total, 3)}
    return edl, levels


def main():
    script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    meta = json.loads((ROOT / "video/meta.json").read_text(encoding="utf-8"))
    missing = [s["id"] for s in script["segments"] if s["id"] not in meta]
    if missing:
        sys.exit(f"beds: not recorded yet: {', '.join(missing)}")
    work = ROOT / "out/beds"
    work.mkdir(parents=True, exist_ok=True)
    edl, levels = edl_for(script, meta, work)
    (work / "edl.json").write_text(json.dumps(edl, ensure_ascii=False, indent=1))
    subprocess.run([sys.executable, str(MAKE_BEDS), str(work / "edl.json"), str(work)], check=True)
    (work / "levels.json").write_text(json.dumps(levels))
    print("beds ->", work, levels)


if __name__ == "__main__":
    main()
