#!/usr/bin/env python3
"""critic.py plan.json [--fix]  — quality gate ("krytyk") + rule-based fixer ("poprawiacz").
Run from the work dir after build_edl (+ optionally after render: pass --video path).
Checks (thresholds from research, see SKILL.md):
  C1 static stretch: >40 s (long) / >7 s (short) without a visual event (gfx, slide, emphasis zoom, zoom change on cut)
  C2 overlay collisions: two overlays at once; side box during zoom>1.0; slide without pip
  C3 hook: long - first visual event within 15 s; short - visual change within 1.5 s
  C4 shot length: shots <1.0 s in a row (>=3) = choppy
  C5 captions: SRT line <=42 chars, display >=0.83 s; ASS (shorts) words/group <=3, MarginV in safe band
  C6 end screen: a long needs >= 5 s for YouTube end screen elements: tail + an end card over the last live words to the end
  C7 loudness (needs --video): integrated -14 +-1 LUFS, true peak <= -1 dBTP
  C8 text integrity (needs --video): re-transcribe and diff vs kept transcript (missing >=2 words = clipped speech)
  C9 claims: every overlay text containing digits/% must be listed in plan["verified_claims"] (quote cards: info if the numbers were said)
  C10 editing grammar (only with plan["beats"], see style/grammar.json): effects without a moment, moments without their graphic
  C11 stock b-roll (only with plan["broll"], see broll.py): clips that could not be placed
  C12 dead air at a cut edge > 0.6 s (only with plan["edge_fix"] or --edges, see edges.py)
  C13 cut in loud speech, 10 ms RMS > -32 dBFS at the edge (same switch; needs the recording's wav)
--fix applies safe automatic fixes to plan.json (adds emphasis zooms in static stretches; no tail: long.tail_live) and reports the rest.
With plan["beats"] the static-stretch fix forces the strongest detected moment in the stretch instead of a random word."""
import json
import os
import re
import subprocess
import sys
from itertools import pairwise
from pathlib import Path

import edges
import loudness_check
import timeline
from gfx_types import SIDE_BOX, beside

args = sys.argv[1:]; plan_p = args[0]; FIX = "--fix" in args
video = args[args.index("--video") + 1] if "--video" in args else None
P = json.loads(Path(plan_p).read_text()); E = json.loads(Path(P["edl_out"]).read_text())
W = json.loads(Path(P["words"]).read_text())["transcription"]
specs = {s["id"]: s for s in json.loads(Path(P["gfx_specs"]).read_text())} if P.get("gfx_specs") else {}
short = bool(P.get("vertical")); issues = []; fixes = []
# frame-exact pieces (seg_exact, assemble.py) last whole frames: film times from timeline.py, as build_edl.py places cards
EXACT = bool(E.get("seg_exact", P.get("seg_exact")))
segs = E["segments"]; total = timeline.total(segs, EXACT)
def add(code, sev, msg, **kw): issues.append(dict(code=code, sev=sev, msg=msg, **kw))
# findings accepted in the editing panel (exact code + message, with a reason) are not reported again nor auto-fixed
accepted = {(x["code"], x["msg"]) for x in P.get("critic_accept", [])}
# visual events timeline
ev = []; acc = 0.0; prevz = None
for s in segs:
    z = s["zoom"]; zb = z["a"] if isinstance(z, dict) else z
    if prevz is not None and zb != prevz: ev.append((acc, "zoomcut"))
    if isinstance(z, dict) and z["t0"] > 0.01: ev.append((acc + z["t0"], "emph"))
    if isinstance(z, dict) and z["t0"] <= 0.01: ev.append((acc, "drift"))
    if isinstance(z, dict) and z.get("keys"):  # later punches of a long shot (editing grammar keyframes)
        ev += [(acc + ta, "emph") for (ta, za), (tb, zb) in zip(z["keys"], z["keys"][1:]) if zb > za + 0.02 and ta > z["t0"] + 0.01]
    prevz = z["b"] if isinstance(z, dict) else z; acc += timeline.piece_len(s, EXACT)
for o in E.get("overlays", []): ev.append((o["at"], "gfx:" + o["id"]))
for b in E.get("broll", []): ev.append((b["at"], "broll:" + b["id"]))  # cutaway = change of picture
ev.sort()
strong = [t for t, k in ev if k != "drift"]
# C1 (with plan["beats"] the limit is the grammar's rules.<fmt>.max_static, the same number beatfx fills "pace" to)
BEATS = "beats" in P
GRAMMAR: dict = {}  # loaded only for films with moments
if BEATS:
    from beatfx import load_grammar
    GRAMMAR = load_grammar()
lim = GRAMMAR["rules"]["short" if short else "long"]["max_static"] if BEATS else (7.0 if short else 40.0)
pts = [0.0] + strong + [total]
for a, b in pairwise(pts):
    if b - a > lim: add("C1", "warn", f"{b - a:.1f}s bez mocnego wydarzenia wizualnego ({a:.1f}-{b:.1f}s)", at=a, end=b)
# C2
ov = sorted(E.get("overlays", []), key=lambda o: o["at"])
for x, y in pairwise(ov):
    if y["at"] < x["at"] + x["dur"] - 0.05 and specs.get(x["id"], {}).get("type") != "end":
        add("C2", "error", f"nakładanie grafik {x['id']} i {y['id']} ({y['at']:.1f}s)")
for o in ov:  # shorts: a 9:16 top card would cover the hook title (same top band)
    if short and P.get("hook_text") and specs.get(o["id"], {}).get("canvas") == "v" and o["at"] < P.get("hook_dur", 3.0):
        add("C2", "error", f"karta {o['id']} ({o['at']:.1f}s) pod tekstem haka")
acc = 0.0
for s in segs:
    d = timeline.piece_len(s, EXACT); z = s["zoom"]
    # podcast single shot (podcast.py, ADR-0031): the crop is centred on the speaker's face (near mid-screen), not the
    # one-person frame this rule guards; the side card sits beside that face, and a wide shot under it would cover the other person
    podcast_single = "podcast" in E and s.get("shot") in ("L", "R")
    for o in ([] if podcast_single else ov):
        sp = specs.get(o["id"], {})
        if sp.get("type") not in SIDE_BOX or sp.get("canvas") == "v" or beside(sp): continue  # beside the head: zoom allowed
        a0, a1 = max(acc, o["at"]), min(acc + d, o["at"] + o["dur"])  # overlap window in output time
        if a1 <= a0: continue
        if isinstance(z, dict):  # zoom value only during the overlap: a before t0, rising to b after
            zz = z["a"] if acc + z["t0"] >= a1 else max(z["a"], z["b"])
        else: zz = z
        if zz > 1.001: add("C2", "error", f"zoom {zz} pod ramką {o['id']} ({a0:.1f}s)")
    acc += d
# C3
first = strong[0] if strong else total
if not short and first > 15: add("C3", "warn", f"pierwsze wydarzenie wizualne dopiero w {first:.1f}s (hak)")
if short and first > 1.5: add("C3", "warn", f"short: brak zmiany obrazu w 1.5 s (pierwsza w {first:.1f}s)")
# C4
run = 0
for s in segs:
    run = run + 1 if timeline.piece_len(s, EXACT) < 1.0 else 0
    if run >= 3: add("C4", "warn", f"3+ ujęcia <1 s pod rząd przy {s['in']:.1f}s źródła"); run = 0
# C5
if P.get("srt_out") and os.path.exists(P["srt_out"]):
    blocks = Path(P["srt_out"]).read_text().strip().split("\n\n")
    for bl in blocks:
        ln = bl.split("\n")
        if len(ln) < 3: continue
        a, b = [sum(float(x) * m for x, m in zip(t.replace(",", ".").split(":"), (3600, 60, 1))) for t in ln[1].split(" --> ")]
        for t in ln[2:]:
            if len(t) > 42: add("C5", "warn", f"napis >42 znaków: {t[:50]}")
        if b - a < 0.83: add("C5", "info", f"napis krótszy niż 0.83 s: {ln[2][:40]}")
if short and P.get("ass_out") and os.path.exists(P["ass_out"]):
    a = Path(P["ass_out"]).read_text()
    m = re.search(r"Style: Cap,[^\n]*,(\d+),1\n", a); mv = int(m.group(1)) if m else None
    if mv is not None and not (480 <= 1920 - mv - 90 <= 1380 and mv >= 300): add("C5", "warn", f"napisy poza bezpieczną strefą (MarginV={mv})")
# C6: a long needs >= 5 s for YouTube end screen elements: the frozen tail or an end card lying over his last live words to
# the film's end (Kamil 2026-12-06 "freeze na koncu": film_check long.tail_live wants tail <= 0.6 s, so --fix no longer pads)
def end_live_s() -> float:
    ends = [min(o["at"] + o["dur"], total) - o["at"] for o in E.get("overlays", [])
            if specs.get(o["id"], {}).get("type") == "end" and o["at"] + o["dur"] >= total - 1.0]
    return max(ends, default=0.0)
if not short and E.get("tail", 0) + end_live_s() < 5:
    add("C6", "warn", "brak min. 5 s ekranu końcowego: karta end na ostatnich słowach do końca filmu (>= 5 s), nie zamrożony ogon")
# C9
def out_t(ts):  # source time -> finished-video time (-1 when cut)
    if not any(s["in"] <= ts <= s["out"] for s in segs): return -1.0
    return timeline.src2out(ts, segs, EXACT)  # pieces out of source order, frame-exact lengths
def num_key(t):
    """'1 200' / '1.200' / '1,200' -> '1200'; decimals keep one mark: '2.5' / '2,5' -> '2,5'; no digit -> ''."""
    t = re.sub(r"[^\d.,]", "", t).strip(".,")
    return re.sub(r"[.,](?=\d{3}(?!\d))", "", t).replace(".", ",") if re.search(r"\d", t) else ""
ok = set(P.get("verified_claims", []))
for o in ov:
    sp = specs.get(o["id"], {}); txt = " ".join(str(sp.get(k, "")) for k in ("text", "sub", "html"))
    if re.search(r"\d", re.sub(r"<[^>]+>|animation[^;\"]*|\d+(\.\d+)?(px|s|%;)", "", txt)) and o["id"] not in ok:
        # a card quoting the speaker (spec quote:true, beats.py --gfx) adds no claim if every number on it is said while it
        # is on screen (from 4 s before to 1 s after) — a number said elsewhere in the film does not count
        # numbers compared by value: '1 200' said as two tokens, '1.200' = '1200', '2,5' = '2.5' but != '25'
        toks = [num_key(W[i]["text"]) for k in P["keeps"] for i in range(k[0], k[1] + 1)
                if max(0.0, o["at"] - 4) <= out_t(W[i]["offsets"]["from"] / 1000) <= o["at"] + o["dur"] + 1]  # -1 = not in the film
        said = {"".join(toks[a:b]) for a in range(len(toks)) for b in range(a + 1, min(a + 4, len(toks)) + 1)
                if all(toks[a:b])}
        shown = {num_key(n) for n in re.findall(r"\d+(?:[\s\u00a0.,]\d+)*", txt)}
        if sp.get("quote") and shown <= said:
            add("C9", "info", f"grafika {o['id']}: liczby jak w nagraniu (cytat) — zweryfikuj, jeśli to fakt zewnętrzny")
        else: add("C9", "error", f"grafika {o['id']} zawiera liczby, brak w verified_claims")
# C7/C8
if video:
    m = loudness_check.measure(video)  # the same measure as the shorts loop's loudness_check step
    if m and abs(m[0] - loudness_check.TARGET) > loudness_check.TOL: add("C7", "warn", f"głośność {m[0]} LUFS (cel -14±1)")
    if m and m[1] > loudness_check.PEAK_MAX: add("C7", "error", f"szczyt {m[1]} dBFS (> -1)")
    exp = P["edl_out"].replace(".json", ".txt")
    r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "verify_cut.py"), exp, video], check=False, capture_output=True, text=True).stdout
    for line in r.splitlines():
        if line.startswith("MISSING?"): add("C8", "error", line)
        if line.startswith("expected"): add("C8", "info", line)
# C10 editing grammar (plan has "beats"): every effect needs a moment, moments that ask for a graphic should get one
if BEATS:
    autos = [e for e in P.get("emph", []) if e.get("auto")]
    if autos: add("C10", "info", f"{len(autos)} akcentów bez momentu (auto) — pomijane przez gramatykę montażu")
    for r in E.get("beat_fx", []):
        if r.get("gfx") in ("kw", "list", "chap", "slide", "cta", "define", "note") and r["fx"] not in ("off", "cut") and \
                not any(o["at"] - 4 <= r["at"] <= o["at"] + o["dur"] + 1 for o in ov):
            add("C10", "info", f"moment {r['type']} @{r['at']:.1f}s „{W[r['word']]['text'].strip()}”: sugerowana grafika {r['gfx']}", at=r["at"], word=r["word"])
# C11 stock b-roll (plan has "broll"): clips build_edl.py could not place (cut word, under a graphic, missing file)
for b in E.get("broll_skipped", []):
    at = f"„{b['said']}”" if b.get("said") else (b["word"] if isinstance(b.get("word"), int) else None)
    add("C11", "warn", f"b-roll{f' przy słowie {at}' if at is not None else ''} pominięty: {b['reason']}", **({"word": b["word"]} if isinstance(b.get("word"), int) else {}))
# C12/C13 cut edges (plan has "edge_fix" or --edges): silence from the .sil file, energy from the recording's wav
EF = edges.options(P)
if EF is not None or "--edges" in args or edges.wav_path(P, {}) is not None:  # always, when the recording's wav is there (2026-12-14)
    ef = EF or {}
    sv = [float(x) for x in re.findall(r"silence_(?:start|end): ([0-9.]+)", Path(P["sil"]).read_text())]
    wav = edges.wav_path(P, ef); energy = None
    if wav is None: add("C13", "info", "brak wav nagrania: cięcia w głośnej mowie niesprawdzone")
    else:
        try: energy = edges.Energy(wav)
        except edges.BAD_WAV as e: add("C13", "info", f"wav nagrania nieczytelny ({e}): cięcia w głośnej mowie niesprawdzone")
    wt = [(x["offsets"]["from"] / 1000, x["offsets"]["to"] / 1000) for x in W]
    for code, msg, at in edges.findings(segs, list(zip(sv[::2], sv[1::2])), energy, ef.get("loud_db", edges.LOUD_DB), words=wt):
        add(code, "error" if code == "C13" else "info" if code == "C14" else "warn", msg, at=round(at, 2))  # a cut in speech leaves a letter / a click: blocks (Kamil 2026-12-14 16:42)
skipped = [i for i in issues if (i["code"], i["msg"]) in accepted]
issues = [i for i in issues if (i["code"], i["msg"]) not in accepted]
# fixer: add emphasis zoom in long static stretches (pick sentence start nearest the middle)
if FIX and BEATS:  # intent fix: force the strongest moment already detected in the static stretch, never a random word
    prio = {k: v.get("priority", 0) for k, v in GRAMMAR["beats"].items()}
    for it in [i for i in issues if i["code"] == "C1"]:
        mid = (it["at"] + it["end"]) / 2
        cand = [r for r in E.get("beat_fx", []) if it["at"] + 1 < r["at"] < it["end"] - 1 and r["fx"] in ("spacing", "quiet")]
        if not cand: add("C1", "info", f"{it['at']:.0f}-{it['end']:.0f}s: brak momentu do wzmocnienia — rozważ cięcie"); continue
        r = max(cand, key=lambda r: (prio.get(r["type"], 0), -abs(r["at"] - mid)))
        for bt in P["beats"]:
            if bt["word"] == r["word"] and bt["type"] == r["type"]: bt["force"] = True
        fixes.append(f"moment {r['type']} @word {r['word']} '{W[r['word']]['text'].strip()}' wymuszony ({r['at']:.0f}s)")
    if any(e.get("auto") for e in P.get("emph", [])):
        P["emph"] = [e for e in P["emph"] if not e.get("auto")]; fixes.append("usunięto auto-akcenty bez momentu")
    if fixes:  # atomic: an interrupted write must not leave a truncated plan
        with open(plan_p + ".tmp", "w") as f: json.dump(P, f, ensure_ascii=False)
        os.replace(plan_p + ".tmp", plan_p)
if FIX and not BEATS:
    for it in [i for i in issues if i["code"] == "C1"]:
        mid = (it["at"] + it["end"]) / 2; acc = 0.0; best = None
        for s in segs:
            d = timeline.piece_len(s, EXACT)
            if acc <= mid <= acc + d: tsrc = s["in"] + (mid - acc); break
            acc += d
        else: continue
        used = {e.get("word", e.get("near")) for e in P.get("emph", [])}
        half = (it["end"] - it["at"]) / 2 - 1
        # a stretch that already holds an auto emph and is still static: build_edl did not use it (a full step of the zoom
        # grammar there), so one more would not either. Adding one per run changed the EDL after every dry run (a 2 h film,
        # 2026-12-17: 2041 -> 2204 -> 2367 of them) and dry_run.py refused the full render
        if any(e.get("auto") and isinstance(e.get("word"), int) and e["word"] < len(W)
               and abs(W[e["word"]]["offsets"]["from"] / 1000 - tsrc) < half for e in P.get("emph", [])):
            continue
        kept_idx = {i for k in P["keeps"] for i in range(k[0], k[1] + 1)}
        # candidates: kept words inside this stretch, prefer sentence starts / longer content words, never reuse
        cands = [k for k, w in enumerate(W) if k in kept_idx and k not in used and abs(w["offsets"]["from"] / 1000 - tsrc) < half]
        def score(k, tsrc=tsrc):
            ss = 0 if (k and re.search(r"[.?!,]$", W[k - 1]["text"].strip())) else 1
            return (ss, -len(W[k]["text"].strip()), abs(W[k]["offsets"]["from"] / 1000 - tsrc))
        if cands:
            k = min(cands, key=score)
            P.setdefault("emph", []).append({"word": k, "amt": 0.15 if not short else 0.1, "auto": True})
            fixes.append(f"emph @word {k} '{W[k]['text'].strip()}' ({mid:.0f}s)")
    if fixes: Path(plan_p).write_text(json.dumps(P, ensure_ascii=False))
sev = {"error": 0, "warn": 0, "info": 0}
for i in issues: sev[i["sev"]] += 1
print(f"KRYTYK {os.path.basename(plan_p)}: {sev['error']} błędów, {sev['warn']} ostrzeżeń, {sev['info']} info; długość {total:.1f}s")
for i in issues: print(f" [{i['code']}/{i['sev']}] {i['msg']}")
for f in fixes: print(" FIX:", f)
if "--json" in args:
    Path(args[args.index("--json") + 1]).write_text(json.dumps({"issues": issues, "fixes": fixes, "accepted": skipped, "total": total}, ensure_ascii=False))
sys.exit(1 if sev["error"] else 0)
