#!/usr/bin/env python3
"""style_measure.py: layout + pacing numbers of one Short, to compare our Shorts with the reference band (house-style.md).

Usage:  style_measure.py VIDEO.mp4 [-o out.json] [--debug-dir DIR]
Output: one JSON per video with: layout states + share of time, face/tile geometry, scene cuts,
visual-change intervals, longest static hold, hook (first 2 s), overlay safe-zone usage, element-count proxy.
Needs: ffmpeg/ffprobe, python3, numpy, cv2 (no models, no network). Runs ~1 s per 30 s of video.

ALL THRESHOLDS (change here only; calibrated 2026-12-01 on 89 reference Shorts, report COMPONENT-C1 outside git):
  SCENE_T      = 0.30   ffmpeg scene score (brief: scene>0.3), computed on a 270x480 area-downscaled copy (speed).
  W,H          = 108x192 analysis frame (area-downscaled, 1 px = 10 source px at 1080x1920).
  STEP         = 0.1 s  visual-change sampling step.
  PIX_T        = 12     gray levels. |frame(t)-frame(t-STEP)| >= 12 counts as a changed pixel. h264 re-encode
                        noise after area downscale stays < ~6 levels (measured: static card frames give 0 changed px).
  CHG_ANY      = 0.002  of frame px (about 41 analysis px = one short caption word). A step above it is a "change".
  CHG_MAJOR    = 0.03   of frame px: a card/screen swap, wipe, clip start. Used for "major change" intervals.
  JUMP_T       = 0.25   of frame px changed in one STEP over the WHOLE frame (face included): a cut, punch-in or zoom jump.
                        A talking head moves 0.02-0.13 per step, a cut 0.4-0.97 (measured on our short v7, 2026-12-04).
                        change_picture = zone change OR jump, so a face-only stretch with a punch-in is not "static"
                        (the zone above the head is empty on a full-face frame and never changes).
  LIVE_T       = 2      gray levels; a px is 'live' if |diff|>=2 on >= LIVE_RATE of the frames in a 0.5 s window
  LIVE_RATE    = 0.5    (camera noise + motion of real footage; flat graphics are exactly 0 after h264 skip blocks).
  FACE         = YuNet (cv2.FaceDetectorYN, score>=0.6, 360x640 input, 4 fps) largest box; env YUNET_ONNX overrides model path.
  FULLFACE_YC  = 0.58   face centre y / H: < -> face fills frame (full face), >= -> face tile in lower part (split). Valley of the bimodal yc histogram over 24k samples of 80 videos (peaks 0.44 and 0.68, valley 0.56-0.60).
  UI zones (YouTube Shorts UI): top 13 %, bottom 20 %, right 14 % of frame.
Caveat: cartoon faces in drawn Shorts fire the face detector, so layout shares of drawn Shorts are noise; check with --debug-dir.
"""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import cv2
import numpy as np

SCENE_T = 0.30; W, H = 108, 192; STEP = 0.1; PIX_T = 12; CHG_ANY = 0.002; CHG_MAJOR = 0.03; JUMP_T = 0.25
LIVE_T = 2; LIVE_RATE = 0.5; FULLFACE_YC = 0.58
SAMPLE = 0.25  # layout sampling step, s
# the cards' zone of a short: the top 70 % of the frame, over the face tile (the tile = the lower 30 %, gfx_types SPLIT):
# counted on the whole frame, the room behind the face read as eight pieces where the cards had three or four (2026-12-19)
CARD_ZONE = 0.70
YUNET = os.environ.get('YUNET_ONNX', str(Path(__file__).resolve().parent / 'models' / 'face_detection_yunet_2023mar.onnx'))


MIN_DUR = 1.0  # s; shorter clips have no 0.5 s layout window and no visual-change steps to measure
MAX_DUR = 180.0  # s; longest reference Short is 180 s; the whole clip is decoded into RAM (about 2 GB at 10 min)
RUN_TIMEOUT = 600  # s per ffmpeg/ffprobe call; a 180 s Short decodes in ~10 s


def run(cmd, text=False):
    """subprocess.run with check; on failure exit with the command's own stderr instead of a bare traceback"""
    try:
        p = subprocess.run(cmd, capture_output=True, text=text, check=False, timeout=RUN_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise SystemExit(f'style_measure: {cmd[0]} timed out after {RUN_TIMEOUT} s (broken file?)') from None
    if p.returncode:
        err = p.stderr if text else p.stderr.decode(errors='replace')
        raise SystemExit(f"style_measure: {cmd[cmd.index('-i') + 1] if '-i' in cmd else cmd[-1]}: {cmd[0] if cmd[0] != 'nice' else cmd[3]} failed: {err.strip()[-400:]}")
    return p


def probe(path):
    """width, height, fps, duration of the VIDEO stream (the container duration counts a longer audio track too)"""
    j = json.loads(run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                        'stream=width,height,r_frame_rate,duration:format=duration', '-of', 'json', path], text=True).stdout)
    if not j.get('streams'): raise SystemExit(f"style_measure: {path}: no video stream")
    s = j['streams'][0]; n, d = s['r_frame_rate'].split('/')
    if float(d) == 0 or float(n) == 0: raise SystemExit(f"style_measure: {path}: no frame rate ({s['r_frame_rate']})")
    try:
        dur = float(s['duration'] if s.get('duration') not in (None, 'N/A') else j['format']['duration'])
    except (KeyError, ValueError):
        raise SystemExit(f"style_measure: {path}: no duration in ffprobe output") from None
    if dur < MIN_DUR: raise SystemExit(f"style_measure: {path}: video is {dur:.2f} s, need >= {MIN_DUR} s")
    if dur > MAX_DUR: raise SystemExit(f"style_measure: {path}: video is {dur:.0f} s, max {MAX_DUR:.0f} s (Shorts only; whole clip is decoded into RAM)")
    return int(s['width']), int(s['height']), float(n) / float(d), dur


def scene_cuts(path):
    p = run(['nice', '-n', '19', 'ffmpeg', '-v', 'info', '-i', path, '-vf', f"scale=270:480:flags=area,select='gt(scene,{SCENE_T})',showinfo",
             '-an', '-f', 'null', '-'], text=True)
    return [round(float(m), 3) for m in re.findall(r'pts_time:([0-9.]+)', p.stderr)]


def decode(path):
    p = run(['nice', '-n', '19', 'ffmpeg', '-v', 'error', '-i', path, '-an', '-vf', f'scale={W}:{H}:flags=area,format=bgr24',
             '-f', 'rawvideo', '-'])
    return np.frombuffer(p.stdout, np.uint8).reshape(-1, H, W, 3)


def det_box(face_row):
    """YuNet box on the 360x640 detector frame -> int box (x, y, w, h) on the 108x192 analysis frame (both 0.3x)"""
    fx, fy, fw, fh = (float(v) * W / 360 for v in face_row[:4])
    return int(fx), int(fy), max(1, int(fw)), max(1, int(fh))


def layout_state(box):
    """None -> 'graphic'; face centre above FULLFACE_YC of the height -> 'full_face' (face fills frame), else 'split' (tile below)"""
    if box is None: return 'graphic'
    _, y, _, bh = box
    return 'full_face' if (y + bh / 2) / H < FULLFACE_YC else 'split'


def runs(mask):
    """start indices and lengths of True runs"""
    m = np.concatenate([[0], mask.astype(np.int8), [0]]); d = np.diff(m)
    s = np.where(d == 1)[0]; e = np.where(d == -1)[0]
    return s, e - s


def q(a, ps=(10, 50, 90)):
    return {f'p{p}': (round(float(np.percentile(a, p)), 3) if len(a) else None) for p in ps}


def face_frames(path):
    """YuNet detector + the video at 4 fps, 360x640 (the detector's input size)"""
    if not os.path.isfile(YUNET): raise SystemExit(f'style_measure: face model missing: {YUNET} (set YUNET_ONNX)')
    det = cv2.FaceDetectorYN.create(YUNET, '', (360, 640), 0.6)
    pr = run(['nice', '-n', '19', 'ffmpeg', '-v', 'error', '-i', path, '-an', '-vf', 'fps=4,scale=360:640:flags=area', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'])
    return det, np.frombuffer(pr.stdout, np.uint8).reshape(-1, 640, 360, 3)


def layout_samples(gray, det, det_frames, dur, fps_eff, win_frames):
    """one sample per SAMPLE s: live-pixel share, largest face box (analysis frame), layout state"""
    samples = []
    for ts in np.arange(0, dur - 0.5, SAMPLE):
        first = int(ts * fps_eff)
        win = gray[first:min(len(gray), first + win_frames)]
        if len(win) < 3: continue
        live = (np.abs(np.diff(win, axis=0)) >= LIVE_T).mean(0) >= LIVE_RATE
        sample: dict[str, Any] = {'t': round(float(ts), 2), 'live_frac': float(live.mean()), 'face': False}
        _, faces = det.detect(det_frames[min(len(det_frames) - 1, round((ts + 0.25) * 4))]) if len(det_frames) else (None, None)
        if faces is not None and len(faces):
            x, y, bw, bh = det_box(faces[int(np.argmax(faces[:, 2] * faces[:, 3]))])
            sample.update(face=True, area=bw * bh, bbox=[x, y, bw, bh], yc=float((y + bh / 2) / H), xc=float((x + bw / 2) / W))
        sample['state'] = layout_state(sample['bbox'] if sample['face'] else None)
        samples.append(sample)
    return samples


def tile_top(frame, box):
    """Split layout: walk up from the face middle while the colour stays the tile background; px at 1080x1920 or None.
    Background = median BGR of 2 columns left and right of the face at face mid height; a row belongs to the tile while
    >= 60 % of those columns match it within 28 BGR distance. Starts at face mid: the head may stand above the tile."""
    f = frame.astype(np.int16)
    x, y, bw, bh = box; mid = y + bh // 2
    a0, a1 = max(0, int(x - .7 * bw)), max(1, int(x - .3 * bw)); b0, b1 = min(W - 1, int(x + 1.3 * bw)), min(W, int(x + 1.7 * bw))
    if a1 - a0 < 2 and b1 - b0 < 2: return None

    def sides(r0, r1):
        return np.vstack([f[r0:r1, a0:a1].reshape(-1, 3), f[r0:r1, b0:b1].reshape(-1, 3)])
    bg = np.median(sides(mid - 2, mid + 3), axis=0)
    top = mid
    for row in range(mid - 1, int(.2 * H), -1):
        if (np.abs(sides(row, row + 1) - bg).sum(1) <= 28).mean() < 0.6: break
        top = row
    return int(top * 10) if mid - 3 > top > int(.25 * H) else None


def layout_summary(samples, dur):
    """share of time per state, switches, state run lengths, split and full-face geometry"""
    states = [smp['state'] for smp in samples]
    names = ('full_face', 'split', 'graphic')
    switches = sum(1 for i in range(1, len(states)) if states[i] != states[i - 1])
    runs_s, start = [], 0
    for i in range(1, len(states) + 1):
        if i == len(states) or states[i] != states[i - 1]:
            runs_s.append((states[i - 1], (i - start) * SAMPLE)); start = i
    out = {'layout': {'share_of_time': {nm: round(states.count(nm) / len(states), 3) for nm in names} if states else {},
                      'sample_step_s': SAMPLE, 'state_switches': switches, 'switch_per_min': round(switches / dur * 60, 2),
                      'state_runs_s': {nm: q([r for st, r in runs_s if st == nm]) for nm in names}}}
    split = [smp for smp in samples if smp['state'] == 'split']
    if split:
        tops = [smp['tile_top_px'] for smp in split if smp.get('tile_top_px')]
        out['split'] = {'n_samples': len(split), 'tile_top_px': q(tops) if tops else None, 'tile_top_known': len(tops),
                        'graphic_h_frac': q([t / 1920 for t in tops]) if tops else None,
                        'face_h_px': q([smp['bbox'][3] * 10 for smp in split]), 'face_yc': q([smp['yc'] for smp in split])}
    full = [smp for smp in samples if smp['state'] == 'full_face']
    if full: out['full_face'] = {'face_h_px': q([smp['bbox'][3] * 10 for smp in full]), 'face_yc': q([smp['yc'] for smp in full])}
    return out


def change_masks(gray, samples, fps_eff):
    """changed pixels every STEP s, the 'screen' zone (rows above the head, or the whole frame with no face) and step times.
    Person motion (gestures, mouth) cannot reach the zone, so it measures graphic/overlay changes."""
    step = max(1, round(STEP * fps_eff))
    idx = np.arange(step, len(gray), step)
    changed = np.abs(gray[idx] - gray[idx - step]) >= PIX_T          # (steps, H, W)
    zone = np.zeros_like(changed)
    for m, frame_i in enumerate(idx):
        smp: dict[str, Any] = samples[min(len(samples) - 1, int(frame_i / fps_eff / SAMPLE))] if samples else {'face': False}
        if smp['face']:
            box: list[int] = smp['bbox']
            zone[m, :max(0, int(box[1] - 0.6 * box[3])), :] = True
        else: zone[m] = True
    return changed, zone, idx / fps_eff


def change_series(frac, thr, times, dur):
    """events = runs of steps with changed share >= thr; static hold = longest run below thr (incl. start and end)"""
    on = frac >= thr
    starts_i, _ = runs(on)
    starts = times[starts_i] if len(starts_i) else np.array([])
    gaps = np.diff(starts) if len(starts) > 1 else np.array([])
    _, off_len = runs(~on)
    hold = float(off_len.max() * STEP) if len(off_len) else 0.0
    return {'events': len(starts_i), 'events_per_s': round(len(starts_i) / dur, 3), 'active_step_share': round(float(on.mean()), 3),
            'interval_s': q(gaps), 'interval_mean_s': round(float(gaps.mean()), 3) if len(gaps) else None,
            'longest_static_hold_s': round(hold, 2), 'first_event_s': round(float(starts[0]), 2) if len(starts) else None}


def picture_change(frac_over, frac_any):
    """1.0 on steps where the picture changes for a viewer: a graphic change in the zone or a whole-frame jump (cut/punch-in)"""
    return ((frac_over >= CHG_ANY) | (frac_any >= JUMP_T)).astype(float)


def safe_zone(acc):
    """where non-face changes land: p2-p98 extent and share inside the Shorts UI zones (top 13 %, bottom 20 %, right 14 %)"""
    if acc.sum() <= 0: return None
    ys, xs = np.nonzero(acc)
    weight = acc[ys, xs]

    def wpct(v, pct):
        order = np.argsort(v); cum = np.cumsum(weight[order])
        return float(v[order][np.searchsorted(cum, pct / 100 * cum[-1])])
    total = acc.sum()
    return {'overlay_change_x_p2_p98_px': [round(wpct(xs, 2) * 10), round(wpct(xs, 98) * 10)],
            'overlay_change_y_p2_p98_px': [round(wpct(ys, 2) * 10), round(wpct(ys, 98) * 10)],
            'share_in_top13': round(float(acc[:int(.13 * H)].sum() / total), 3),
            'share_in_bottom20': round(float(acc[int(.80 * H):].sum() / total), 3),
            'share_in_right14': round(float(acc[:, int(.86 * W):].sum() / total), 3)}


def elements_proxy(samples, gray, fps_eff):
    """edge blobs >= 12 px outside the face, every 0.5 s; a proxy: one text line counts as 1-3 blobs"""
    counts, cards = [], []
    for smp in samples[::2]:
        g = gray[min(int(smp['t'] * fps_eff), len(gray) - 1)].astype(np.uint8)
        edges = (cv2.Sobel(g, cv2.CV_16S, 1, 0, ksize=3) ** 2 + cv2.Sobel(g, cv2.CV_16S, 0, 1, ksize=3) ** 2) > 60 ** 2
        edges = cv2.dilate(edges.astype(np.uint8), np.ones((5, 5), np.uint8))
        if smp['face']:
            x, y, bw, bh = smp['bbox']; edges[max(0, y - 6):y + bh + 6, max(0, x - 6):x + bw + 6] = 0
        _, _, stats, cents = cv2.connectedComponentsWithStats(edges)
        big = stats[1:, cv2.CC_STAT_AREA] >= 12
        counts.append(int(np.sum(big)))
        cards.append(int(np.sum(cents[1:, 1][big] < CARD_ZONE * H)))
    return {'blobs': q(counts), 'blobs_cards': q(cards), 'max': max(counts) if counts else 0,
            'note': 'edge blobs >=12 px (35x35 src px) outside face blob; proxy, text lines count as 1-3 blobs; '
                    'blobs_cards: only blobs centred in the top CARD_ZONE of the frame (the cards over the face tile)'}


def debug_sheet(path, debug, samples, frames, fps_eff):
    """contact sheet every 2 s with the layout state and the tile top line, to eyeball the classifier"""
    os.makedirs(debug, exist_ok=True)
    tiles = []
    for smp in samples[::round(2.0 / SAMPLE)][:30]:
        f = cv2.resize(frames[min(len(frames) - 1, int(smp['t'] * fps_eff))].copy(), (W * 2, H * 2), interpolation=cv2.INTER_AREA)
        cv2.putText(f, smp['state'][:5], (4, 20), cv2.FONT_HERSHEY_SIMPLEX, .6, (0, 255, 255), 2)
        if smp.get('tile_top_px'): cv2.line(f, (0, smp['tile_top_px'] // 5), (W * 2 - 1, smp['tile_top_px'] // 5), (0, 0, 255), 1)
        tiles.append(f)
    if not tiles: return
    rows = [np.hstack(tiles[r:r + 10] + [np.zeros_like(tiles[0])] * (10 - len(tiles[r:r + 10]))) for r in range(0, len(tiles), 10)]
    cv2.imwrite(f'{debug}/{Path(path).stem}.png', np.vstack(rows))


def analyse(path, debug=None):
    path = str(path) if not str(path).startswith('-') else './' + str(path)  # a name starting with '-' is not an ffmpeg option
    w0, h0, fps, dur = probe(path)
    frames = decode(path); n = len(frames); fps_eff = n / dur
    gray = np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames]).astype(np.int16)
    out: dict[str, Any] = {'file': path, 'w': w0, 'h': h0, 'fps': round(fps, 3), 'dur': round(dur, 3), 'frames': n}
    cuts = scene_cuts(path)
    gaps = np.diff([0] + cuts + [dur])
    out['cuts'] = {'n': len(cuts), 'per_min': round(len(cuts) / dur * 60, 2), 'times': cuts,
                   'interval_s': q(gaps) if cuts else None, 'max_gap_s': round(float(np.max(gaps)), 2)}
    win_frames = max(2, round(0.5 * fps_eff))
    det, det_frames = face_frames(path)
    samples = layout_samples(gray, det, det_frames, dur, fps_eff, win_frames)
    for smp in samples:
        if smp['state'] == 'split':
            smp['tile_top_px'] = tile_top(frames[min(n - 1, int(smp['t'] * fps_eff) + win_frames // 2)], smp['bbox'])
    out.update(layout_summary(samples, dur))
    changed, zone, times = change_masks(gray, samples, fps_eff)
    frac_any = changed.mean((1, 2))
    frac_over = (changed & zone).sum((1, 2)) / float(H * W)
    out['frac_over_pcts'] = {p: round(float(np.percentile(frac_over, p)), 4) for p in (10, 25, 50, 75, 90)}
    out['change_any_incl_face'] = change_series(frac_any, CHG_ANY, times, dur)
    out['change_overlay_excl_face'] = change_series(frac_over, CHG_ANY, times, dur)
    out['change_major'] = change_series(frac_over, CHG_MAJOR, times, dur)
    out['change_picture'] = change_series(picture_change(frac_over, frac_any), 0.5, times, dur)
    first2 = times < 2.0
    out['hook'] = {'states_0_2s': [smp['state'] for smp in samples if smp['t'] < 2.0], 'cuts_in_2s': sum(1 for c in cuts if c < 2.0),
                   'overlay_change_events_2s': int(runs(frac_over[first2] >= CHG_ANY)[0].size),
                   'major_events_2s': int(runs(frac_over[first2] >= CHG_MAJOR)[0].size),
                   'first_overlay_change_s': out['change_overlay_excl_face']['first_event_s'],
                   'first_frame_mean_luma': round(float(gray[0].mean()), 1)}
    zones = safe_zone((changed & zone).sum(0).astype(float))
    if zones: out['safe_zone'] = zones
    out['elements_proxy'] = elements_proxy(samples, gray, fps_eff)
    out['_samples'] = [{key: v for key, v in smp.items() if key in ('t', 'state', 'yc', 'tile_top_px')} for smp in samples]
    if debug: debug_sheet(path, debug, samples, frames, fps_eff)
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='layout + pacing numbers of one Short (JSON); compare with docs/designs/house-style.md')
    ap.add_argument('video'); ap.add_argument('-o', help='write JSON here (with per-sample states)'); ap.add_argument('--debug-dir')
    a = ap.parse_args()
    r = analyse(a.video, a.debug_dir)
    if a.o: Path(a.o).write_text(json.dumps(r))
    else:
        r.pop('_samples'); print(json.dumps(r, indent=1))
