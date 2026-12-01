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
  CHG_ANY      = 0.002  of frame px (41 px = 410x... ~ one 2-letter caption word region). Step is a "change" above it.
  CHG_MAJOR    = 0.03   of frame px: a card/screen swap, wipe, clip start. Used for "major change" intervals.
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

SCENE_T = 0.30; W, H = 108, 192; STEP = 0.1; PIX_T = 12; CHG_ANY = 0.002; CHG_MAJOR = 0.03
LIVE_T = 2; LIVE_RATE = 0.5; FULLFACE_YC = 0.58
SAMPLE = 0.25  # layout sampling step, s
YUNET = os.environ.get('YUNET_ONNX', str(Path(__file__).resolve().parent / 'models' / 'face_detection_yunet_2023mar.onnx'))


MIN_DUR = 1.0  # s; shorter clips have no 0.5 s layout window and no visual-change steps to measure


def run(cmd, text=False):
    """subprocess.run with check; on failure exit with the command's own stderr instead of a bare traceback"""
    p = subprocess.run(cmd, capture_output=True, text=text, check=False)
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
    dur = float(s.get('duration') or j['format']['duration'])
    if dur < MIN_DUR: raise SystemExit(f"style_measure: {path}: video is {dur:.2f} s, need >= {MIN_DUR} s")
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


def analyse(path, debug=None):
    w0, h0, fps, dur = probe(path)
    fr = decode(path); n = len(fr); fps_eff = n / dur if dur else fps
    gray = np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in fr]).astype(np.int16)
    out = {'file': path, 'w': w0, 'h': h0, 'fps': round(fps, 3), 'dur': round(dur, 3), 'frames': n}
    cuts = scene_cuts(path)
    out['cuts'] = {'n': len(cuts), 'per_min': round(len(cuts) / dur * 60, 2), 'times': cuts,
                   'interval_s': q(np.diff([0] + cuts + [dur])) if cuts else None,
                   'max_gap_s': round(float(np.max(np.diff([0] + cuts + [dur]))), 2)}
    # ---- face box per layout sample (YuNet) ----
    k = max(2, round(0.5 * fps_eff))
    if not os.path.isfile(YUNET): raise SystemExit(f'style_measure: face model missing: {YUNET} (set YUNET_ONNX)')
    det = cv2.FaceDetectorYN.create(YUNET, '', (360, 640), 0.6)
    pr = run(['nice', '-n', '19', 'ffmpeg', '-v', 'error', '-i', path, '-an', '-vf', 'fps=4,scale=360:640:flags=area', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'])
    det_frames = np.frombuffer(pr.stdout, np.uint8).reshape(-1, 640, 360, 3)
    samples = []  # dict per 0.25 s
    for ts in np.arange(0, dur - 0.5, SAMPLE):
        i = int(ts * fps_eff); i2 = min(n, i + k)
        win = gray[i:i2]
        if len(win) < 3: continue
        live = (np.abs(np.diff(win, axis=0)) >= LIVE_T).mean(0) >= LIVE_RATE
        s: dict[str, Any] = {'t': round(float(ts), 2), 'live_frac': float(live.mean())}
        fi = min(len(det_frames) - 1, round((ts + 0.25) * 4))
        _, faces = det.detect(det_frames[fi]) if len(det_frames) else (None, None)
        if faces is not None and len(faces):
            x, y, bw, bh = det_box(faces[int(np.argmax(faces[:, 2] * faces[:, 3]))])
            s.update(face=True, area=bw * bh, bbox=[x, y, bw, bh], yc=float((y + bh / 2) / H), xc=float((x + bw / 2) / W))
        s.setdefault('face', False)
        s['state'] = layout_state(s['bbox'] if s['face'] else None)
        samples.append(s)
    # ---- tile top for split samples: walk up from the face while the colour stays equal to the tile background ----
    # bg colour = median BGR of 2 columns just left+right of the face blob at face mid height; rows above the face top
    # belong to the tile while >=60 % of columns in the face x-span +-14 px match bg within 28 BGR distance.
    for idx, s in enumerate(samples):
        if s['state'] != 'split': continue
        i = min(n - 1, int(s['t'] * fps_eff) + k // 2); f = fr[i].astype(np.int16)
        x, y, bw, bh = s['bbox']; ym = y + bh // 2
        a0, a1 = max(0, int(x - .7 * bw)), max(1, int(x - .3 * bw)); b0, b1 = min(W - 1, int(x + 1.3 * bw)), min(W, int(x + 1.7 * bw))
        def side(r0, r1, f=f, a0=a0, a1=a1, b0=b0, b1=b1):
            return np.vstack([f[r0:r1, a0:a1].reshape(-1, 3), f[r0:r1, b0:b1].reshape(-1, 3)])
        if a1 - a0 < 2 and b1 - b0 < 2: s['tile_top_px'] = None; continue
        bg = np.median(side(ym - 2, ym + 3), axis=0)
        top = ym
        for yy in range(ym - 1, int(.2 * H), -1):
            row = side(yy, yy + 1)
            if (np.abs(row - bg).sum(1) <= 28).mean() >= 0.6: top = yy
            else: break
        s['tile_top_px'] = int(top * 10) if top < ym - 3 and top > int(.25 * H) else None  # walk starts at face mid: the head may stand above the tile (morenicksaraev)
    st_ = [s['state'] for s in samples]
    share = {k_: round(st_.count(k_) / len(st_), 3) for k_ in ('full_face', 'split', 'graphic')} if st_ else {}
    out['layout'] = {'share_of_time': share, 'sample_step_s': SAMPLE}
    # state switches
    sw = [samples[i]['t'] for i in range(1, len(samples)) if st_[i] != st_[i - 1]]
    out['layout']['state_switches'] = len(sw); out['layout']['switch_per_min'] = round(len(sw) / dur * 60, 2)
    # smoothed switches (ignore flicker < 1 s): run lengths of states
    rl = []; cur = 0
    for i in range(1, len(st_) + 1):
        if i == len(st_) or st_[i] != st_[i - 1]: rl.append((st_[i - 1], (i - cur) * SAMPLE)); cur = i
    out['layout']['state_runs_s'] = {k_: q([r for s_, r in rl if s_ == k_]) for k_ in ('full_face', 'split', 'graphic')}
    sp = [s for s in samples if s['state'] == 'split']
    if sp:
        tt = [s['tile_top_px'] for s in sp if s.get('tile_top_px')]
        fh = [s['bbox'][3] * 10 for s in sp]
        out['split'] = {'n_samples': len(sp), 'tile_top_px': q(tt) if tt else None, 'tile_top_known': len(tt),
                        'graphic_h_frac': q([t / 1920 for t in tt]) if tt else None,
                        'face_h_px': q(fh), 'face_yc': q([s['yc'] for s in sp])}
    ff = [s for s in samples if s['state'] == 'full_face']
    if ff: out['full_face'] = {'face_h_px': q([s['bbox'][3] * 10 for s in ff]), 'face_yc': q([s['yc'] for s in ff])}
    # ---- visual change at STEP ----
    st_n = max(1, round(STEP * fps_eff))
    idx = np.arange(st_n, n, st_n)
    d = np.abs(gray[idx] - gray[idx - st_n])
    big = d >= PIX_T                                    # (m,H,W)
    # exclude face blob region (nearest sample's bbox, padded) for the 'overlay' series
    fb_mask = np.zeros_like(big)
    for m_, ii in enumerate(idx):
        si = min(len(samples) - 1, int(ii / fps_eff / SAMPLE))
        if samples[si]['face']:
            x, y, bw, bh = samples[si]['bbox']; pad = 6
            fb_mask[m_, max(0, y - pad):y + bh + pad, max(0, x - pad):x + bw + pad] = True
    frac_any = big.mean((1, 2))
    # 'screen' zone = everything that is not person: rows above the head (face top - 0.6 face h) when a face is present,
    # whole frame when no face. Person motion (gestures, mouth) cannot reach it, so it measures graphic/overlay changes.
    zone = np.zeros_like(big)
    for m_, ii in enumerate(idx):
        si = min(len(samples) - 1, int(ii / fps_eff / SAMPLE))
        if samples[si]['face']:
            x, y, bw, bh = samples[si]['bbox']; zone[m_, :max(0, int(y - 0.6 * bh)), :] = True
        else: zone[m_] = True
    frac_over = (big & zone).sum((1, 2)) / float(H * W)
    tt_ = idx / fps_eff
    def series(frac, thr):
        on = frac >= thr; s_, _ = runs(on)
        starts = tt_[s_] if len(s_) else np.array([])
        iv = np.diff(starts) if len(starts) > 1 else np.array([])
        # static hold = longest stretch of steps below thr (seconds), includes video start/end
        _, off_l = runs(~on)
        hold = float(off_l.max() * STEP) if len(off_l) else 0.0
        return {'events': len(s_), 'events_per_s': round(len(s_) / dur, 3), 'active_step_share': round(float(on.mean()), 3),
                'interval_s': q(iv), 'interval_mean_s': round(float(iv.mean()), 3) if len(iv) else None,
                'longest_static_hold_s': round(hold, 2), 'first_event_s': round(float(starts[0]), 2) if len(starts) else None}
    out['frac_over_pcts'] = {p: round(float(np.percentile(frac_over, p)), 4) for p in (10, 25, 50, 75, 90)}
    out['change_any_incl_face'] = series(frac_any, CHG_ANY)
    out['change_overlay_excl_face'] = series(frac_over, CHG_ANY)
    out['change_major'] = series(frac_over, CHG_MAJOR)
    # ---- hook: first 2 s ----
    h_s = [s for s in samples if s['t'] < 2.0]
    m2 = tt_ < 2.0
    out['hook'] = {'states_0_2s': [s['state'] for s in h_s], 'cuts_in_2s': sum(1 for c in cuts if c < 2.0),
                   'overlay_change_events_2s': int(runs(frac_over[m2] >= CHG_ANY)[0].size),
                   'major_events_2s': int(runs(frac_over[m2] >= CHG_MAJOR)[0].size),
                   'first_overlay_change_s': out['change_overlay_excl_face']['first_event_s'],
                   'first_frame_mean_luma': round(float(gray[0].mean()), 1)}
    # ---- overlay safe zones: where do non-face changes land ----
    acc = (big & zone).sum(0).astype(float)
    if acc.sum() > 0:
        ys, xs = np.nonzero(acc)
        wgt = acc[ys, xs]
        def wp(v, p):
            o = np.argsort(v); cw = np.cumsum(wgt[o]); return float(v[o][np.searchsorted(cw, p / 100 * cw[-1])])
        zones = {'top13': float(acc[:int(.13 * H)].sum() / acc.sum()), 'bottom20': float(acc[int(.80 * H):].sum() / acc.sum()),
                 'right14': float(acc[:, int(.86 * W):].sum() / acc.sum())}
        out['safe_zone'] = {'overlay_change_x_p2_p98_px': [round(wp(xs, 2) * 10), round(wp(xs, 98) * 10)],
                            'overlay_change_y_p2_p98_px': [round(wp(ys, 2) * 10), round(wp(ys, 98) * 10)],
                            'share_in_top13': round(zones['top13'], 3), 'share_in_bottom20': round(zones['bottom20'], 3),
                            'share_in_right14': round(zones['right14'], 3)}
    # ---- element-count proxy: edge blobs outside face, at 0.5 s ----
    counts = []
    for si, s in enumerate(samples[::2]):
        i = int(s['t'] * fps_eff); g = gray[min(i, n - 1)].astype(np.uint8)
        e = (cv2.Sobel(g, cv2.CV_16S, 1, 0, ksize=3) ** 2 + cv2.Sobel(g, cv2.CV_16S, 0, 1, ksize=3) ** 2) > 60 ** 2
        e = cv2.dilate(e.astype(np.uint8), np.ones((5, 5), np.uint8))
        if s['face']:
            x, y, bw, bh = s['bbox']; e[max(0, y - 6):y + bh + 6, max(0, x - 6):x + bw + 6] = 0
        _, _, stt, _ = cv2.connectedComponentsWithStats(e)
        counts.append(int(np.sum(stt[1:, cv2.CC_STAT_AREA] >= 12)))
    out['elements_proxy'] = {'blobs': q(counts, (10, 50, 90)), 'max': max(counts) if counts else 0,
                             'note': 'edge blobs >=12 px (35x35 src px) outside face blob; proxy, text lines count as 1-3 blobs'}
    out['_samples'] = [{k_: v for k_, v in s.items() if k_ in ('t', 'state', 'yc', 'tile_top_px')} for s in samples]
    if debug:
        os.makedirs(debug, exist_ok=True)
        tiles = []
        for s in samples[::round(2.0 / SAMPLE)][:30]:
            i = min(n - 1, int(s['t'] * fps_eff)); f = fr[i].copy(); f = cv2.resize(f, (108 * 2, 192 * 2), interpolation=cv2.INTER_AREA)
            cv2.putText(f, s['state'][:5], (4, 20), cv2.FONT_HERSHEY_SIMPLEX, .6, (0, 255, 255), 2)
            if s.get('tile_top_px'): cv2.line(f, (0, s['tile_top_px'] // 5), (215, s['tile_top_px'] // 5), (0, 0, 255), 1)
            tiles.append(f)
        rows = [np.hstack(tiles[r:r + 10] + [np.zeros_like(tiles[0])] * (10 - len(tiles[r:r + 10]))) for r in range(0, len(tiles), 10)]
        base = path.split('/')[-1].rsplit('.', 1)[0]
        cv2.imwrite(f'{debug}/{base}.png', np.vstack(rows))
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('video'); ap.add_argument('-o'); ap.add_argument('--debug-dir')
    a = ap.parse_args()
    r = analyse(a.video, a.debug_dir)
    if a.o: Path(a.o).write_text(json.dumps(r))
    else:
        r.pop('_samples'); print(json.dumps(r, indent=1))
