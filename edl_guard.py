"""What an EDL may carry into an ffmpeg command line. assemble.py pastes EDL values into -vf / -filter_complex text and
passes its file names to -i; plans and EDLs can arrive over Syncthing, so a value there must never become a filter, an
option or a protocol. check(edl) refuses anything else with the field it found (ADR-0006; behind.py uses the same rules).

Numbers: finite, |v| < 1e9. Filter chains ("audio", "grade"): only the filters in AUDIO / VIDEO, options k=v with a plain
value (no file, no quoting). File names: local paths (nothing but a path before a ":", so no "proto:" and no
"subfile,,opts,,:" form). out_name: a bare file name (ffmpeg writes it with -y inside the render dir). The subtitles file
and its style are pasted inside quotes, so their text has no quote, backslash or filtergraph separator."""
import itertools
import re

import news_frame  # the news series frames (edl "frames")
import source_window  # what a source window may carry (srcwin)
from voice_clean import ENHANCE

AUDIO = frozenset({"highpass", "lowpass", "bandpass", "equalizer", "afftdn", "anlmdn", "acompressor", "agate", "alimiter",
                   "loudnorm", "dynaudnorm", "volume", "deesser", "anull"})
VIDEO = frozenset({"eq", "unsharp", "hue", "colorbalance", "vibrance", "colortemperature", "hqdn3d", "null"})  # hqdn3d: sensor grain of a cropped 9:16 frame
VALUE = r"[A-Za-z0-9.+-]+"  # a number, dB, a word: never a path (no /), a quote or a nested filter
FILTER = re.compile(rf"([a-z][a-z0-9_]*)(?:=(\w+={VALUE}(?::\w+={VALUE})*|{VALUE}(?::{VALUE})*))?", re.ASCII)
PROTOCOL = re.compile(r"[^/]*:")  # http:, concat:, data:, "subfile,,start,0,,:" ... (a path has a / before any ":")
QUOTED_TEXT = re.compile(r"[^'\\:,;\[\]=\n\r]*")  # pasted between '...' in the filtergraph (subtitles file name)
STYLE = re.compile(r"[A-Za-z0-9 =,.&#-]*")  # ASS force_style: Fontname=..,Fontsize=..,PrimaryColour=&H..
HEX = re.compile(r"#[0-9A-Fa-f]{6}")
NAME = re.compile(r"[A-Za-z0-9_-]+")
OUT_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.[A-Za-z0-9]+")  # "95procent_v2_long.mp4": no /, no leading dot
MAX_TAIL = 60.0  # s of frozen last frame (tpad / apad): a huge value would encode for days


class EdlError(ValueError):
    pass


def num(v) -> bool:
    return isinstance(v, int | float) and not isinstance(v, bool) and -1e9 < v < 1e9  # NaN, inf and 10**400 fail too


def pos(v) -> bool:
    return num(v) and v > 0  # a zoom divides the crop


def pair(p) -> bool:
    return isinstance(p, list) and len(p) == 2 and all(map(num, p))


def shape_ok(edl) -> bool:
    """what every step indexes: segments with numeric in/out and a known source, overlays with a numeric at"""
    if not isinstance(edl, dict):
        return False
    segs, ovs, srcs = edl.get("segments"), edl.get("overlays", []), edl.get("sources")  # no overlays = no card in it
    if not (isinstance(segs, list) and isinstance(ovs, list) and isinstance(srcs, dict)):
        return False
    return (all(isinstance(v, str) for v in srcs.values()) and all(isinstance(o, dict) and num(o.get("at")) for o in ovs)
            and all(isinstance(g, dict) and num(g.get("in")) and num(g.get("out")) and g["out"] > g["in"]
                    and isinstance(g.get("src"), str) and g["src"] in srcs for g in segs))


def framing_ok(edl: dict) -> bool:
    """the EDL-wide values vf_for pastes into the filter (a key present means set: null is refused, not defaulted)"""
    ok = all(num(edl[k]) for k in ("w", "h", "src_w", "src_h") if k in edl)
    ok = ok and (edl.get("face_target_y") is None or num(edl["face_target_y"]))  # null = vf_for's own default
    ok = ok and ("stack_zoom" not in edl or (num(edl["stack_zoom"]) and edl["stack_zoom"] >= 1))  # podcast stack panels (assemble.py stack_vf): < 1 = crop larger than the recording
    return ok and pair(edl.get("face", [0.5, 0.45])) and isinstance(edl.get("vertical", False), bool)


def segment_ok(s: dict) -> bool:
    """a segment's zoom (number or {a, b, t0, t1, keys}), face and track: numbers only"""
    z, face, track = s.get("zoom", 1.0), s.get("face"), s.get("track")
    keys = z.get("keys") or [] if isinstance(z, dict) else []
    ok = pos(z) or (isinstance(z, dict) and all(num(z.get(k)) for k in ("t0", "t1")) and pos(z.get("a")) and pos(z.get("b"))
                    and isinstance(keys, list) and all(map(pair, keys)) and all(pos(k[1]) for k in keys))
    stack = s.get("stack")  # podcast 9:16 "stack" (podcast.py): two face points, numbers only, like face
    ok = ok and (stack is None or (isinstance(stack, list) and len(stack) == 2 and all(map(pair, stack))))
    return ok and (face is None or pair(face)) and (track is None or (isinstance(track, list) and all(map(pair, track))))


DUCK_MIN_THRESHOLD = 0.001  # ffmpeg sidechaincompress refuses below 0.000976563 (2**-10 itself too), mid-render


def duck_ok(v) -> bool:
    """music_duck for assemble.py's sidechaincompress: how far the music dips under the voice"""
    return (isinstance(v, dict) and set(v) <= {"threshold", "ratio", "mix"} and all(num(x) for x in v.values())
            and DUCK_MIN_THRESHOLD <= v.get("threshold", 0.5) <= 1 and 1 <= v.get("ratio", 2) <= 20 and 0 <= v.get("mix", 1) <= 1)


DIP_RAMP = 0.1  # s of fade at each edge of a music dip (assemble.py); a window is at least 3 ramps: two fades + a plateau


def dips_ok(v) -> bool:
    """music_dips for assemble.py: [[t0, t1, dB], ...], film seconds, a dip of 1 to 30 dB, a window of at least 3 ramps,
    sorted and at least 2 ramps apart: assemble chains one volume filter per window, so overlapping windows multiply
    (two -8 dB = -16, ten -16 dB = music gone; plan 2026-11-29 had 24 duplicates) and touching ones pop back to full
    music between their fades. build_edl merges a plan's windows with merge_dips first."""
    if not (isinstance(v, list) and all(isinstance(d, list) and len(d) == 3 and all(num(x) for x in d)
                                        and 0 <= d[0] and d[1] - d[0] >= 3 * DIP_RAMP - 1e-9 and -30 <= d[2] <= -1 for d in v)):
        return False
    return all(b[0] - a[1] >= 2 * DIP_RAMP - 1e-9 for a, b in itertools.pairwise(v))


def merge_dips(v):
    """a plan's music_dips as assemble wants them: sorted, windows closer than 2 ramps joined into one with the deeper dB
    (the deepest single dip, never the sum), so no window stacks on another and no gap pumps the music up. Bad input is
    returned as it is for dips_ok to refuse."""
    if not (isinstance(v, list) and all(isinstance(d, list) and len(d) == 3 and all(num(x) for x in d) for d in v)):
        return v
    out: list = []
    for a, b, d in sorted(v):
        if out and a - out[-1][1] < 2 * DIP_RAMP:
            out[-1] = [out[-1][0], max(out[-1][1], b), min(out[-1][2], d)]
        else:
            out.append([a, b, d])
    return out


def chain_ok(text, allowed: frozenset) -> bool:
    if not isinstance(text, str) or not text:
        return False
    for part in text.split(","):
        m = FILTER.fullmatch(part)
        if not (m and m.group(1) in allowed):
            return False
    return True


GATE_MAX_THRESHOLD, GATE_MIN_RANGE = 0.015, 0.3


def mic_problems(edl: dict) -> list[str]:
    """Kamil 2026-12-05 (NOTES_LOG 121): the microphone already removes noise, a quality boost makes it worse. A cleaner in
    "audio" (voice_clean.ENHANCE) or voice_clean "dfn" / "repair" needs "mic_raw": why this recording needs it (a raw
    microphone; for "repair" the pops and the tone change measured, mic_repair.py)"""
    raw = edl.get("audio")
    audio = raw if isinstance(raw, str) else ""  # a non-text chain is named by chain_ok
    used = sorted({m.group(1) for m in FILTER.finditer(audio)} & ENHANCE) + ([f"voice_clean {edl['voice_clean']}"] if edl.get("voice_clean") in ("dfn", "repair") else [])
    if not used or (isinstance(edl.get("mic_raw"), str) and len(edl["mic_raw"].strip()) >= 10): return []
    return [(f"audio: {', '.join(used)} boosts a voice the microphone already cleaned (Kamil NOTES_LOG 121); drop it, "
             "or plan \"mic_raw\": why this recording is a raw microphone")]


def gate_ok(text) -> bool:
    """an agate in the voice chain stays gentle: threshold <= 0.015 and range >= 0.3. Film 2026-11-04 had
    threshold=0.035 range=0.1: it ate quiet word starts ("I wtedy" -> "Wtedy"); 0.008 / 0.4 kept them (whisper A/B)"""
    if not isinstance(text, str): return True
    for part in text.split(","):
        if not part.startswith("agate"): continue
        opts = dict(kv.split("=", 1) for kv in part.partition("=")[2].split(":") if "=" in kv)
        try:
            if float(opts.get("threshold", 0.125)) > GATE_MAX_THRESHOLD or float(opts.get("range", 0.06125)) < GATE_MIN_RANGE: return False
        except ValueError:
            return False
    return True


def local_file(v) -> bool:
    return isinstance(v, str) and bool(v) and not PROTOCOL.match(v) and "\n" not in v


def problems(edl) -> list[str]:
    """every field of the EDL that assemble.py would carry into ffmpeg and that breaks the rules above"""
    if not shape_ok(edl):
        return ["segments (in < out numbers, src a name in sources), overlays (at number), sources (file names)"]
    out = []
    if not framing_ok(edl):
        out.append("w / h / src_w / src_h / face / face_target_y must be numbers, vertical true or false")
    out += [f"segment at {s['in']}: zoom / face / track must be numbers" for s in edl["segments"] if not segment_ok(s)]
    out += [f"{k} must be a number" for k in ("tail", "music_db", "sfx_db", "pip_size", "music_offset")
            if k in edl and not num(edl[k])]  # present means set (as framing_ok): null would reach ffmpeg as "None"
    if "frames" in edl and not news_frame.frames_ok(edl["frames"]):
        out.append("frames: [{png: an existing local .png, y: 0..1919, t0 < t1}] (news_frame.py)")
    if edl.get("progress", False) not in (True, False, "fill"):  # a typo ("Fill") would silently give the old full-width bar
        out.append("progress: true, false or \"fill\" (a bar that fills with the film time)")
    if not isinstance(edl.get("head_track", False), bool):  # 1 or "yes" would silently give the old window cut from the zoomed picture
        out.append("head_track: true or false (PiP window and corner circle cut from the recording around the head)")
    if "music_duck" in edl and not duck_ok(edl["music_duck"]):
        out.append("music_duck: {\"threshold\": 0.001 to 1, \"ratio\": 1 to 20, \"mix\": 0 to 1}, all optional, no other keys")
    if "music_dips" in edl and not dips_ok(edl["music_dips"]):
        out.append("music_dips: [[t0, t1, dB], ...] in film seconds, t1 - t0 at least 0.3, dB from -30 to -1, "
                   "sorted and at least 0.2 s apart (build_edl merges a plan's windows)")
    if "sfx_duck" in edl and not duck_ok(edl["sfx_duck"]):
        out.append("sfx_duck: {\"threshold\": 0.001 to 1, \"ratio\": 1 to 20, \"mix\": 0 to 1}, all optional, no other keys")
    if num(edl.get("tail", 0)) and not 0 <= edl.get("tail", 0) <= MAX_TAIL:
        out.append(f"tail: 0 to {MAX_TAIL:g} s")
    if "out_name" in edl and not (isinstance(edl["out_name"], str) and OUT_NAME.fullmatch(edl["out_name"])):
        out.append("out_name: a bare file name like film_v2.mp4 (letters, digits, _ . - and an extension; no /, space, Polish letter or leading dot)")
    out += [f"{k}: only the filters {sorted(allowed)}, options with plain values" for k, allowed in (("audio", AUDIO), ("grade", VIDEO))
            if k in edl and not chain_ok(edl[k], allowed)]
    if edl.get("voice_clean") not in (None, "dfn", "repair"):  # voice_clean.py: DeepFilterNet or mic_repair before the chain
        out.append("voice_clean: \"dfn\", \"repair\" or absent")
    out += mic_problems(edl)
    if not gate_ok(edl.get("audio")):
        out.append(f"audio: agate must be gentle (threshold <= {GATE_MAX_THRESHOLD:g}, range >= {GATE_MIN_RANGE:g}): a hard gate eats quiet word starts")
    for o in edl.get("overlays", []):
        if not (local_file(o.get("file", "")) and num(o.get("dur", 0))):
            out.append(f"overlay at {o['at']}: file must be a local path, dur a number")
    for b in edl.get("broll", []) if isinstance(edl.get("broll", []), list) else [None]:
        if not (isinstance(b, dict) and local_file(b.get("file")) and all(num(b.get(k, 0)) for k in ("at", "dur", "ss"))):
            out.append("broll: each clip needs a local file and numeric at / dur / ss")
    out += source_window.edl_problems(edl.get("srcwin", []))
    if edl.get("srcwin") and edl.get("head_track") is not True:  # the old PiP path would crop the circle out of the window
        out.append("srcwin: needs \"head_track\": true (the PiP circle is cut from the recording, not from the picture)")
    out += [f"sources {k}: a local path" for k, v in edl["sources"].items() if not local_file(v)]
    out += [f"{k}: a local path" for k in ("music", "sfx") if edl.get(k) and not local_file(edl[k])]
    if edl.get("subs") and not (local_file(edl["subs"]) and QUOTED_TEXT.fullmatch(edl["subs"])):
        out.append("subs: a local path without quotes, backslashes or : , ; [ ] =")
    if not (isinstance(edl.get("sub_style", ""), str) and STYLE.fullmatch(edl.get("sub_style", ""))):
        out.append("sub_style: ASS style text (letters, digits, space = , . & # -)")
    th = edl.get("theme")
    if th is not None and not (isinstance(th, dict) and isinstance(th.get("acc"), str) and HEX.fullmatch(th["acc"])
                               and isinstance(th.get("name"), str) and NAME.fullmatch(th["name"])):
        out.append("theme: name [A-Za-z0-9_-], acc #RRGGBB")
    return out


def check(edl) -> None:
    if bad := problems(edl):
        raise EdlError("EDL refused (" + "; ".join(bad) + ")")


if __name__ == "__main__":  # run_v4.sh, after the critic loop: a refused EDL fails before make_beds / behind / assemble
    import json
    import sys

    if len(sys.argv) != 2:
        sys.exit("usage: edl_guard.py EDL.json")
    try:
        with open(sys.argv[1], encoding="utf-8") as f:
            edl = json.load(f)
        check(edl)
    except (OSError, ValueError, RecursionError) as e:  # EdlError is a ValueError, so is bad JSON
        sys.exit(f"edl_guard {sys.argv[1]}: {e}")
