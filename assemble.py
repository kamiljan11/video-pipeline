#!/usr/bin/env python3
"""assemble.py edl.json outdir
edl.json: {"sources": {"A": "/path.mp4"}, "segments": [{"src":"A","in":1.2,"out":5.4,"zoom":1.0}],
           "overlays": [{"file":"gfx/x.mov","at":12.3}], "w":2560, "h":1440,
           "face": [0.53, 0.42], "out_name": "final.mp4", "vertical": false}
Stage 1: each segment -> intermediate (accurate cut, zoom/crop, 12ms audio fades)
Stage 2: concat + overlays + audio master + grade -> final."""
import atexit
import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import pairwise
from pathlib import Path

import audio_mix  # next to this script: the sound graph (voice + bed + SFX)
import av_latency  # next to this script: the voice chain's own delay, taken back
import chunks  # next to this script: stage 2 in time windows (memory flat in the number of cards)
import color_ref  # next to this script: the wall held still (exposure, white balance)
import cpu_budget  # next to this script: threads per heavy job (2026-12-08: 13695 tasks, oomd)
import edl_guard  # next to this script: what an EDL may carry into an ffmpeg command line
import framing  # next to this script: the speaker tile's tall crop (breakout)
import gfx_types  # next to this script: where a 9:16 split card puts the face box
import ingest_check  # next to this script: the recording's content key (segment names)
import source_window  # next to this script: a cited page in a window beside the PiP circle
import switches  # next to this script: one soft switch between screens (the circle with its screen, a held card)
import themes  # next to this script (sys.path[0])
import timeline  # next to this script: film length of each piece (seg_exact = whole frames)
import video_enc  # next to this script: the stage-2 video encoder (VAAPI when the GPU is usable, libx264 fallback)

edl = json.loads(Path(sys.argv[1]).read_text()); out = sys.argv[2]
try:
    edl_guard.check(edl)  # before any ffmpeg: plans and EDLs can arrive over Syncthing (no filter text, protocol or option from them)
except edl_guard.EdlError as e:
    sys.exit(f"assemble.py {sys.argv[1]}: {e}")
os.makedirs(out, exist_ok=True)
# --proxy (editing panel preview): same compositing, fast low-quality encodes, output scaled to 640 px on the long side
# --dry (run_v4.sh DRY=1, dry_run.py): the small picture, but the film's own sound (master included) and the recording
# required, so the checks after the render judge what the full render will sound like
DRY = "--dry" in sys.argv[3:]
PROXY = DRY or "--proxy" in sys.argv[3:]
# proxy segments crf 20 and output crf 18, not 26/30 (U12 2026-11-22): at crf 30 every keyframe (x264 keyint 250 = 8.33 s)
# changed the picture 2.8x more than the frames around it; Kamil saw it as "klatkowanie co pare sekund". smooth_check.py
# measures it (limit 1.8x): output crf 30 2.80x, 22 1.83x, 18 1.60x on the 30 fps part of the 2026-11-19 recording; the
# full render (medium crf 18) 1.36x. Same speed (ultrafast), ~1 GB per 30 min at 640x360
# B (2026-12-09): a dry run cuts its pieces at full quality, the same files the full render then only joins and encodes
# (the dry run's own picture stays small: stage 2 scales). Only the panel's --proxy preview cuts quick pieces, under
# another name ("_pv"), so no full render ever joins a preview piece
SEG_PROXY = "--proxy" in sys.argv[3:] and not DRY
UNTIL = os.environ.get("ASM_UNTIL", "")
if UNTIL not in ("", "breakout", "picture"):  # precheck_short.sh's stop points; a typo must not run the whole asm
    sys.exit(f"assemble: ASM_UNTIL={UNTIL!r}: only 'breakout' and 'picture' are known")
# ASM_UNTIL=picture (style_precheck.py): the picture only, no sound, into ASM_PICTURE_DIR (its film,
# args and windows), so the work dir's own film, audio args and window cache are not touched. Pieces, rough.mkv and the
# breakout mattes stay in the work dir: the test render reuses them
PIC_DIR = os.environ.get("ASM_PICTURE_DIR", "")
if (UNTIL == "picture") != bool(PIC_DIR):
    sys.exit("assemble: ASM_UNTIL=picture and ASM_PICTURE_DIR=<dir> go together")
PICTURE_ONLY = UNTIL == "picture"
SEG_ENC = ["-preset", "ultrafast", "-crf", "20"] if SEG_PROXY else ["-preset", "veryfast", "-crf", "12"]
# EDL "seg_exact" (plan key, via build_edl): frame-exact segments. Without it every segment's picture is rounded to frames
# and starts 1 frame late while its sound is exact; the joins add up and the picture drifts up to ~1 s behind the voice
# (measured on the 2026-10-22 long: 137 sound gaps = 2.3 s in rough.mkv)
EXACT = bool(edl.get("seg_exact"))
ENC = video_enc.choose(PROXY)  # VP_ENCODER: auto (VAAPI when the GPU is usable, else libx264), vaapi, x264; previews libx264 ultrafast
# every card is its own ffmpeg input (2560x1440 ProRes 4444 with alpha): with the defaults each one keeps a frame per decoder
# thread (one per core) and a deep input queue, which grew past 60 GB on the 21-min long and got the session killed
# (2026-11-04). Two threads and a 4-frame queue: the first 300 s of that long (31 cards) peak 10.2 GB in 2:38, against
# over 30 GB with the defaults (killed) and 10.1 GB in 4:59 with one thread.
CARD_IN = ["-threads", "2", "-thread_queue_size", "4"]
# pieces cut at once. Their libx264 keeps its own thread count: a fixed -threads here made the film differ from run to run
# (tests/test_window_jobs.py, 2026-12-09: 3 different pictures in 5 runs); the tasks of 2026-12-08 were the stage-2 windows
CUT_JOBS = 6
seg_dir = os.path.join(out, "segs"); os.makedirs(seg_dir, exist_ok=True)
# the recording's content key per source; remembered by path in segs/src_keys.json, so a recording gone to the cloud keeps
# the names of its cached pieces (a panel preview still joins them; a real render stops on the missing recording later)
_KEYS_FILE = Path(seg_dir, "src_keys.json")
try:
    _known = json.loads(_KEYS_FILE.read_text()) if _KEYS_FILE.is_file() else {}
    if not isinstance(_known, dict): raise TypeError(f"not an object but {type(_known).__name__}")
except (OSError, ValueError, TypeError) as _e:  # a run killed mid-write: start the memory again (pieces of a present recording keep their key)
    print(f"assemble: {_KEYS_FILE} unreadable ({_e}), starting it again", file=sys.stderr); _known = {}
SRC_KEYS = {k: ingest_check.content_key(Path(v))[:8] if os.path.isfile(v) else _known.get(v, "na") for k, v in edl["sources"].items()}
_tmp = _KEYS_FILE.with_suffix(f".{os.getpid()}.part")  # written whole, then swapped in (a kill never leaves half a file)
_tmp.write_text(json.dumps({**_known, **{v: SRC_KEYS[k] for k, v in edl["sources"].items() if SRC_KEYS[k] != "na"}}, indent=0))
os.replace(_tmp, _KEYS_FILE)
W, H = edl.get("w", 2560), edl.get("h", 1440); fx, fy = edl.get("face", list(framing.FILM_FACE_DEFAULT))
vertical = edl.get("vertical", False)
TY = edl.get("face_target_y", 0.40 if edl.get("vertical") else None)

SW, SH = edl.get("src_w", 2560), edl.get("src_h", 1440)
E = "\\"
FX0, FY0 = fx, fy
SFX_DB = audio_mix.SFX_DB  # audio_mix.py: the SFX level under the voice

def vf_for(z, face=None, track=None):
    fx, fy = face if face else (FX0, FY0)
    TX = track_expr(track) if (vertical and track) else None
    # static: crop a window centred on the face; dynamic (dict): subpixel animated zoom via perspective
    if not isinstance(z, dict):
        if vertical:
            cw, ch = f"ih*9/16/{z}", f"ih/{z}"
        else:
            cw, ch = f"iw/{z}", f"ih/{z}"
        x = f"max(0{E},min(iw-{cw}{E},iw*({TX if TX else fx})-{cw}/2))"; y = f"max(0{E},min(ih-{ch}{E},ih*{fy}-{ch}*{TY if TY is not None else fy}))"
        return f"crop={cw}:{ch}:{x}:{y},scale={W}:{H}:flags=lanczos,setsar=1,fps=30"
    a, b, t0, t1 = z["a"], z["b"], z["t0"], max(z["t1"], z["t0"] + 0.05)
    keys = z.get("keys")  # editing grammar: several moves in one shot, [[t, zoom], ...] eased piecewise (build_edl, plan "beats")
    pre = ""
    rfx, rfy = fx, fy
    if vertical:
        rw = int(SH * 9 / 16) // 2 * 2
        rx = int(min(max(fx * SW - rw / 2, 0), SW - rw)) // 2 * 2
        if TX:
            pre = f"crop={rw}:{SH}:max(0{E},min({SW - rw}{E},({TX})*{SW}-{rw / 2})):0,"; rfx = 0.5
        else:
            pre = f"crop={rw}:{SH}:{rx}:0,"; rfx = (fx * SW - rx) / rw
    Z = f"st(0{E},clip((in/30-{t0:.3f})/{t1 - t0:.3f}{E},0{E},1)){E};st(1{E},{a}+({b}-{a})*ld(0)*ld(0)*(3-2*ld(0))){E};"
    if keys:
        Z = f"st(2{E},in/30){E};st(1{E},{keys_expr(keys)}){E};"
    X0 = f"{Z}clip({rfx:.4f}*W-W/ld(1)/2{E},0{E},W-W/ld(1))"
    X1 = f"{X0}+W/ld(1)"
    Y0 = f"{Z}clip({rfy:.4f}*H-H/ld(1)*{TY if TY is not None else rfy:.4f}{E},0{E},H-H/ld(1))"
    Y1 = f"{Y0}+H/ld(1)"
    persp = f"perspective=x0={X0}:y0={Y0}:x1={X1}:y1={Y0}:x2={X0}:y2={Y1}:x3={X1}:y3={Y1}:interpolation=cubic:eval=frame"
    return f"{pre}fps=30,{persp},scale={W}:{H}:flags=lanczos,setsar=1"


def stack_vf(stack):
    """podcast 9:16 "stack" (podcast.py, ADR-0031): person L in the top half, person R in the bottom half, each cut from
    the recording around its own face (EDL "stack_zoom": recording height / panel crop height), eyes a little above the
    panel middle; numbers only reach the filter (edl_guard: stack = two number pairs)"""
    z, ph = float(edl.get("stack_zoom", 1.8)), H // 2
    ch, cw = f"ih/{z:.4f}", f"ih/{z:.4f}*{W}/{ph}"
    parts = [f"[p{i}]crop={cw}:{ch}:max(0{E},min(iw-{cw}{E},iw*{float(px):.4f}-{cw}/2)):max(0{E},min(ih-{ch}{E},ih*{float(py):.4f}-{ch}*0.42)),"
             f"scale={W}:{ph}:flags=lanczos,setsar=1[q{i}]" for i, (px, py) in enumerate(stack)]
    return f"fps=30,split=2[p0][p1];{parts[0]};{parts[1]};[q0][q1]vstack,setsar=1"


def keys_expr(keys):
    """zoom at time ld(2) through keyframes [[t, z], ...]: smoothstep between neighbours, held before/after"""
    e = f"{keys[-1][1]:.4f}"  # numbers only (format spec), never EDL text pasted into the filtergraph
    for (ta, za), (tb, zb) in reversed(list(pairwise(keys))):
        d = max(tb - ta, 0.001)
        e = f"if(lt(ld(2){E},{tb:.3f}){E},(st(0{E},clip((ld(2)-{ta:.3f})/{d:.3f}{E},0{E},1)){E};{za:.4f}+({zb:.4f}-{za:.4f})*ld(0)*ld(0)*(3-2*ld(0))){E},{e})"
    return f"if(lt(ld(2){E},{keys[0][0]:.3f}){E},{keys[0][1]:.4f}{E},{e})"


def track_expr(track, var="t"):
    """piecewise-linear centre x (0..1) as ffmpeg expression; commas escaped for the filtergraph"""
    if not track: return None
    e = f"{track[-1][1]}"
    for (t0, x0), (t1, x1) in reversed(list(pairwise(track))):
        e = f"if(lt({var}{E},{t1}){E},{x0}+({x1}-{x0})*({var}-{t0})/{max(t1 - t0, 0.001)}{E},{e})"
    return f"if(lt({var}{E},{track[0][0]}){E},{track[0][1]}{E},{e})"

def zkey(z):
    if isinstance(z, dict) and z.get("keys"):  # segment cache name must change with every keyframe
        return f"k{__import__('hashlib').md5(str(z['keys']).encode()).hexdigest()[:10]}"
    return z if not isinstance(z, dict) else f"{z['a']}-{z['b']}-{z['t0']:.2f}-{z['t1']:.2f}"

def seek(s) -> tuple[float, str]:
    """(-ss time on the recording's frame grid, cache-name tag): the tag only where the seek moved, so pieces that were
    already on the grid keep their cached names (timeline.snap_in)"""
    src = edl["sources"][s["src"]]
    fr = av_latency.frame_times(src)  # real frame times: a phone's VFR recording is not on the v0 + k/30 grid
    t = timeline.snap_to(s["in"], fr) if fr else timeline.snap_in(s["in"], av_latency.video_start(src))
    return t, (f"_g{t:.4f}" if abs(t + 0.0005 - s["in"]) > 0.001 else "")


COLOR = None  # color_ref.py gains per recording second (the wall held still); None = the picture as recorded
if edl.get("color_ref"):
    if not os.path.isfile(edl["color_ref"]): sys.exit(f"assemble: color_ref {edl['color_ref']} missing (run color_ref.py)")
    COLOR = json.loads(Path(edl["color_ref"]).read_text())["sources"]


def colour(s: dict, ss: float, d: float, name: str) -> tuple[str, str]:
    """(filter text before the piece's own chain, cache-name tag): colorchannelmixer at the piece's first gains and a
    sendcmd file that moves them every color_ref.STEP_S (the file sits next to the piece, named by its content)"""
    gains = (COLOR or {}).get(edl["sources"][s["src"]])  # color_ref.json is keyed by the plan's "src", the EDL's source path
    if not gains:
        if COLOR: print(f"assemble: {edl['sources'][s['src']]} has no color_ref gains, piece as recorded", file=sys.stderr)
        return "", ""
    first, cmds = color_ref.commands(gains, ss + 0.0005, d)
    tag = "_cr" + hashlib.md5((json.dumps(first) + cmds).encode()).hexdigest()[:8]
    cmd_file = os.path.join(os.path.dirname(name), f"cr{tag}.cmd") if cmds.strip() else None
    if cmd_file and not os.path.exists(cmd_file): Path(cmd_file + ".part").write_text(cmds); os.replace(cmd_file + ".part", cmd_file)
    return color_ref.chain(first, cmds, cmd_file), tag


def cut(i_s):
    i, s = i_s
    ss, gtag = seek(s)
    dst = os.path.join(seg_dir, f"{i:04d}_{s['in']:.3f}_{s['out']:.3f}_{zkey(s.get('zoom',1.0))}_{'-'.join(str(v) for v in s.get('face', []))}{'_tr' + __import__('hashlib').md5(str(s.get('track')).encode()).hexdigest()[:6] if s.get('track') else ''}{gtag}.mkv")
    if s.get("stack"): dst = dst[:-4] + "_st" + __import__('hashlib').md5(str([s["stack"], edl.get("stack_zoom")]).encode()).hexdigest()[:6] + ".mkv"
    # "_sx": sample-exact sound (2026-12-06): pieces cut before it lost up to 16 samples each (timeline.exact_sound)
    if EXACT: dst = dst[:-4] + "_x_sx.mkv"
    # "_s<key>": the recording's content (ingest_check.content_key). 2026-12-09: the name held times, zoom and face only, so a
    # repaired or replaced recording under the same path kept its old pieces (stale segments survived a changed rec)
    dst = dst[:-4] + f"_s{SRC_KEYS.get(s['src'], 'na')}.mkv"
    # the crop also depends on face_target_y: without it in the name a re-render after a plan change reused segments cut
    # for the old height (2026-10-25 shorts: fixed-zoom shots kept the 0.40 head line). Only when the key is set, so old
    # EDLs keep their segment names (video-pipeline-panel tests/test_pipeline_compat.py)
    if "face_target_y" in edl: dst = dst[:-4] + f"_ty{TY}.mkv"
    # the film-wide face point moves the crop too (framing.crop_face); a piece with its own "face" has it in the name above
    if not s.get("face") and "face" in edl: dst = dst[:-4] + "_ff{:g}-{:g}.mkv".format(*framing.crop_face(s, edl))
    full = dst  # a panel preview takes a full-quality piece when there is one, else cuts its own quick "_pv" piece
    if os.path.exists(full): return full
    if SEG_PROXY:
        dst = full[:-4] + "_pv.mkv"
        if os.path.exists(dst): return dst
    d = s["out"] - s["in"]
    vf, extra = (stack_vf(s["stack"]) if vertical and s.get("stack") else vf_for(s.get("zoom", 1.0), s.get("face"), s.get("track"))), []
    n = max(1, round(d * timeline.FPS))
    if EXACT: d = n / timeline.FPS  # n whole frames from 0 and exactly n/30 s of sound, so the concat below has no gaps for the sound to drift by
    cpre, ctag = colour(s, ss, d, dst)
    if ctag:
        full = full[:-4] + ctag + ".mkv"
        if os.path.exists(full): return full
        dst = full[:-4] + "_pv.mkv" if SEG_PROXY else full
        if os.path.exists(dst): return dst
        vf = cpre + vf
    if EXACT:
        vf, extra = "setpts=PTS-STARTPTS," + vf, ["-frames:v", str(n)]
    f = min(0.012, d / 4)
    af = f"afade=t=in:d={f},afade=t=out:st={d - f:.3f}:d={f},aresample=48000"
    t_out = f"{d:.3f}"
    if EXACT:  # whole samples, not the ms clock: -t f"{d:.3f}" cut 16 samples off every x.xxx333 s piece (timeline.exact_sound)
        t_out, trim = timeline.exact_sound(n)
        af = f"asetpts=PTS-STARTPTS,aresample={timeline.SOUND_SR},apad,{trim}," + af
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{ss:.4f}", "-i", edl["sources"][s["src"]], "-t", t_out,
                    "-vf", vf, *extra, "-af", af, "-c:v", "libx264", *SEG_ENC,
                    "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", "-ac", "1", dst[:-4] + ".part.mkv"], check=True)
    # under its name only when whole: os.path.exists(dst) above takes a piece as done, so a killed run (OOM 2026-11-04) must
    # not leave a cut-short piece there (pg-review 2026-12-07 ops: the overnight recut of every exact piece)
    os.replace(dst[:-4] + ".part.mkv", dst)
    return dst

with ThreadPoolExecutor(CUT_JOBS) as ex:
    files = list(ex.map(cut, enumerate(edl["segments"])))
lst = os.path.join(out, "concat.txt")
# exact piece lengths in the list: .mkv keeps whole ms and the demuxer would add the rounding up piece by piece
Path(lst).write_text(timeline.concat_list([os.path.abspath(p) for p in files], [timeline.piece_len(sg, EXACT) for sg in edl["segments"]]))
rough = os.path.join(out, "rough.mkv")
# bitexact: the same pieces give the same bytes (a random Matroska segment UID made every run a new rough.mkv, so the
# breakout matte cache, keyed on its bytes, missed three times for one short, 2026-12-19)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-fflags", "+bitexact",
                rough], check=True)


class RoughCheckFailed(Exception):
    """an early check failed (doubled frames in rough.mkv, words under the bed): no encoder fallback can fix that"""


# early checks while stage 2 draws, each its own process with its own log next to the film; a failed one stops the windows
# not started yet and no film is put together (2026-12-08: 5 full 2K renders learned of the phone's doubled frames only at
# the end; 2026-12-07 a 9.5 dB dip at 110.6 s was heard only after a 40-min dry render)
HERE = os.path.dirname(os.path.abspath(__file__))
EARLY: list[tuple[str, subprocess.Popen, str]] = []


@atexit.register
def _stop_early() -> None:
    """assemble stopped (a failed check, a window error): an early check still running has nothing to report to"""
    for _name, proc, _log in EARLY:
        if proc.poll() is None:
            proc.terminate()


def early(name: str, cmd: list[str]) -> None:
    log = os.path.join(out, f"{name}.log")
    with open(log, "w") as f:
        EARLY.append((name, subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT), log))


# smooth_check on the rough cut (the night's own early check on rough.mkv found 0 in 62404 frames in minutes).
# VP_ROUGH_SMOOTH=off: none
if os.environ.get("VP_ROUGH_SMOOTH", "on") != "off":
    early("rough_smooth", [sys.executable, os.path.join(HERE, "smooth_check.py"), rough, "--doubled-only"])


def rough_check(wait: bool = False) -> None:
    """raise RoughCheckFailed once an early check has failed; wait=True: wait for all of them first"""
    for name, proc, log in EARLY:
        if not wait and proc.poll() is None:
            continue
        if proc.wait():
            raise RoughCheckFailed(f"{name} failed ({log}): " + Path(log).read_text().strip()[-400:])

# 16:9 picture-in-picture (cards in gfx_types.PIP): the face cam window is cut from the recording itself, one square per
# piece around that piece's head (gfx_types.pip_window), not from the zoomed picture. The old crop sat on the film-wide face
# point of the zoomed frame, so a punch-in or a head off the middle went into the window as on the full screen (Kamil
# 2026-11-05). A piece with no window on screen gets a black square of the same length: pip.mkv runs frame for frame with rough.mkv.
# Only with "head_track": true (plan key, build_edl.py copies it): an EDL without it renders as before, the crop of the
# picture at the film face point (video-pipeline-panel tests/test_pipeline_compat.py, panel CLAUDE.md)
HT = edl.get("head_track") is True
# source windows (source_window.py): a cited page in a window; the speaker's PiP circle is drawn over each one
SRCWIN = source_window.for_assemble(edl, W, H)
pips = [o for o in edl.get("overlays", []) if o.get("pip")] + source_window.pip_spans(SRCWIN)
# when the circle is on and how it fades: with its screens, not 0.25 s after them (switches.py, Kamil 2026-12-14)
PIP_SPANS = switches.circle_spans({"overlays": edl.get("overlays", []), "srcwin": SRCWIN})
PIP_INPUTS = 3 if HT else 2  # stage 2 inputs after the cards when the film has a window: mask, frame (+ pip.mkv); b-roll numbers count on it
PS = edl.get("pip_size", 600)
# 9:16 corner circle (layout "corner", build_edl.py): cut from the recording around the head the same way, head and shoulders
# (Kamil 2026-11-05: the old crop of the zoomed vertical picture was "ultra zoomed twarz, nie jest to profesjonalnie")
corners = [o for o in edl.get("overlays", []) if o.get("corner")] if vertical else []
CN = gfx_types.CORNER
HAIR = gfx_types.HEADROOM[edl.get("punch_headroom", "hair")]  # the room face_track.py left above the face box


def seg_len(s):
    return timeline.piece_len(s, EXACT)


starts = [0.0]
for sg in edl["segments"][:-1]: starts.append(starts[-1] + seg_len(sg))


# ffprobe field -> setparams option. setparams sets the frame's tags (libx264 writes them from the frames) and takes
# ffprobe's names as they are; -color_trc/-color_primaries as encoder options were not written at all (ffmpeg 8, review
# 2026-11-10 code-1: and -color_trc rejects ffprobe's "bt470bg")
COLOUR_KEYS = {"color_space": "colorspace", "color_primaries": "color_primaries", "color_transfer": "color_trc",
               "color_range": "range"}


def colour_tags(path: str) -> dict[str, str]:
    """{setparams option: value} of the colour tags the file's video stream names (unknown ones left out)"""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=" + ",".join(COLOUR_KEYS), "-of", "json", path], capture_output=True, text=True, check=True)
    st = (json.loads(r.stdout).get("streams") or [{}])[0]
    return {opt: st[k] for k, opt in COLOUR_KEYS.items() if st.get(k) not in (None, "", "unknown")}


def colour_key(path: str) -> tuple[tuple[str, str], ...]:
    return tuple(sorted(colour_tags(path).items()))


def head_track(name, wins, size, fill):
    """<out>/<name>.mkv, frame for frame with rough.mkv: a size x size square cut from the recording around each piece's
    head (gfx_types.pip_window) where a window in `wins` is on screen, black elsewhere. Pieces are cached in <out>/<name>segs/"""
    seg_dir = os.path.join(out, f"{name}segs"); os.makedirs(seg_dir, exist_ok=True)
    gone = sorted(p for p in edl["sources"].values() if not os.path.exists(p))
    if gone and (DRY or not PROXY): sys.exit(f"assemble: {name} is cut from the recording, missing: {', '.join(gone)}")
    if gone:  # a panel preview of a film whose recording went to the cloud: the square from rough.mkv at the film face point
        print(f"assemble: {name} preview from rough.mkv (recording missing: {', '.join(gone)}), framing not checked", file=sys.stderr)

    # every piece carries the recording's colour tags: black pieces had none, cut ones bt470bg, and the tag change in the
    # joined track made ffmpeg 8 rebuild the stage-2 graph mid-window (setpts from 0 again; film 2026-11-04 v5 long lost
    # 20 s at 980 s). The tags name the black pieces, so pieces made without them are not reused. One track = one set: a
    # film from several recordings takes the first one's tags for every piece (setparams relabels, it does not convert).
    tags = colour_tags(next(iter(edl["sources"].values()))) if not gone else colour_tags(rough)
    set_tags = ",setparams=" + ":".join(f"{k}={v}" for k, v in tags.items()) if tags else ""
    tag_name = "-".join(f"{k}={v}" for k, v in tags.items()) or "untagged"

    def cut(i):
        s, t0 = edl["segments"][i], starts[i]; d = seg_len(s)
        n = max(1, round(d * 30)); frames = ["-frames:v", str(n)] if EXACT else ["-t", f"{d:.3f}"]
        if not any(a < t0 + d and b > t0 for a, b in wins):
            dst = os.path.join(seg_dir, f"{i:04d}_{d:.3f}_{size}_black-{tag_name}{'_x' if EXACT else ''}.mkv")
            src = ["-f", "lavfi", "-i", f"color=c=black:s={size}x{size}:r=30"]; vf = "setsar=1"
        elif gone:
            side = int(min(W, H) * 0.8) // 2 * 2  # 9:16 too: the width bounds it
            x = int(min(max(fx * W - side / 2, 0), W - side)); y = int(min(max(fy * H - side * 0.42, 0), H - side))
            stamp = int(os.path.getmtime(rough))  # a new rough.mkv (other zoom or framing at the same t0) is a new piece
            dst = os.path.join(seg_dir, f"{i:04d}_{t0:.3f}_{d:.3f}_rough{stamp}-{x}-{y}-{side}_{size}{'_x' if EXACT else ''}.mkv")
            src = ["-ss", f"{t0:.3f}", "-i", rough]
            vf = ("setpts=PTS-STARTPTS," if EXACT else "") + f"crop={side}:{side}:{x}:{y},scale={size}:{size}:flags=lanczos,setsar=1,fps=30"
        else:
            hd = s.get("pip_head") or s.get("head")  # podcast.py: the speaker's head (a wide shot's "head" holds both people)
            if hd: x, y, side = gfx_types.pip_window(hd, SW, SH, HAIR, fill)
            else:  # no face found in this piece: the film-wide face point, as before (said, so a wall in the window has a reason)
                print(f"assemble: piece {i} ({s['in']:.1f}-{s['out']:.1f} s) has no head box, {name} on the film face point", file=sys.stderr)
                # the window of the old crop (fill 0.62 of the frame height for a PiP), scaled to this window's fill
                side = int(min(SH, SW, SH * 0.62 / fill * 0.62)) // 2 * 2
                x = int(min(max(fx * SW - side / 2, 0), SW - side)); y = int(min(max(fy * SH - side * 0.42, 0), SH - side))
            ss, gtag = seek(s)
            # "_s<key>": the recording's content, as the main pieces (pg-review 2026-12-09: a recording repaired in place kept
            # its old squares); a panel preview takes a full piece when there is one, else cuts its own quick "_pv" one
            dst = os.path.join(seg_dir, f"{i:04d}_{s['in']:.3f}_{s['out']:.3f}_{x}-{y}-{side}_{size}{'_x' if EXACT else ''}{gtag}"
                                        f"_s{SRC_KEYS.get(s['src'], 'na')}.mkv")
            cpre, ctag = colour(s, ss, d, dst)  # the window has the colour of the full picture around it
            if ctag: dst = dst[:-4] + ctag + ".mkv"
            if SEG_PROXY and not os.path.exists(dst): dst = dst[:-4] + "_pv.mkv"
            src = ["-ss", f"{ss:.4f}", "-i", edl["sources"][s["src"]]]
            vf = ("setpts=PTS-STARTPTS," if EXACT else "") + cpre + f"crop={side}:{side}:{x}:{y},scale={size}:{size}:flags=lanczos,setsar=1,fps=30"
        if not os.path.exists(dst):
            subprocess.run(["ffmpeg", "-v", "error", "-y", *src, "-vf", vf + set_tags, *frames, "-an", "-c:v", "libx264",
                            *SEG_ENC, "-pix_fmt", "yuv420p", dst + ".part.mkv"], check=True)
            os.replace(dst + ".part.mkv", dst)
        return dst

    with ThreadPoolExecutor(CUT_JOBS) as ex:
        files = list(ex.map(cut, range(len(edl["segments"]))))
        found = set(ex.map(colour_key, files))
    if len(found) > 1:  # one track, one set of tags (see above): a mix here loses frames in stage 2
        sys.exit(f"assemble: {name} pieces carry different colour tags {sorted(found)} ({seg_dir}; pieces cut before the"
                 " recording's tags changed: delete that folder, the next run cuts them again)")
    lst = os.path.join(out, f"{name}_concat.txt")
    Path(lst).write_text(timeline.concat_list([os.path.abspath(p) for p in files], [seg_len(sg) for sg in edl["segments"]]))
    track = os.path.join(out, f"{name}.mkv")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", track], check=True)
    return track


pip_track = head_track("pip", [(a, b) for a, b, _ in PIP_SPANS], PS, 0.62) if pips and HT else None
corner_track = head_track("corner", [(o["at"], o["at"] + o["dur"]) for o in corners], CN["size"], CN["fill"]) if corners and HT else None

# stage 2
inputs = ["-i", rough]; fc = []
# stage 2 in windows (chunks.py): which inputs are cards (swapped for a stand-in off screen) and which run frame for frame
# with rough.mkv (seeked with the window)
card_slots, aligned = [], [0]
grade = edl.get("grade", "eq=contrast=1.04:saturation=1.07:gamma=0.98,unsharp=5:5:0.35")
tail = edl.get("tail", 0)
body = timeline.total(edl["segments"], EXACT)
THEME = edl.get("theme")  # build_edl from work/theme.json (themes.py): accent of the progress bar and the PiP frame
# "progress": "fill" = a bar that fills with the film time. true = the old drawbox bar, kept for old EDLs (video-pipeline-panel tests/test_pipeline_compat.py):
# drawbox evaluates its w once, so that bar stands full width from the first frame
pbar = (f",drawbox=x=0:y=ih-8:w=iw*min(t/{body:.3f}\\,1):h=8:color=0x{themes.bar_hex(THEME)}@0.85:t=fill:enable=lt(t\\,{body:.3f})"
        if edl.get("progress") and edl.get("progress") != "fill" else "")
# the tail: settb first, or tpad steps its clones 33 ms (the 1/1000 time base of rough.mkv) instead of 1/30 s and two of every
# 300 land on the same frame and are dropped (v5 long: "last window has 4089 frames, not 4091"); the windows cut this same text
TAIL_PAD = f",settb=1/{chunks.FPS},tpad=stop_mode=clone:stop_duration={tail}" if tail else ""
fc.append(f"[0:v]{grade}" + TAIL_PAD + pbar + "[v0]")
last = "v0"
# stock b-roll (build_edl "broll"): full-frame cutaway under graphics and captions, picture only (the voice goes on);
# its inputs come after the graphics and the pip images, so their input numbers stay as they were
BROLL = edl.get("broll", [])
i_broll = 1 + len(edl.get("overlays", [])) + (PIP_INPUTS if pips else 0)
for k, b in enumerate(BROLL):
    # cut in the filter, not with input -ss/-itsoffset: a seek lets pre-roll frames through (a frozen frame before "at")
    ss = b.get("ss", 0.0)
    # on the frame grid like the cards (framing.card_frames_window): the clip ran one frame into the card that starts where
    # it ends, so the card's face box showed the clip's face (2026-12-24); its frames [f0, f1) end on the card's first
    f0, f1 = framing.card_frames_window(b["at"], b["dur"], chunks.FPS)
    fc.append(f"[{i_broll + k}:v]trim=start={ss:.3f}:duration={b['dur'] + 0.1:.3f},setpts=PTS-STARTPTS,"
              f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},setsar=1,fps=30,"
              f"tpad=stop_mode=clone:stop=1,trim=end_frame={f1 - f0},settb=1/{chunks.FPS},setpts=PTS-STARTPTS+{f0},"  # whole frames: f0/FPS
              f"format=yuv420p[br{k}]")  # in seconds it was rounded down to the frame before, one frame of the face early
    fc.append(f"[{last}][br{k}]overlay=eof_action=pass:format=auto[vb{k}]"); last = f"vb{k}"
# the source windows over the face (their inputs come right after the b-roll ones), under the cards and the PiP circle
if SRCWIN:  # layout() refuses 9:16: only a film with windows asks for it
    _swfc, last = source_window.filters(SRCWIN, i_broll + len(BROLL), source_window.layout(W, H, PS), last, E)
    fc += _swfc
# 9:16 "web" card with layout "split" (build_edl.py): the face goes in a box under the card, over the card's own background.
# The box is cut from the picture before the cards (the same frame, zooms included). In that picture the face is at its
# recorded height fy in unzoomed shots and at TY in zoomed ones, so the box aims between the two and puts that point at 58 %
# of its height: the box is wide, so it holds less height than the frame, and aiming at TY alone cut the top of the head
# off (2026-10-31 short1 demo: fy 0.42, TY 0.48)
splits = [o for o in edl.get("overlays", []) if o.get("split")] if vertical else []
# a card may set its own box ("face_box" [x, y, w, h], "face_anchor" = where the face point sits in the box height,
# build_edl.py copies them): a short card leaves room, so the box starts right under it and runs off the bottom edge
R = gfx_types.SPLIT["radius"]
sgroups = {}
for o in splits: sgroups.setdefault((tuple(o.get("face_box") or gfx_types.SPLIT["face_box"]), float(o.get("face_anchor", 0.58)), float(o.get("face_zoom", 1.0)), int(o.get("breakout", 0))), []).append(o)
# "breakout": HR px (spec key, ref study cause 4): the box is a tile and the person's head breaks out HR px above its top edge.
# The tile and the head come from ONE tall crop (tile + HR rows above it, face_anchor = face point in that tall box); breakout.py
# (matte/.venv) writes the person matte of that crop, frame for frame with rough.mkv, and the cut-out person goes over the tile.
BRK = {}  # group index -> matte file
seg_starts = starts[1:]  # jump cuts in rough.mkv: the same frame-rounded piece lengths rough.mkv was cut with (seg_len)
if splits:
    fc.append(f"[{last}]split={len(sgroups) + 1}[vsb]" + "".join(f"[splitsrc{i}]" for i in range(len(sgroups)))); last = "vsb"
    for i, ((bx, by, bw, bh), anc, fz, hr) in enumerate(sgroups):
        if hr > 0:
            if fz < 1.0: sys.exit("assemble: \"breakout\" needs face_zoom 1.0 (the head comes from the same picture as the tile)")
            bt, ch, y0 = framing.tall_crop(W, H, (fy + TY) / 2 * H, bw, bh, hr, anc)
            grp = sgroups[((bx, by, bw, bh), anc, fz, hr)]
            win = ",".join(f"{o['at']:.3f}-{o['at'] + o['dur']:.3f}" for o in grp)
            BRK[i] = os.path.join(out, f"breakout_{i}.mkv")
            mpy = str(Path(__file__).resolve().parent / "matte" / ".venv" / "bin" / "python")
            if not os.path.exists(mpy): sys.exit(f"assemble: \"breakout\" needs the matting venv {mpy} (README: text behind the speaker)")
            with cpu_budget.heavy_slot(f"breakout {i} of {os.getcwd()}"):  # one matte at a time on this machine
                subprocess.run([mpy, str(Path(__file__).resolve().parent / "breakout.py"), "--src", rough, "--crop", f"{W}:{ch}:0:{y0}",
                                "--size", f"{bw}:{bt}", "--win", win, "--cuts", ",".join(f"{c:.3f}" for c in seg_starts),
                                "--out", BRK[i]], check=True)
            fc.append(f"[splitsrc{i}]crop={W}:{ch}:0:{y0},scale={bw}:{bt}:flags=lanczos,format=yuva444p,split=2[sft{i}][stall{i}]")
            fc.append(f"[stall{i}]crop={bw}:{bh}:0:{hr}[sf{i}]")
        elif fz >= 1.0:
            ch = min(round(bh * W / bw / 2) * 2, H)  # source rows that fill the box at its width
            y0 = int(min(max((fy + TY) / 2 * H - ch * anc, 0), H - ch))
            fc.append(f"[splitsrc{i}]crop={W}:{ch}:0:{y0},scale={bw}:{bh}:flags=lanczos,format=yuva444p[sf{i}]")
        else:  # "face_zoom" < 1: the picture smaller in the middle of the box, its blurred copy filling the box (face not too close)
            iw = int(bw * fz) // 2 * 2; ch = min(round(bh * W / iw / 2) * 2, H); ih = round(ch * iw / W / 2) * 2
            y0 = int(min(max((fy + TY) / 2 * H - ch * anc, 0), H - ch))
            fc.append(f"[splitsrc{i}]crop={W}:{ch}:0:{y0},split=2[sa{i}][sb{i}]")
            fc.append(f"[sb{i}]scale={bw}:-2:flags=bicubic,crop={bw}:{bh}:0:(ih-{bh})*{anc},boxblur=30:2,eq=brightness=-0.06[sbg{i}]")
            fc.append(f"[sa{i}]scale={iw}:{ih}:flags=lanczos[sin{i}]")
            fc.append(f"[sbg{i}][sin{i}]overlay={(bw - iw) // 2}:{bh - ih},format=yuva444p[sf{i}]")
# ASM_UNTIL=breakout (precheck_short.sh): stop here, after the pieces, rough.mkv and breakout.py's check of the head, before anything
# needs the graphics card. The test render reuses all of it
if UNTIL == "breakout":
    print(f"assemble: ASM_UNTIL=breakout, {len(BRK)} breakout tile(s) checked")
    sys.exit(0)
# 9:16 "float" with layout "corner" (build_edl.py): the face in a circle in the corner over a full-screen card; the square is
# cut around the face the same way as the split box (between fy and TY), a little wider than the head so the circle holds it whole
HD = int(CN["size"] * CN.get("halo", 0)) // 2 * 2 if corners else 0  # a blurred copy of the circle's picture around it (Kamil 2026-10-31)
# plan "corner_halo": "accent" = the glow in the theme accent instead of the blurred picture (film 2: a red shirt made a red
# smear around the circle; the published shorts have a soft glow, Kamil 2026-11-15 "bycie w kolku bylo duzo lepiej zrobione")
HALO_VF = (f"scale={HD}:{HD}:flags=bicubic,drawbox=x=0:y=0:w=iw:h=ih:color=0x{themes.bar_hex(THEME)}:t=fill" if edl.get("corner_halo") == "accent"
           else f"scale={HD}:{HD}:flags=bicubic,boxblur=34:3")
if corners and not HT:  # an old EDL: the square from the picture before the cards
    fc.append(f"[{last}]split=2[vcb][cornsrc]"); last = "vcb"
    cs = int(W * 0.80) // 2 * 2
    cy0 = int(min(max((fy + TY) / 2 * H - cs * 0.48, 0), H - cs)); cx0 = (W - cs) // 2
    fc.append(f"[cornsrc]crop={cs}:{cs}:{cx0}:{cy0},scale={CN['size']}:{CN['size']}:flags=lanczos,format=yuva444p" + (",split=2[cf][chs]" if HD else "[cf]"))
    if HD: fc.append(f"[chs]{HALO_VF},format=yuva444p[chb]")
# picture-in-picture: face cam in the corner on top of full-screen slides
pip_x, pip_y, pip_en = 0, 0, "0"  # set below when the film has picture-in-picture overlays (pips, PS, pip_track: stage 1)
if pips and not HT:  # an old EDL: the window from the picture before the cards
    fc.append(f"[{last}]split=2[vbase][pipsrc]"); last = "vbase"
    cs = int(SH * 0.62) // 2 * 2
    px0 = int(min(max(fx * SW - cs / 2, 0), SW - cs)); py0 = int(min(max(fy * SH - cs * 0.42, 0), SH - cs))
    fc.append(f"[pipsrc]crop={cs}:{cs}:{px0}:{py0},scale={PS}:{PS}:flags=lanczos,format=yuva444p[pf]")
if pips:
    M = 72
    pip_en = "+".join(f"between(t{E},{a:.3f}{E},{b:.3f})" for a, b, _ in PIP_SPANS)
    pip_x, pip_y = W - PS - M, H - PS - M - 20
def card_frames(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=nb_read_packets", "-of", "csv=p=0", f], capture_output=True, text=True, check=False)
    if r.returncode or not r.stdout.strip().isdigit():
        sys.exit(f"assemble: card {f}: ffprobe cannot count its frames ({r.stderr.strip()[:200] or 'no output'}); re-render the card")
    return int(r.stdout.strip())


def card_window(o: dict) -> tuple[int, int] | None:
    """the card's output frames [first, end) (framing.card_frames_window); None = a card with no length"""
    return framing.card_frames_window(o["at"], o["dur"], chunks.FPS) if "dur" in o else None


def frames_en(o: dict, cut_end: float = 0.0) -> str:
    """enable= over the card's own frames (framing.frames_between): split and corner cards always have a length"""
    return framing.frames_between(o["at"], o["dur"], cut_end, chunks.FPS, E)


for k, o in enumerate(edl.get("overlays", [])):
    card_slots.append((len(inputs), o["at"], o.get("dur", float("inf"))))  # no length = on screen in every window
    cw = card_window(o)  # the card starts on its first own frame (it was put on the nearest one to "at", the box on the next)
    inputs += [*CARD_IN, "-itsoffset", f"{(cw[0] / chunks.FPS if cw else o['at']):.6f}", "-i", o["file"]]
    sc = f"scale={W}:{H}," if vertical or PROXY else ""  # a dry run's draft cards are half the frame (render.mjs GFX_DRAFT):
    # up to the frame, as before the drafts (the picture is scaled to 640x360 at the end); a full-size card passes unscaled
    hold = framing.card_hold(o["dur"], card_frames(o["file"]), chunks.FPS) if "dur" in o else 0.0  # framing.card_hold: a card moved
    pad_n = max(0, cw[1] - cw[0] - card_frames(o["file"])) if cw else 0  # the file fills its own frames: a 274-frame card in
    # a 275-frame window left the box and the head one frame alone (under card_hold's half frame)
    hd = f"tpad=stop_mode=clone:stop_duration={hold:.3f}," if hold else ""  # onto its cut ends with its window, not before
    if cw:  # and ends on its last own frame, the one the box and the head end on (a longer file showed a frame past them)
        hd = (f"tpad=stop_mode=clone:stop={pad_n + 1}," if pad_n or hold else "") + f"trim=end_frame={cw[1] - cw[0]},"
    if o.get("switch"):  # switches.join: the file's own fade-out is dropped and its last full frame held to the new end; cut
        keep = max(1, card_frames(o["file"]) - switches.TAIL_FRAMES)  # there under the next screen, or faded while that one comes
        sw = cw or framing.card_frames_window(o["at"], o["dur"], chunks.FPS)  # a switch card always has a length
        total = sw[1] - sw[0]; pad = max(0, total - keep)  # in frames: a rounded duration could leave the last frame out
        hd = f"trim=end_frame={keep}," + (f"tpad=stop_mode=clone:stop={pad + 1}," if pad else "") + f"trim=end_frame={total},"
        if o["switch"] == "with":
            hd += f"format=yuva444p10le,fade=t=out:st={o['at'] + o['dur'] - switches.SWITCH_S:.3f}:d={switches.SWITCH_S}:alpha=1,"
    fc.append(f"[{k+1}:v]{sc}{hd}format=yuva444p10le[g{k}]")
    fc.append(f"[{last}][g{k}]overlay=eof_action=pass:format=auto[v{k+1}]"); last = f"v{k+1}"
if pips:
    frame = themes.pip_frame(THEME)
    inputs += ["-loop", "1", "-i", str(Path(__file__).resolve().parent / "gfx" / "pip_mask.png"), "-loop", "1", "-i", frame]
    i_mask = 1 + len(edl.get("overlays", [])); i_frame = i_mask + 1; i_pip = i_frame + 1
    if HT:
        aligned.append(len(inputs)); inputs += ["-i", pip_track]
        fc.append(f"[{i_pip}:v]{grade},format=yuva444p[pf]")  # the same grade as the full picture
    fc.append(f"[{i_mask}:v]format=gray,scale={PS}:{PS}[pm]")
    fc.append("[pf][pm]alphamerge[pip]")
    # the frame asset is made for a 600 px window (gfx/pip_assets.mjs: 40 px of room around it); another pip_size scales the frame
    # with the window. A 680 px frame behind a 450 px window showed as an accent slab right of and under the person (Kamil
    # 2026-11-23 "jak dajesz kogos w rogu to musi wypelniac cala przestrzen"). 600 px stays byte for byte as before.
    fpad = round(PS * 40 / 600); fsize = PS + 2 * fpad
    frame_in = f"{i_frame}:v"
    if fsize != 680:
        fc.append(f"[{frame_in}]scale={fsize}:{fsize}:flags=lanczos[pfr]"); frame_in = "pfr"
    # the frame and the window are one layer on the window's own clock, and that layer fades with its screen (switches.py:
    # the circle popped in 0.25 s after its card and out 0.3 s before it, Kamil 2026-12-14 "nie w tym samym czasie")
    fc.append("[pip]split=3[pipa][pipb][pipc]")
    fc.append(f"[pipb]scale=4:4,format=gray,geq=lum=255*({switches.alpha_expr(PIP_SPANS, E)}),scale={fsize}:{fsize}:flags=neighbor[pfade]")
    fc.append(f"[pipc]scale={fsize}:{fsize},format=yuva444p,lutyuv=a=0[pcv]")
    fc.append(f"[pcv][{frame_in}]overlay=0:0:format=auto:shortest=1[pcv1]")
    fc.append(f"[pcv1][pipa]overlay={fpad}:{fpad}:format=auto[pcv2]")
    fc.append("[pcv2]format=yuva444p,split[pc0][pc1]")
    fc.append("[pc1]alphaextract[pca]"); fc.append("[pca][pfade]blend=all_mode=multiply[pca2]")
    fc.append("[pc0][pca2]alphamerge[circ]")
    fc.append(f"[{last}][circ]overlay={pip_x - fpad}:{pip_y - fpad}:enable={pip_en}:" + ("eof_action=pass" if HT else "shortest=1") + "[vpp]"); last = "vpp"
for b in BROLL:
    # a downloaded file: only the MP4 demuxer and local reads (an HLS playlist named .mp4 could open other files/URLs)
    inputs += ["-protocol_whitelist", "file", "-f", "mov", "-t", f"{b.get('ss', 0.0) + b['dur']:.3f}", "-i", b["file"]]
inputs += source_window.inputs(SRCWIN)  # numbered right after the b-roll (source_window.filters above counts on it)
# the card fades out over its last 0.35 s (gfx/count_lib.mjs FADE_OUT); the box goes half-way through, when the card is half
# transparent, so neither a bare box on the full-frame face nor a box over a gone card shows for more than ~5 frames
SPLIT_OUT = 0.18
for i, (((bx, by, bw, bh), anc, fz, hr), grp) in enumerate(sgroups.items()):  # after the cards, so the box sits on the card's background
    mask = os.path.join(out, f"split_mask_{bw}x{bh}.png")  # white box, top corners rounded (alpha of the face box)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=white:s={bw}x{bh}", "-frames:v", "1", "-vf",
                    f"format=gray,geq=lum='if(lt(Y,{R})*(lt(X,{R})*gt(hypot({R}-X,{R}-Y),{R})+gt(X,{bw - R})*gt(hypot(X-{bw - R},{R}-Y),{R})),0,255)'",
                    mask], check=True)
    i_smask = sum(1 for a in inputs if a == "-i"); inputs += ["-loop", "1", "-i", mask]
    s_en = "+".join(frames_en(o, 0 if o.get('no_fade_out') else SPLIT_OUT) for o in grp)
    fc.append(f"[{i_smask}:v]format=gray[sm{i}]")
    fc.append(f"[sf{i}][sm{i}]alphamerge[sbox{i}]")
    fc.append(f"[{last}][sbox{i}]overlay={bx}:{by}:enable={s_en}:shortest=1[vsp{i}]"); last = f"vsp{i}"
    if i in BRK:  # the cut-out person over the tile: the head above its top edge, the rest lies on the same pixels
        i_bm = sum(1 for a in inputs if a == "-i"); aligned.append(len(inputs)); inputs += ["-i", BRK[i]]  # frame for frame with rough.mkv
        fc.append(f"[{i_bm}:v]format=gray[bm{i}]")
        fc.append(f"[sft{i}][bm{i}]alphamerge[sper{i}]")
        fc.append(f"[{last}][sper{i}]overlay={bx}:{by - hr}:enable={s_en}:eof_action=pass[vbk{i}]"); last = f"vbk{i}"
if corners:  # after the cards: a ring in the theme accent, the face circle on it
    D, RG = CN["size"], CN["ring"]; cmask = os.path.join(out, "corner_mask.png"); cring = os.path.join(out, "corner_ring.png")
    r = D / 2
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=white:s={D}x{D}", "-frames:v", "1", "-vf",
                    f"format=gray,geq=lum='if(lte(hypot(X-{r - 0.5},Y-{r - 0.5}),{r - 1}),255,0)'", cmask], check=True)
    Dr = D + 2 * RG; rr = Dr / 2; acc = themes.bar_hex(THEME)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x{acc}:s={Dr}x{Dr}", "-frames:v", "1", "-vf",
                    f"format=rgba,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='if(lte(hypot(X-{rr - 0.5},Y-{rr - 0.5}),{rr - 1}),255,0)'", cring], check=True)
    i_cm = sum(1 for a in inputs if a == "-i"); inputs += ["-loop", "1", "-i", cmask, "-loop", "1", "-i", cring]
    if HT:
        aligned.append(len(inputs)); inputs += ["-i", corner_track]
        fc.append(f"[{i_cm + 2}:v]{grade},format=yuva444p" + (",split=2[cf][chs]" if HD else "[cf]"))  # the same grade as the full picture
        if HD: fc.append(f"[chs]{HALO_VF},format=yuva444p[chb]")
    c_en = "+".join(frames_en(o, 0 if o.get('no_fade_out') else SPLIT_OUT) for o in corners)
    fc.append(f"[{i_cm}:v]format=gray[cm]")
    fc.append("[cf][cm]alphamerge[cbox]")
    if HD:  # the halo: blurred picture fading out from the circle's edge to nothing at its own edge
        hmask = os.path.join(out, "corner_halo.png"); hr = HD / 2
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=white:s={HD}x{HD}", "-frames:v", "1", "-vf",
                        f"format=gray,geq=lum='clip(255*(1-(hypot(X-{hr},Y-{hr})-{r})/({hr}-{r})),0,255)*0.85'", hmask], check=True)
        i_hm = sum(1 for a in inputs if a == "-i"); inputs += ["-loop", "1", "-i", hmask]
        fc.append(f"[{i_hm}:v]format=gray[hm]"); fc.append("[chb][hm]alphamerge[chalo]")
        hx, hy = int(CN["x"] + r - hr), int(CN["y"] + r - hr)
        fc.append(f"[{last}][chalo]overlay={hx}:{hy}:enable={c_en}:shortest=1[vch]"); last = "vch"
    fc.append(f"[{last}][{i_cm + 1}:v]overlay={CN['x'] - RG}:{CN['y'] - RG}:enable={c_en}:shortest=1[vcr]")
    fc.append(f"[vcr][cbox]overlay={CN['x']}:{CN['y']}:enable={c_en}:shortest=1[vcc]"); last = "vcc"
for k, fr in enumerate(edl.get("frames") or []):  # news_frame.py: the news bar at the top, over the cards, under the captions
    i_fr = sum(1 for a in inputs if a == "-i"); inputs += ["-loop", "1", "-i", fr["png"]]
    en = framing.frames_between(fr["t0"], fr["t1"] - fr["t0"], 0.0, chunks.FPS, E)  # half-frame margins, as the cards: no frame twice or none
    sc = fr.get("scroll")  # the ticker strip runs to the left: x = x0 - speed * (t - t0), overlay evaluates x on every frame
    fx = f"'{sc['x0']}-{sc['speed']}*(t-{sc['t0']})'" if sc else "0"
    fc.append(f"[{last}][{i_fr}:v]overlay=x={fx}:y={int(fr['y'])}:enable={en}:shortest=1[vnf{k}]"); last = f"vnf{k}"
if edl.get("subs"):
    fc.append(f"[{last}]subtitles='{edl['subs']}':force_style='{edl.get('sub_style','')}'[vs]"); last = "vs"
if edl.get("progress") == "fill":  # overlay evaluates x on every frame
    # barely there: 6 px at half strength (Kamil 2026-11-23 "na dole taki pasek leciutko widoczny od poczatku video"). Last in the
    # chain, over cards and captions: drawn first it was hidden under every full-screen card (short i9, Kamil 2026-12-05)
    fc.append(f"color=c=0x{themes.bar_hex(THEME)}@0.5:s={W}x6:r=30,format=rgba[pbar]")
    fc.append(f"[{last}][pbar]overlay=x='-w+w*min(t/{body:.3f},1)':y=H-6:shortest=1:enable='lt(t,{body:.3f})'[vbar]"); last = "vbar"
# the sound graph (audio_mix.py; the precheck measures the same one); none for the picture alone: a repair of the voice writes files
ainputs, afc = audio_mix.graph(edl, rough, out, tail) if not PICTURE_ONLY else ([], [])
if PROXY:
    fc.append(f"[{last}]scale={'360:640' if vertical else '640:360'}:flags=bilinear[vpx]"); last = "vpx"
ART = PIC_DIR or out  # the film, its stage-2 args and windows
os.makedirs(ART, exist_ok=True)
final = os.path.join(ART, edl.get("out_name", "final.mp4"))
vpart, apart = final + ".video.mp4", final + ".audio.m4a"


def picture_args(enc: video_enc.Encoder) -> list[str]:
    graph, label = video_enc.map_label(fc, last, enc)
    return ["ffmpeg", "-v", "error", "-y", *enc.pre, *inputs, "-filter_complex", ";".join(graph), "-map", f"[{label}]", "-an",
            *enc.codec, vpart]


args = picture_args(ENC)
aargs = ["ffmpeg", "-v", "error", "-y", *ainputs, "-filter_complex", ";".join(afc), "-map", "[a]",
         "-c:a", "aac", "-b:a", "256k", "-ac", "2", apart]
margs = ["ffmpeg", "-v", "error", "-y", "-i", vpart, "-i", apart, "-map", "0:v", "-map", "1:a", "-c", "copy",
         "-movflags", "+faststart", final]
# the exact stage-2 commands next to the film: a render killed for memory or time can be rerun and measured by hand
Path(ART, "assemble.args.json").write_text(json.dumps(args, ensure_ascii=False, indent=0))  # the picture (heavy) run
if not PICTURE_ONLY:
    Path(out, "assemble.audio.args.json").write_text(json.dumps({"audio": aargs, "mux": margs}, ensure_ascii=False, indent=0))
# the dip preflight (words_check.py mix): every said word over the bed, from this audio graph, before the picture. Only for a
# film with its plan next to the EDL (run_v4: edl_<n>.json + edl_<n>.txt + plan_<n>.json); VP_WORDS_MIX=off: none
EDL_TXT = Path(sys.argv[1]).with_suffix(".txt")
if os.environ.get("VP_WORDS_MIX", "on") != "off" and EDL_TXT.is_file() and not SEG_PROXY and not PICTURE_ONLY:
    early("words_mix", [sys.executable, os.path.join(HERE, "words_check.py"), "mix",
                        os.path.join(out, "assemble.audio.args.json"), str(EDL_TXT)])
# the long's sound, judged before its picture is drawn (K136, Kamil 2026-12-07 "staly poziom glosnosci muzyki", "nie bylo realnych
# fx"): the music at one heard level under him and heard effects in every minute, on this audio graph, so a dry run does not
# render for an hour on a mix that fails after it. No off switch: run_v4 runs both on the finished long anyway (music_ok).
# MUSIC_CHECK=off (run_v4, with a waiver in the plan): a film with no beds, nothing to measure
if EDL_TXT.name == "edl_long.txt" and not SEG_PROXY and os.environ.get("MUSIC_CHECK", "on") != "off" and not PICTURE_ONLY:
    early("music_level", [sys.executable, os.path.join(HERE, "music_check.py"), os.path.join(out, "assemble.audio.args.json"), "--long"])
    early("sfx_heard", [sys.executable, os.path.join(HERE, "sfx_audible.py"), out, "--long"])


def packets(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=nb_read_packets", "-of", "csv=p=0", f], capture_output=True, text=True, check=True)
    return int(r.stdout.strip())


def picture_in_windows(enc: video_enc.Encoder):
    """The picture run in time windows (chunks.py). A window already made by the same command is kept, so a render
    stopped half-way goes on from there. Every window but the last must hold exactly its frames, or the join would shift
    the picture against the sound."""
    total = round(body * chunks.FPS)
    wins = chunks.windows(total, CHUNK)
    cdir = os.path.join(ART, "chunks"); os.makedirs(cdir, exist_ok=True)
    pad = TAIL_PAD
    parts, todo = [], []
    for n, w in enumerate(wins):
        a = chunks.window_args(inputs, card_slots, aligned, fc, w, last, pad, enc.codec, "", pre=enc.pre, tail=enc.tail,
                               threads=WINDOW_THREADS)
        dst = os.path.join(cdir, f"{n:03d}_{chunks.key(a)}.mkv"); a[-1] = dst + ".part.mkv"
        parts.append(dst)
        if not os.path.exists(dst):
            todo.append((n, w, a, dst))

    def make(job):
        n, w, a, dst = job
        print(f"assemble: window {n + 1}/{len(wins)} frames {w[0]}-{w[1] if w[1] is not None else 'end'}", flush=True)
        subprocess.run(a, check=True)
        os.replace(a[-1], dst)
    cap = chunks.cgroup_memory_max()
    print(f"assemble: {WINDOW_JOBS} window(s) at once, {WINDOW_THREADS} threads each"
          f" (unit MemoryMax {f'{cap / 2**30:.0f} GB' if cap else 'none'})", flush=True)
    with ThreadPoolExecutor(max(1, min(WINDOW_JOBS, len(todo)))) as ex:  # VP_WINDOW_JOBS windows at once
        futs = [ex.submit(make, j) for j in todo]
        try:
            for f in as_completed(futs):
                f.result()  # the first failed window raises here (CalledProcessError), as in the one-by-one loop
                rough_check()  # a failed early check stops the windows not started yet
        except BaseException:
            for f in futs:
                f.cancel()  # windows not started yet are dropped; the ones running finish (kept by key for a rerun)
            raise
    for n, (w, dst) in enumerate(zip(wins, parts, strict=True)):
        got = packets(dst)
        if w[1] is not None and got != w[1] - w[0]:
            sys.exit(f"assemble: window {n + 1} has {got} frames, not {w[1] - w[0]} ({dst})")
        # the last window runs to the end of the graph: the rest of the film plus the tail pad (tpad may round by a frame)
        want = total - w[0] + round(tail * chunks.FPS) if w[1] is None else got
        if abs(got - want) > 1:
            sys.exit(f"assemble: last window has {got} frames, not {want} (film {total} + tail) ({dst})")
    lst = os.path.join(cdir, "concat.txt")
    lens = [(w[1] - w[0]) / chunks.FPS if w[1] is not None else None for w in wins]  # exact: .mkv rounds to whole ms
    Path(lst).write_text(timeline.concat_list([os.path.abspath(p) for p in parts], lens))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", vpart], check=True)
    if (got := packets(vpart)) != (want := sum(packets(p) for p in parts)):
        sys.exit(f"assemble: joined picture has {got} frames, the windows {want}")
    for f in os.listdir(cdir):  # windows of an older command or input (other key) will not be used again
        if f.endswith(".mkv") and os.path.join(cdir, f) not in parts:
            os.remove(os.path.join(cdir, f))


if not PICTURE_ONLY:
    subprocess.run(aargs, check=True)
# <out>/chunks/ keeps the windows of the last run (a rerun with the same inputs reuses them); deleting it is always safe.
# one run when the film fits in one window; VP_CHUNK_S=0 forces the one run (the old way). The small picture (--dry,
# --proxy) goes through the windows too: the card decoders are the same size whatever the output, and the dry long's
# one run (~100 card inputs) reached 41.7 GB anon and was killed at its 40 GB cap (2026-11-14 21:04)
CHUNK = float(os.environ.get("VP_CHUNK_S", chunks.CHUNK_S))  # the same window length for the one-run test and the windows
# VP_WINDOW_JOBS: windows made at once (chunks.DEFAULT_JOBS; 1 = one by one as before); measure: docs/gpu-2026-11-28.md
WINDOW_JOBS = chunks.fit_memory(chunks.jobs(os.environ.get("VP_WINDOW_JOBS")), chunks.cgroup_memory_max())
# threads of each window: the heavy budget shared by the default number of windows, the same whatever VP_WINDOW_JOBS says,
# because libx264 with another thread count makes another (bit-different) picture: windows made 1 or 3 at a time must give
# the same film (tests/test_window_jobs.py). Capped, not ffmpeg's one-per-core per window (2026-12-08: 13695 tasks, oomd)
WINDOW_THREADS = cpu_budget.per_job(chunks.DEFAULT_JOBS)


def picture(enc: video_enc.Encoder) -> None:
    if CHUNK <= 0 or len(chunks.windows(round(body * chunks.FPS), CHUNK)) == 1:
        subprocess.run(picture_args(enc), check=True)
    else:
        picture_in_windows(enc)


print(f"assemble: video encoder {video_enc.describe(ENC)}", flush=True)
try:
    picture(ENC)
except (subprocess.CalledProcessError, SystemExit) as e:
    if ENC.name != "vaapi":
        raise
    # a driver or encoder fault on the GPU, or windows with the wrong frame count (picture_in_windows exits): the whole
    # picture again on libx264 (windows are keyed by their command, so no VAAPI window is joined with a libx264 one)
    why = f"exit {e.returncode}" if isinstance(e, subprocess.CalledProcessError) else str(e.code)
    print(f"assemble: the VAAPI encode failed ({why}); the picture again with libx264", file=sys.stderr, flush=True)
    ENC = video_enc.x264(PROXY)
    print(f"assemble: video encoder {video_enc.describe(ENC)} (fallback)", flush=True)
    Path(ART, "assemble.args.json").write_text(json.dumps(picture_args(ENC), ensure_ascii=False, indent=0))
    picture(ENC)
rough_check(wait=True)  # before the film is put together: a doubled rough cut is never a finished film
if PICTURE_ONLY:  # no sound, no master: style_measure reads the picture only
    os.replace(vpart, final)
    print("OK", final, "(picture only)")
    sys.exit(0)
subprocess.run(margs, check=True)
os.remove(vpart); os.remove(apart)
if "master" in edl and (DRY or not PROXY):  # the whole mix to its loudness and true peak (master_audio.py, plan "master", {} = defaults); previews stay quick
    import master_audio
    rep = master_audio.master_in_place(final, edl["master"])
    print("master", rep["before"], "->", rep["after"])
print("OK", final)
