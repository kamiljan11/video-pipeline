"""audio_mix: the film's sound graph (voice chain + music bed + sound effects), mixed in its own ffmpeg run.

assemble.py (stage 2) builds the film's sound here. One place, so a check that measures the sound before the render measures
the same mix the film gets. graph() returns (ffmpeg inputs, filter chains) for "-filter_complex ... -map [a]".
"""
import os

import av_latency
import edl_guard
import limits
import voice_clean

# SFX under the voice: -5 read 5.5 dB under his speech peaks and Kamil found it "za mocne ... troche ciszej" (2026-12-14);
# -10 sits ~9 dB under (usual range 6-12 under dialogue, docs/research/sound-effects.md); sfx_audible.py holds the window
SFX_DB = limits.get("effects", "sfx_db")


def default_music_db(edl: dict) -> float:
    """the bed level of a plan without "music_db" (style/limits.json): shorts quieter than the long (Kamil 2026-12-24 "za glosno
    muzyke dajemy w shortach")"""
    return limits.get("music", "music_db", "short" if edl.get("h", 0) > edl.get("w", 0) else "long")


def graph(edl: dict, rough: str, out: str, tail: float) -> tuple[list[str], list[str]]:
    # the default voice chain is loudness only: the microphone cleans the voice itself and every cleaner lowered the measured
    # quality (voice_clean.py, Kamil 2026-12-05 NOTES_LOG 121); a cleaning chain needs EDL "mic_raw" (edl_guard)
    audio = edl.get("audio", voice_clean.CHAIN)
    # the voice chain's own delay (afftdn 25 ms, an alimiter without latency=1 5 ms) cut off its start, so the voice stays on
    # the lips (film 2026-11-04 long: +40 ms, Kamil 2026-11-09); measured on a test signal, the chain is the plan's data
    _lat = av_latency.chain_ms(audio)
    # asetpts=N/SR/TB: loudnorm gives its last ~3 s (the look-ahead flush) a time stamp 35 ms late, the AAC encoder fills the jump
    # with one long packet and the end of the voice plays 35 ms after the lips (shorts 2026-11-10, av_check "56 ms audio packet");
    # time from the sample count is exact, no sample is added or dropped
    va = (f"[0:a]{audio},asetpts=N/SR/TB" + (f",atrim=start={_lat / 1000:.4f},asetpts=PTS-STARTPTS" if _lat > 0 else "") + ",aresample=48000"
          + (f",apad=pad_dur={tail}" if tail else ""))
    # the sound is mixed in its OWN ffmpeg run, not in the picture graph: in one run with ~100 card inputs ffmpeg 8 dropped
    # 0.65 s of the voice where the first card ended (film 2026-11-04 long, 3.09 s: one 0.676 s AAC packet, "Przez" gone,
    # and every player that plays samples in a row heard the voice 0.65 s before the lips; Kamil 2026-11-08). The sound
    # graph alone has no gap (checked); av_check.py proves it on every film after the mux.
    # voice_clean "dfn": the voice of the rough cut through DeepFilterNet first (voice_clean.py), the chain then needs no afftdn
    # voice_clean "repair": the voice through mic_repair.py (pops, tone and level held to the film's median; Kamil 2026-12-16)
    _vc = {"dfn": voice_clean.clean, "repair": voice_clean.repair}.get(edl.get("voice_clean") or "")
    ainputs = ["-i", _vc(rough, os.path.join(out, "rough.voice.wav")) if _vc else rough]; afc = []
    if edl.get("music"):
        mo = ["-ss", f"{edl['music_offset']:.3f}"] if edl.get("music_offset") else []  # preview of a slice: beds start mid-way
        ainputs += [*mo, "-i", edl["music"], *mo, "-i", edl["sfx"]]
        afc.append(va + ",asplit=3[vm][vsc][vss]")
        # music_dips [[t0, t1, dB], ...]: a ride on the music over a word the voice leaves quiet (words_check sound: bed within
        # 10 dB of the voice at "sobie", "nie", "tak"); a 0.1 s ramp each side, the plan's data, not the code's guess
        # music t starts at music_offset when a preview slice reads the bed with -ss: the windows move with it (film seconds)
        _mo, _r = edl.get("music_offset") or 0, edl_guard.DIP_RAMP
        dips = "".join(f",volume='1-(1-{10 ** (d / 20):.4f})*clip(min((t-{a - _mo:g})/{_r:g},({b - _mo:g}-t)/{_r:g}),0,1)':eval=frame"
                       for a, b, d in edl.get("music_dips", []) if b > _mo)
        afc.append(f"[1:a]aresample=48000,volume={edl.get('music_db', default_music_db(edl))}dB{dips}[mu]")
        # how far the music dips under the voice (edl_guard checks). mix < 1 = a floor: that share of the ducked music, the rest
        # undipped, so the music stays at one level under loud and quiet words alike (fragment 2026-11-14: threshold 0.04 /
        # ratio 2.5 let it back up to 3 dB under a quiet word at 201 s; 0.004 / 8 / mix 0.8 holds it 12-14 dB under its pause level)
        duck = {"threshold": 0.015, "ratio": 6, "mix": 1, **edl.get("music_duck", {})}
        afc.append(f"[mu][vsc]sidechaincompress=threshold={duck['threshold']:g}:ratio={duck['ratio']:g}:attack=30:release=500:makeup=1:mix={duck['mix']:g}[mud]")
        # SFX are not ducked by default (ratio 1): a duck keyed by the voice took about 12 dB off every sound exactly while he spoke
        # loudest, and nobody heard them (2026-12-14, sfx_audible.py). They sit SFX_DB under full level; a film may set sfx_duck
        # (edl_guard checks it like music_duck)
        sduck = {"threshold": 0.05, "ratio": 1, "mix": 1, **edl.get("sfx_duck", {})}
        afc.append(f"[2:a]aresample=48000,volume={edl.get('sfx_db', SFX_DB)}dB[sxr]")
        afc.append(f"[sxr][vss]sidechaincompress=threshold={sduck['threshold']:g}:ratio={sduck['ratio']:g}:attack=5:release=300:makeup=1:mix={sduck['mix']:g}[sx]")
        afc.append("[vm][mud][sx]amix=inputs=3:normalize=0:duration=first,alimiter=limit=0.89:latency=1[a]")  # latency=1: no 5 ms look-ahead delay
    else:
        afc.append(va + "[a]")
    return ainputs, afc
