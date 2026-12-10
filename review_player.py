#!/usr/bin/env python3
"""review_player.py: Kamil watches the edited film before the full render and leaves notes at the pause.

    python3 review_player.py <work> <film> [--video <mp4>] [--port 8791] [--no-browser]

Kamil 2026-11-15: "jak jest zedytowany do konca ze wszystkimi zoomami ... wyskakuje filmik przed renderem i moge go sobie
obejrzec i skomentowac i dopiero sobie renderujesz". The dry render (run_v4.sh DRY=1, assemble.py --dry) is that film: the
same cut, zooms, cards, PiP, captions, music and master, in a small picture. This serves it on 127.0.0.1 with a page:
play, pause (Space) -> a box at that second -> Enter saves the note. Each note keeps the film second, the recording second
and the words said there (EDL segments + transcript), so the fix lands on the right words even after the cut moves.

Notes: <work>/review_notes_<film>.json {"film", "video", "notes": [{"t", "src", "words", "text"}], "done": bool}.
"Gotowe" sets done: the editor fixes every note, then the full render. Nothing here renders or edits a plan.

One page for every short (Kamil 2026-12-05, NOTES_LOG 123): "dopisujesz kolejne w tym samym local hoście, opisane który jest
który, dla każdego osobne okienko komentarzy", the film not stretched over half the screen:
    python3 review_player.py add <work> <film> --video <mp4> --label "D1 · ..."   -> prints the short's id (hub.json entry)
    python3 review_player.py hub [--port 8790]                                     -> serves every registered short
Hub list: $VP_REVIEW_HUB (default ~/.local/state/vp-review/hub.json), re-read on every page load, so a new dry run shows up.
"Wyślij notatki: popraw" (NOTES_LOG 124, "cały system się przy okazji uczy, żeby takiego błędu już nie powtórzyć"): = done,
and every note goes to style/kamil_inbox.jsonl; readiness.py fails while an inbox note has no item (a rule with its
gate, or "one_off" with why it teaches nothing general), so no run, dry or full, starts before the lesson is in the system;
notes typed but not sent go there too when a new cut puts the notes file away (NOTES_LOG 126).
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import re
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import review_gate
from retime_cards import film_to_source

PAGE = """<!doctype html><meta charset="utf-8"><title>Podgląd: {film}</title>
<style>body{{background:#111;color:#eee;font:16px system-ui;margin:0;display:flex;gap:16px;padding:16px}}
video{{height:72vh;width:auto;max-width:60vw;background:#000}}#side{{flex:1;min-width:300px}}
#box{{display:none;margin:8px 0}}#box textarea{{width:100%;height:70px;font:16px system-ui}}
li{{margin:6px 0;cursor:pointer}}li span{{color:#8cf}}button{{font:16px system-ui;padding:6px 12px}}</style>
<div><video id="v" src="/video" controls preload="auto"></video>
<p id="speed">Tempo: <button data-r="1">1x</button> <button data-r="1.25">1.25x</button> <button data-r="1.5">1.5x</button> <button data-r="1.75">1.75x</button> <button data-r="2">2x</button></p>
<p>Spacja = pauza i notatka w tym miejscu. Enter zapisuje, Esc anuluje. Klik notatki = skok.</p></div>
<div id="side"><div id="box"><b id="at"></b><textarea id="tx" placeholder="co poprawić w tym miejscu"></textarea></div>
<ol id="list"></ol><button id="done">Gotowe: obejrzane, popraw i renderuj</button> <span id="st"></span></div>
<script>
const v=document.getElementById('v'),box=document.getElementById('box'),tx=document.getElementById('tx'),
 at=document.getElementById('at'),list=document.getElementById('list'),st=document.getElementById('st');
let notes=[];const mmss=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0');
async function load(){{notes=(await (await fetch('/notes')).json()).notes;draw()}}
function draw(){{list.innerHTML='';notes.forEach((n,i)=>{{const li=document.createElement('li');
 li.innerHTML='<span>'+mmss(n.t)+'</span> '+n.text.replace(/</g,'&lt;')+' <a href="#" data-i="'+i+'">usuń</a>';
 li.onclick=e=>{{if(e.target.dataset.i!==undefined){{e.preventDefault();del(+e.target.dataset.i)}}else{{v.currentTime=n.t}}}};
 list.appendChild(li)}})}}
async function post(u,b){{try{{const r=await fetch(u,{{method:'POST',body:JSON.stringify(b)}});if(!r.ok)throw new Error(r.status+' '+await r.text());
 notes=(await r.json()).notes;draw();st.textContent='';return true}}catch(e){{st.textContent='NIE ZAPISANE: '+e.message;return false}}}}
function del(i){{post('/delete',{{i}})}}
let at_t=0;
function open_(){{v.pause();at_t=v.currentTime;box.style.display='block';at.textContent='notatka w '+mmss(at_t);tx.value='';tx.focus()}}
// leaving the box any way but Esc saves what is typed: a click on the player left it open and the next Space cleared it,
// so only the last note was ever seen and none saved (Kamil 2026-11-23: "powinno byc widac wszystkie notatki")
function commit(){{if(box.style.display!=='block')return;const s=tx.value.trim();box.style.display='none';tx.value='';tx.blur();
 // a failed save puts the text back in the box (ops review 2026-11-23): the note is not lost, Enter tries again
 // (a note opened meanwhile is not overwritten: the failed text then stays in the status line)
 const t=at_t;if(s)post('/note',{{t,text:s}}).then(ok=>{{if(ok)return;
  if(box.style.display==='block'){{st.textContent+=' | '+mmss(t)+' '+s;return}}
  at_t=t;box.style.display='block';at.textContent='NIE ZAPISANE '+mmss(t)+' (Enter = jeszcze raz)';tx.value=s;tx.focus()}})}}
function cancel(){{box.style.display='none';tx.value='';tx.blur()}}
tx.addEventListener('blur',commit);v.addEventListener('play',commit);
// capture on window: a click on the player leaves the focus on <video>, whose own controls take Space before the
// page sees it (Kamil 2026-11-22: "nie da sie zostawiac wiecej niz jedna notatki jak klikam spacje")
v.addEventListener('focus',()=>v.blur());
window.addEventListener('keydown',e=>{{if(document.activeElement===tx){{
  if(e.key==='Enter'&&!e.shiftKey){{e.preventDefault();commit()}}
  if(e.key==='Escape')cancel();return}}
 if(e.code==='Space'){{e.preventDefault();if(v.paused)v.play();else open_()}}}},true);
// speed buttons: the player's own menu needs the focus on <video>, which the page takes away for Space
// (Kamil 2026-11-23: "nie moge kliknac zeby szybciej sluchac"); the choice survives a reload
const RATES=[1,1.25,1.5,1.75,2];
function rate(r){{if(!RATES.includes(r))r=1;v.playbackRate=r;v.defaultPlaybackRate=r;try{{localStorage.setItem('rate',r)}}catch(e){{}}
 document.querySelectorAll('#speed button').forEach(b=>b.style.outline=(+b.dataset.r===r)?'2px solid #8cf':'')}}
document.querySelectorAll('#speed button').forEach(b=>b.onclick=()=>{{rate(+b.dataset.r);b.blur()}});
let saved=1;try{{saved=+localStorage.getItem('rate')||1}}catch(e){{}}rate(saved);  // a bad or blocked memory = 1x, never a dead page
document.getElementById('done').onclick=async()=>{{await post('/done',{{}});st.textContent='zapisane: '+notes.length+' notatek'}};
load();
</script>"""


def words_at(words: list[dict], src: float, around: float = 2.0) -> str:
    """the words said within `around` s of recording second src (transcript offsets in ms)"""
    got = [w["text"].strip() for w in words if abs(w["offsets"]["from"] / 1000 - src) <= around]
    return " ".join(x for x in got if x)


def note(edl: dict, words: list[dict], t: float, text: str) -> dict:
    """a note at film second t: where it is in the recording and what is said there"""
    src = round(film_to_source(edl.get("segments", []), t), 2)
    return {"t": round(t, 2), "src": src, "words": words_at(words, src), "text": text}


def byte_range(header: str | None, size: int) -> tuple[int, int] | None:
    """(first, last) of an HTTP Range "bytes=a-b" (a video element seeks with it), None = the whole file"""
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", (header or "").strip())
    if not m or (m.group(1) == "" and m.group(2) == ""): return None
    if m.group(1) == "": a, b = max(size - int(m.group(2)), 0), size - 1
    else: a, b = int(m.group(1)), int(m.group(2)) if m.group(2) else size - 1
    return (a, min(b, size - 1)) if a < size else None


def send_notes(state: dict, work: Path, cut: str, inbox: Path, label: str) -> int:
    """append the notes of `state` not yet sent to the inbox (one line each) and mark them; returns how many went"""
    # the cut is in the id: the same note sent again on a later cut is a new lesson, not the learned one (pg-review session data)
    to_send = [(n, hashlib.sha1(f"{work}|{cut}|{n['t']}|{n['text']}".encode()).hexdigest()[:10])
               for n in state.get("notes", []) if not n.get("inbox")]
    if to_send:  # written first, marked after: a failed write leaves the notes unsent, the next press retries (pg-review code-1)
        inbox.parent.mkdir(parents=True, exist_ok=True)
        lines = "".join(json.dumps({"id": i, "date": time.strftime("%Y-%m-%d"), "short": label, "work": str(work),
                                    "t": n["t"], "words": n.get("words", ""), "text": n["text"]}, ensure_ascii=False) + "\n" for n, i in to_send)
        with inbox.open("a") as f:  # one writer at a time across the hub's threads and processes (pg-review session data-3)
            fcntl.flock(f, fcntl.LOCK_EX)
            try: f.write(lines); f.flush()
            finally: fcntl.flock(f, fcntl.LOCK_UN)
        for n, i in to_send:
            n["inbox"] = i
    return len(to_send)


class Review:
    def __init__(self, work: Path, film: str, video: Path, inbox: Path | None = None):
        self.film, self.video, self.work = film, video, work
        self.notes_file = work / f"review_notes_{film}.json"
        self.edl = json.loads((work / f"edl_{film}.json").read_text())
        plan = json.loads((work / f"plan_{film}.json").read_text())
        w = json.loads((work / plan["words"]).read_text())
        self.words = w["transcription"] if isinstance(w, dict) else w
        self.lock = threading.Lock()
        sha = review_gate.edl_sha(work, film)
        self.state = json.loads(self.notes_file.read_text()) if self.notes_file.exists() else {}
        if self.state and self.state.get("cut_sha") != sha:  # another cut: its own review (review_gate.py, pg-review r4)
            # notes typed but never sent ("Wyślij notatki" not pressed) go to the inbox before the file is put away: a re-dry
            # archived 5 notes of D1 unsent and D3-D9 repeated every one of them (Kamil 2026-12-05 "wgl mnie nie słuchasz")
            if inbox is not None and send_notes(self.state, work, str(self.state.get("cut_sha") or "old"), inbox, film):
                self.notes_file.write_text(json.dumps(self.state, ensure_ascii=False, indent=1))
            self.notes_file.replace(self.notes_file.with_name(f"review_notes_{film}.{str(self.state.get('cut_sha') or 'old')[:8]}.json"))
            self.state = {}
        self.state = self.state or {"film": film, "video": str(video), "notes": [], "done": False, "cut_sha": sha}

    def save(self) -> dict:
        self.state["notes"].sort(key=lambda n: n["t"])
        tmp = self.notes_file.with_suffix(".json.part")
        tmp.write_text(json.dumps(self.state, ensure_ascii=False, indent=1)); tmp.replace(self.notes_file)
        return self.state

    def add(self, t: float, text: str) -> dict:
        with self.lock:
            self.state["notes"].append(note(self.edl, self.words, t, text)); self.state["done"] = False
            return self.save()

    def delete(self, i: int) -> dict:
        with self.lock:
            if 0 <= i < len(self.state["notes"]): self.state["notes"].pop(i)
            return self.save()

    def done(self, inbox: Path | None = None, label: str = "") -> dict:
        with self.lock:
            self.state["done"] = True
            self.state["edl_sha"] = review_gate.edl_sha(self.work, self.film)  # the cut he saw (review_gate.py, NOTES_LOG 122)
            if inbox is not None:  # every note is also a lesson for the system (NOTES_LOG 124), sent once
                # the cut is in the id: the same note sent again on a later cut is a new lesson, not the learned one (pg-review session data)
                self.state["sent"] = send_notes(self.state, self.work, self.state["edl_sha"], inbox, label or self.film)
            return self.save()


def handler(rv: Review | None):
    class H(BaseHTTPRequestHandler):
        def log_message(self, format, *args): pass  # quiet: notes and seeks are not news

        def send(self, code: int, body: bytes, ctype: str):
            self.send_response(code); self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

        def do_GET(self):
            if not self.own_host(): return self.send(403, b"other host", "text/plain")
            if rv is None: return self.send(404, b"", "text/plain")  # the hub serves its shorts under /s/<id>/
            if self.path == "/": return self.send(200, PAGE.format(film=rv.film).encode(), "text/html; charset=utf-8")
            return self.serve_get(rv)

        def serve_get(self, rv: Review):
            if self.path == "/notes": return self.send(200, json.dumps(rv.state).encode(), "application/json")
            # the work dir this player serves: run_short.sh checks it, a player of another short on the same port is not ours
            if self.path == "/work": return self.send(200, str(Path(rv.work).resolve()).encode(), "text/plain; charset=utf-8")
            if self.path != "/video": return self.send(404, b"", "text/plain")
            size = rv.video.stat().st_size
            r = byte_range(self.headers.get("Range"), size)
            a, b = r or (0, size - 1)
            self.send_response(206 if r else 200); self.send_header("Content-Type", "video/mp4")
            self.send_header("Accept-Ranges", "bytes"); self.send_header("Content-Length", str(b - a + 1))
            if r: self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
            self.end_headers()
            with rv.video.open("rb") as f:
                f.seek(a); left = b - a + 1
                try:
                    while left > 0:
                        chunk = f.read(min(1 << 20, left))
                        if not chunk: break
                        self.wfile.write(chunk); left -= len(chunk)
                except (BrokenPipeError, ConnectionResetError): pass  # the player seeks and drops the old request

        def do_POST(self):
            if rv is None: return self.send(404, b"", "text/plain")
            return self.serve_post(rv, lambda r: r.done())

        def own_host(self) -> bool:
            """the request names this server: 127.0.0.1 / localhost on our port. A DNS-rebinding page reaches 127.0.0.1 under its
            own name, so its Host (and Origin) is that name and it is refused (pg-review security-1)"""
            addr = self.server.server_address  # (host, port) of the AF_INET server
            port = addr[1] if isinstance(addr, tuple) else 0
            ok = {f"127.0.0.1:{port}", f"localhost:{port}"}
            origin = self.headers.get("Origin")
            return self.headers.get("Host") in ok and (origin is None or origin.removeprefix("http://") in ok)

        def serve_post(self, rv: Review, done):
            if not self.own_host():  # another page in the browser may not write notes
                return self.send(403, b"other origin", "text/plain")
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                if self.path == "/note": st = rv.add(float(body["t"]), str(body["text"])[:2000])
                elif self.path == "/delete": st = rv.delete(int(body["i"]))
                elif self.path == "/done": st = done(rv)
                else: return self.send(404, b"", "text/plain")
            except (ValueError, KeyError, TypeError) as e:
                print(f"review_player: bad {self.path} request: {e!r}", file=sys.stderr)
                return self.send(400, f"bad request: {e!r}".encode(), "text/plain")
            except OSError as e:  # notes or inbox not written (disk, rights): the page says NIE ZAPISANE, nothing is marked sent
                print(f"review_player: {self.path} not saved: {e!r}", file=sys.stderr)
                return self.send(500, f"not saved: {e!r}".encode(), "text/plain")
            self.send(200, json.dumps(st).encode(), "application/json")
    return H


HUB = Path(os.environ.get("VP_REVIEW_HUB") or Path.home() / ".local/state/vp-review/hub.json")
INBOX = Path(os.environ.get("VP_KAMIL_INBOX") or Path(__file__).resolve().parent / "style/kamil_inbox.jsonl")


CODE = hashlib.sha1(Path(__file__).read_bytes()).hexdigest()[:12]


def short_id(work: Path) -> str:
    return hashlib.sha1(str(Path(work).resolve()).encode()).hexdigest()[:8]


def hub_entries(hub: Path = HUB) -> list[dict]:
    try:
        rows = json.loads(hub.read_text()).get("shorts", [])
        return rows if isinstance(rows, list) else []
    except (OSError, ValueError, AttributeError) as e:  # said, not silent: the page shows none until register sets it aside
        if hub.exists(): print(f"review hub: cannot read {hub} ({e}): the next dry run moves it to {hub.name}.broken-<ts>", file=sys.stderr)
        return []


def register(work: Path, film: str, video: Path, label: str, hub: Path = HUB) -> str:
    """add or replace (same work dir) one short on the shared page; newest on top"""
    sid = short_id(work)
    hub.parent.mkdir(parents=True, exist_ok=True)
    with (hub.parent / (hub.name + ".lock")).open("w") as lk:  # two dry runs at once: one read-modify-write at a time
        fcntl.flock(lk, fcntl.LOCK_EX)
        if hub.exists() and not hub_entries(hub) and hub.read_text().strip() not in ("", '{"shorts": []}'):
            hub.replace(hub.with_name(hub.name + f".broken-{int(time.time())}"))  # a corrupt list is kept aside, not overwritten
        rows = [e for e in hub_entries(hub) if e.get("id") != sid]
        rows.insert(0, {"id": sid, "label": label, "work": str(Path(work).resolve()), "film": film, "video": str(Path(video).resolve()),
                        "added": time.strftime("%Y-%m-%d %H:%M")})
        tmp = hub.with_name(f"{hub.name}.{os.getpid()}.part"); tmp.write_text(json.dumps({"shorts": rows}, ensure_ascii=False, indent=1)); tmp.replace(hub)
    return sid


HUB_HEAD = """<!doctype html><meta charset="utf-8"><title>Podgląd shortów</title>
<style>body{background:#111;color:#eee;font:16px system-ui;margin:0;padding:16px}section{border-top:1px solid #333;padding:12px 0}
h2{margin:4px 0 8px;font-size:20px}h2 small{color:#999;font-weight:normal;font-size:14px}.row{display:flex;gap:16px;align-items:flex-start}
video{height:72vh;width:auto;max-width:45vw;background:#000}.side{flex:1;min-width:300px}.box{display:none;margin:8px 0}
.box textarea{width:100%;height:70px;font:16px system-ui}li{margin:6px 0;cursor:pointer}li span{color:#8cf}
button{font:16px system-ui;padding:6px 12px}.send{background:#2a6;color:#fff;border:0;border-radius:4px}pre{white-space:pre-wrap;font-size:12px;color:#bbb}
section.cur h2{color:#8cf}</style>
<p id="speed">Tempo: <button data-r="1">1x</button> <button data-r="1.25">1.25x</button> <button data-r="1.5">1.5x</button>
<button data-r="1.75">1.75x</button> <button data-r="2">2x</button> &nbsp; Spacja = pauza i notatka w aktywnym filmie (podświetlony tytuł).
Enter zapisuje, Esc anuluje. Klik notatki = skok.</p>
"""
HUB_SHORT = """<section id="s-{id}" data-id="{id}"><h2>{label} <small>{added} · {work}</small></h2><div class="row">
<video src="/s/{id}/video" controls preload="metadata"></video><div class="side"><div class="box"><b class="at"></b>
<textarea placeholder="co poprawić w tym miejscu"></textarea></div><ol class="list"></ol>
<button class="send">Wyślij notatki: popraw</button> <span class="st"></span>
<details><summary>porównanie z refami (style_diff)</summary><pre>{diff}</pre></details></div></div></section>
"""
HUB_JS = """<script>
const mmss=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0');let cur=null;const all=[];
function Short(sec){const id=sec.dataset.id,base='/s/'+id,v=sec.querySelector('video'),box=sec.querySelector('.box'),
 tx=sec.querySelector('textarea'),at=sec.querySelector('.at'),list=sec.querySelector('.list'),st=sec.querySelector('.st');
 const c={id,v,tx,notes:[],at_t:0};
 c.draw=()=>{list.innerHTML='';c.notes.forEach((n,i)=>{const li=document.createElement('li');
  li.innerHTML='<span>'+mmss(n.t)+'</span> '+n.text.replace(/</g,'&lt;')+(n.inbox?' <i>(wysłane)</i>':'')+' <a href="#" data-i="'+i+'">usuń</a>';
  li.onclick=e=>{if(e.target.dataset.i!==undefined){e.preventDefault();c.post('/delete',{i:+e.target.dataset.i})}else{v.currentTime=n.t;act()}};
  list.appendChild(li)})};
 c.post=async(u,b)=>{try{const r=await fetch(base+u,{method:'POST',body:JSON.stringify(b)});if(!r.ok)throw new Error(r.status+' '+await r.text());
  const s=await r.json();c.notes=s.notes;c.draw();st.textContent='';return s}catch(e){st.textContent='NIE ZAPISANE: '+e.message;return null}};
 c.open=()=>{act();v.pause();c.at_t=v.currentTime;box.style.display='block';at.textContent='notatka w '+mmss(c.at_t);tx.value='';tx.focus()};
 c.commit=()=>{if(box.style.display!=='block')return;const s=tx.value.trim();box.style.display='none';tx.value='';tx.blur();
  const t=c.at_t;if(s)c.post('/note',{t,text:s}).then(ok=>{if(ok)return;
   if(box.style.display==='block'){st.textContent+=' | '+mmss(t)+' '+s;return}
   c.at_t=t;box.style.display='block';at.textContent='NIE ZAPISANE '+mmss(t)+' (Enter = jeszcze raz)';tx.value=s;tx.focus()})};
 c.cancel=()=>{box.style.display='none';tx.value='';tx.blur()};
 function act(){if(cur)cur.sec.classList.remove('cur');cur=c;sec.classList.add('cur')}c.sec=sec;
 tx.addEventListener('blur',c.commit);v.addEventListener('play',()=>{c.commit();act()});v.addEventListener('focus',()=>v.blur());
 sec.addEventListener('pointerdown',act);
 sec.querySelector('.send').onclick=async()=>{const s=await c.post('/done',{});
  if(s)st.textContent='wysłane: '+s.notes.length+' notatek ('+(s.sent||0)+' nowych do nauki systemu) -> poprawki, potem render'};
 fetch(base+'/notes').then(r=>r.json()).then(s=>{c.notes=s.notes;c.draw()});return c}
document.querySelectorAll('section[data-id]').forEach(s=>all.push(Short(s)));
if(all.length){const h=location.hash.slice(3);(all.find(c=>c.id===h)||all[0]).sec.dispatchEvent(new Event('pointerdown'))}
window.addEventListener('keydown',e=>{const a=all.find(c=>document.activeElement===c.tx);if(a){
  if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();a.commit()}if(e.key==='Escape')a.cancel();return}
 if(e.code==='Space'&&cur){e.preventDefault();if(cur.v.paused)cur.v.play();else cur.open()}},true);
const RATES=[1,1.25,1.5,1.75,2];
function rate(r){if(!RATES.includes(r))r=1;all.forEach(c=>{c.v.playbackRate=r;c.v.defaultPlaybackRate=r});try{localStorage.setItem('rate',r)}catch(e){}
 document.querySelectorAll('#speed button').forEach(b=>b.style.outline=(+b.dataset.r===r)?'2px solid #8cf':'')}
document.querySelectorAll('#speed button').forEach(b=>b.onclick=()=>{rate(+b.dataset.r);b.blur()});
let saved=1;try{saved=+localStorage.getItem('rate')||1}catch(e){}rate(saved);
</script>"""


def esc(x: object) -> str:
    return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def style_diff_text(work: Path) -> str:
    """the dry run's comparison with the ref shorts (run_short.sh step style_diff), shown under the film"""
    f = Path(work) / "style_diff.log"
    return f.read_text(errors="replace")[-4000:] if f.exists() else "jeszcze nie ma (style_diff.log po przebiegu)"


class Hub:
    """every registered short on one page; a short's Review is made again when its preview file changes (a new dry run)"""

    def __init__(self, hub: Path = HUB, inbox: Path = INBOX):
        self.hub, self.inbox, self.lock, self.cache = hub, inbox, threading.Lock(), {}

    def entry(self, sid: str) -> dict | None:
        return next((e for e in hub_entries(self.hub) if e.get("id") == sid), None)

    def review(self, sid: str) -> tuple[Review, dict] | None:
        e = self.entry(sid)
        if not e or not Path(e["video"]).exists():
            return None
        key = (e["video"], Path(e["video"]).stat().st_mtime)
        with self.lock:
            if self.cache.get(sid, (None,))[0] != key:
                self.cache[sid] = (key, Review(Path(e["work"]), e["film"], Path(e["video"]), self.inbox))
            return self.cache[sid][1], e

    def page(self) -> str:
        rows = [e for e in hub_entries(self.hub) if Path(e.get("video", "")).exists()]
        body = "".join(HUB_SHORT.format(id=esc(e["id"]), label=esc(e.get("label") or e["film"]), added=esc(e.get("added", "")),
                                        work=esc(Path(e["work"]).name), diff=esc(style_diff_text(Path(e["work"])))) for e in rows)
        return HUB_HEAD + (body or "<p>Brak shortów: run_short.sh &lt;work&gt; dry dopisuje je tutaj.</p>") + HUB_JS


def hub_handler(hb: Hub):
    base = handler(None)

    class H(base):
        def route(self):
            m = re.fullmatch(r"/s/([0-9a-f]{8})(/[a-z]+)", self.path)
            if not m: return None, None
            got = hb.review(m.group(1))
            return (got, m.group(2)) if got else (False, None)

        def do_GET(self):
            if not self.own_host(): return self.send(403, b"other host", "text/plain")
            if self.path in ("/", "/index.html"): return self.send(200, hb.page().encode(), "text/html; charset=utf-8")
            # "code": the review_player.py this hub runs; run_short.sh restarts a hub that runs older code (pg-review code-3)
            if self.path == "/hub": return self.send(200, json.dumps({"code": CODE, "shorts": hub_entries(hb.hub)}).encode(), "application/json")
            got, sub = self.route()
            if not got: return self.send(404, b"", "text/plain")
            self.rv, self.entry = got
            if sub in ("/notes", "/work", "/video"): self.path = str(sub); return self.serve_get(self.rv)
            return self.send(404, b"", "text/plain")

        def do_POST(self):
            # refuse another host before any file is read: a Review opens (and may archive) its notes (pg-review r2 security-1)
            if not self.own_host(): return self.send(403, b"other host", "text/plain")
            got, sub = self.route()
            if not got: return self.send(404, b"", "text/plain")
            self.rv, e = got; self.path = str(sub)
            return self.serve_post(self.rv, lambda rv: rv.done(hb.inbox, e.get("label", "")))
    return H


def hub_main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="one page with every short's dry film and its notes")
    ap.add_argument("--port", type=int, default=8790); o = ap.parse_args(argv)
    srv = ThreadingHTTPServer(("127.0.0.1", o.port), hub_handler(Hub()))
    print(f"review_player hub: http://127.0.0.1:{o.port}/ <- {HUB}; notes sent to {INBOX}", flush=True)
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
    return 0


def main(argv: list[str]) -> int:
    import argparse
    if argv[:1] == ["hub"]: return hub_main(argv[1:])
    if argv[:1] == ["add"]:
        ap = argparse.ArgumentParser(description="put one short on the shared preview page")
        ap.add_argument("work"); ap.add_argument("film"); ap.add_argument("--video", required=True); ap.add_argument("--label", default="")
        o = ap.parse_args(argv[1:])
        print(register(Path(o.work), o.film, Path(o.video), o.label or Path(o.work).resolve().name)); return 0
    ap = argparse.ArgumentParser(description="watch the dry film, leave notes at the pause")
    ap.add_argument("work"); ap.add_argument("film")
    ap.add_argument("--video"); ap.add_argument("--port", type=int, default=8791); ap.add_argument("--no-browser", action="store_true")
    o = ap.parse_args(argv)
    work, film = Path(o.work).resolve(), o.film
    video = Path(o.video) if o.video else Path(__file__).resolve().parent / "render" / film / f"{film}.mp4"
    if not video.exists(): print(f"review_player: no video {video} (run_v4.sh DRY=1 {film} makes it)", file=sys.stderr); return 2
    rv = Review(work, film, video, INBOX)
    port = o.port
    srv = ThreadingHTTPServer(("127.0.0.1", port), handler(rv))
    url = f"http://127.0.0.1:{port}/"
    print(f"review_player: {url} -> notes in {rv.notes_file}", flush=True)
    if not o.no_browser: webbrowser.open(url)
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
