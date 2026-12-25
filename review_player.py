#!/usr/bin/env python3
"""review_player.py: Kamil watches the edited film before the full render and leaves notes at the pause.

    python3 review_player.py <work> <film> [--video <mp4>] [--port 8791] [--no-browser]

Kamil 2026-11-15: "jak jest zedytowany do konca ze wszystkimi zoomami ... wyskakuje filmik przed renderem i moge go sobie
obejrzec i skomentowac i dopiero sobie renderujesz". The dry render (run_v4.sh DRY=1, assemble.py --dry) is that film: the
same cut, zooms, cards, PiP, captions, music and master, in a small picture. This serves it on 127.0.0.1 with a page:
play / pause (Space), "Popraw" (T) -> a box at that second -> Enter saves the note. Each note keeps the film second, the recording second
and the words said there (EDL segments + transcript), so the fix lands on the right words even after the cut moves.

Notes: <work>/review_notes_<film>.json {"film", "video", "notes": [{"t", "src", "words", "text"}], "done": bool}.
Two buttons (Kamil 2026-12-24): "Git, renderuj w pełnej jakości" (G) = watched,
nothing to fix, the full render may start (done, no open note; pressed again it takes that back). It is no consent to publish.
"Popraw" = a note; "Wyślij notatki: popraw" sets done: the editor fixes every note, then the full render. Nothing here
renders or edits a plan.

One page for every short (Kamil 2026-12-05, NOTES_LOG 123): "dopisujesz kolejne w tym samym local hoście, opisane który jest
który, dla każdego osobne okienko komentarzy", the film not stretched over half the screen:
    python3 review_player.py add <work> <film> --video <mp4> --label "D1 · ..."   -> prints the short's id (hub.json entry)
    python3 review_player.py hub [--port 8790]                                     -> serves every registered short
`/` is a short list (waiting first), each short has its own page /s/<id>/ (the old /#s-<id> links land there).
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

CSS = """<style>
body{background:#111;color:#eee;font:16px system-ui;margin:0}main{max-width:860px;margin:0 auto;padding:12px 16px 40px}main.wide{max-width:1280px}
h1{font-size:22px;line-height:1.3;margin:4px 0}h3{font-size:15px;margin:18px 0 0;color:#bbb;font-weight:600}small,.dim{color:#aaa}a{color:#8cf}
button{font:16px system-ui;color:#eee;background:#262626;border:1px solid #444;border-radius:8px;padding:8px 12px;min-height:44px;cursor:pointer}
button:hover{border-color:#8cf}:focus-visible{outline:3px solid #8cf;outline-offset:2px}button.on{background:#134;border-color:#8cf;color:#fff}
button.go{background:#197a4a;border-color:#197a4a;color:#fff;font-size:18px;padding:14px 18px}
kbd{font:13px ui-monospace,monospace;background:#000;border:1px solid #555;border-radius:4px;padding:1px 6px;margin-left:6px;color:#ccc}
.desk{display:flex;gap:16px;flex-wrap:wrap;align-items:flex-start;margin-top:10px}
.take{flex:0 1 330px;min-width:0;background:#1c1c1c;border-radius:12px;padding:12px;text-align:center}.side{flex:1 1 340px;min-width:0}
.wide .take{flex:1 1 560px}
video{display:block;max-width:100%;max-height:56vh;margin:0 auto 10px;background:#000;border-radius:8px;cursor:pointer}.wide video{width:100%}
#play{width:56px;height:56px;border-radius:50%;padding:0;background:#8cf;border:0;display:inline-grid;place-items:center}
#play svg{width:26px;height:26px;fill:#111}#play:hover{background:#aef}
#bar{position:relative;height:28px;margin:8px 0 2px;cursor:pointer}#bar i{position:absolute;top:11px;left:0;right:0;height:6px;border-radius:3px;background:#444}
#bar b{position:absolute;top:11px;left:0;height:6px;border-radius:3px;background:#8cf;width:0}#bar u{position:absolute;top:5px;width:3px;height:18px;background:#fc6}
#vol{display:flex;gap:8px;align-items:center;justify-content:center;font-size:14px;color:#aaa}#volume{width:160px;accent-color:#8cf}
#speed{display:flex;flex-wrap:wrap;gap:6px;justify-content:center;margin-top:8px}#speed button{padding:4px 8px;font-size:14px}
.keys{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 8px}
#box{display:none;margin:8px 0}textarea{box-sizing:border-box;width:100%;height:64px;font:16px system-ui;background:#1c1c1c;color:#eee;border:1px solid #555;border-radius:8px;padding:8px;margin-top:6px}
ul{list-style:none;padding:0;margin:10px 0}li{padding:8px 0;border-top:1px solid #333;overflow-wrap:anywhere}#list li{cursor:pointer}li span{color:#8cf}
#list li button{margin-left:8px}pre{white-space:pre-wrap;font-size:12px;color:#bbb}
.tag{display:inline-block;margin-left:8px;padding:1px 8px;border-radius:10px;background:#333;color:#ddd;font-size:13px}.tag.git{background:#197a4a;color:#fff}
.tag.fix{background:#6b4a12;color:#ffe2a8}#list li:hover{background:#1c1c1c}
#msg{min-height:24px;margin:8px 0;color:#9e9}#msg.bad{color:#ff9c9c;font-weight:600}
</style>"""
HEAD = '<!doctype html><html lang="pl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n'

# one short (or the one film of the single-film mode): film left, what to do about it right. %NAME% is filled by film_page().
PAGE = HEAD + """<title>Podgląd: %LABEL%</title><link rel="icon" href="data:,">
%CSS%
<main id="m" data-base="%BASE%" data-v="%VERSION%">%NAV%
<div class="desk"><section class="take"><video id="v" src="%BASE%/video" preload="auto" playsinline></video>
<button id="play" aria-label="Odtwórz"></button><div id="bar"><i></i><b id="fill"></b></div><small id="clock"></small>
<label id="vol">Głośność <input id="volume" type="range" min="0" max="100" step="5" value="100"><output id="volv">100%</output></label>
<div id="speed"><button data-r="1">1x</button><button data-r="1.25">1.25x</button><button data-r="1.5">1.5x</button><button data-r="1.75">1.75x</button><button data-r="2">2x</button></div></section>
<div class="side"><h1>%LABEL%</h1><small>%META%</small>
<div class="keys"><button id="git" class="go"><span>Git, renderuj w pełnej jakości</span><kbd>G</kbd></button><button id="fix">Popraw<kbd>T</kbd></button></div>
<small>Git = obejrzane, nic do poprawy, rusza pełny render. To nie jest zgoda na publikację.<br>
Spacja: odtwarzaj / pauza · ← →: 5 s · ↑ ↓: głośność · , . : klatka (na pauzie) · [ ]: wolniej / szybciej · F: pełny ekran<br>
Klik uwagi = skok. Enter zapisuje uwagę, Esc anuluje.</small>
<div id="msg" role="status"></div><div id="box"><b id="at"></b><textarea id="tx" aria-label="Uwaga do filmu" placeholder="Co poprawić w tym miejscu? Enter zapisuje, Esc anuluje."></textarea></div>
<button id="send" hidden>Wyślij notatki: popraw</button><ul id="list"></ul>
<details><summary>porównanie z refami (style_diff)</summary><pre>%DIFF%</pre></details></div></div></main>
<script>
const $=id=>document.getElementById(id),m=$('m'),base=m.dataset.base,v=$('v'),box=$('box'),tx=$('tx'),at=$('at'),list=$('list'),msg=$('msg');
let state={notes:[],done:false},chain=Promise.resolve(),at_t=0,busy=false;
const mmss=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0');
const say=(text,bad)=>{msg.textContent=text;msg.className=bad?'bad':''};
// a note with no "fixed" still waits for the editor (review_gate.py); Git = done with none of those
const waiting=()=>state.notes.filter(n=>!(typeof n.fixed==='string'&&n.fixed.trim().length>=5));
const isGit=()=>state.done===true&&!waiting().length&&(state.notes.length>0||state.edl_sha===state.cut_sha);
function draw(){const git=$('git'),on=isGit();git.firstChild.textContent=on?'Git zapisany, cofnij':'Git, renderuj w pełnej jakości';
 git.setAttribute('aria-pressed',on);$('send').hidden=!(state.notes.length&&(!state.done||state.notes.some(n=>!n.inbox)));
 list.replaceChildren(...state.notes.map((n,i)=>{const li=document.createElement('li'),t=document.createElement('span'),del=document.createElement('button');
  t.textContent=mmss(n.t);del.textContent='Usuń';li.append(t,' '+n.text+(n.inbox?' (wysłane)':''),del);
  del.onclick=e=>{e.stopPropagation();post('/delete',{i})};li.onclick=()=>{v.currentTime=n.t;tick()};return li}));tick()}
// one request at a time, in the order he pressed: Git never overtakes a note that is still being saved
function post(u,body){return chain=chain.then(async()=>{try{const r=await fetch(base+u,{method:'POST',body:JSON.stringify(body),keepalive:true});
  if(!r.ok)throw new Error(await r.text()||r.status);state=await r.json();draw();say('');return state}
 catch(e){say('NIE ZAPISANE: '+e.message,true);return null}})}
function open_(){v.pause();at_t=v.currentTime;box.style.display='block';at.textContent='uwaga w '+mmss(at_t);tx.value='';tx.focus()}
// leaving the box any way but Esc saves what is typed: a click on the player left it open and the next Space cleared it,
// so only the last note was ever seen and none saved (Kamil 2026-11-23: "powinno byc widac wszystkie notatki")
function commit(){if(box.style.display!=='block')return;const s=tx.value.trim();box.style.display='none';tx.value='';tx.blur();
 // a failed save puts the text back in the box (ops review 2026-11-23): the note is not lost, Enter tries again
 // (a note opened meanwhile is not overwritten: the failed text then stays in the status line)
 const t=at_t;if(s)post('/note',{t,text:s}).then(ok=>{if(ok)return;
  if(box.style.display==='block'){msg.textContent+=' | '+mmss(t)+' '+s;return}
  at_t=t;box.style.display='block';at.textContent='NIE ZAPISANE '+mmss(t)+' (Enter = jeszcze raz)';tx.value=s;tx.focus()})}
function cancel(){box.style.display='none';tx.value='';tx.blur()}
async function git(){if(busy)return;busy=true;try{commit();await chain;
  if(box.style.display==='block')return say('Najpierw zapisz albo anuluj uwagę (Enter / Esc).',true);
  const on=isGit(),open=waiting().length;
  if(!on&&open)return say('Nie ma Git: uwagi do poprawy: '+open+'. Wyślij je („Wyślij notatki: popraw”) albo usuń.',true);
  if(!await post(on?'/ungit':'/git',{v:m.dataset.v}))return;
  say(on?'Git cofnięty: pełny render czeka.':'Zapisane: Git, można renderować w pełnej jakości.');if(!on)next()}
 finally{busy=false}}
async function send(){commit();await chain;const s=await post('/done',{});
 if(s){say('wysłane: notatki '+s.notes.length+' (nowe do nauki systemu: '+(s.sent||0)+'). Teraz poprawki, potem pełny render.');next()}}
const ICON={play:'M8 5v14l11-7z',pause:'M7 5h4v14H7zM13 5h4v14h-4z'};
function face(){const s=document.createElementNS('http://www.w3.org/2000/svg','svg'),p=document.createElementNS(s.namespaceURI,'path');
 s.setAttribute('viewBox','0 0 24 24');s.setAttribute('aria-hidden','true');p.setAttribute('d',ICON[v.paused?'play':'pause']);s.append(p);
 $('play').replaceChildren(s);$('play').setAttribute('aria-label',v.paused?'Odtwórz':'Pauza')}
function tick(){const len=isFinite(v.duration)&&v.duration>0?v.duration:0;$('fill').style.width=len?v.currentTime/len*100+'%':'0';
 $('clock').textContent=mmss(v.currentTime)+' z '+mmss(len);$('bar').querySelectorAll('u').forEach(u=>u.remove());
 if(len)state.notes.forEach(n=>{const u=document.createElement('u');u.title=n.text;u.style.left=Math.min(100,n.t/len*100)+'%';$('bar').append(u)})}
const toggle=()=>{if(v.paused)v.play().catch(e=>{if(e.name!=='AbortError')say('Nie da się odtworzyć: '+e.message,true)});else v.pause()};
const seek=s=>{v.currentTime=Math.max(0,v.currentTime+s);tick()};
v.addEventListener('play',()=>{commit();face()});v.addEventListener('pause',face);
['timeupdate','seeked'].forEach(e=>v.addEventListener(e,tick));
const shape=()=>{m.classList.toggle('wide',v.videoWidth>v.videoHeight);tick()};v.addEventListener('loadedmetadata',shape);if(v.readyState)shape();
v.addEventListener('error',()=>say('Nie da się odtworzyć filmu.',true));
v.onclick=toggle;$('play').onclick=()=>{toggle();$('play').blur()};$('fix').onclick=open_;$('git').onclick=()=>{$('git').blur();git()};
$('send').onclick=send;tx.addEventListener('blur',commit);
$('bar').onclick=e=>{const r=$('bar').getBoundingClientRect();if(isFinite(v.duration)){v.currentTime=(e.clientX-r.left)/r.width*v.duration;tick()}};
window.addEventListener('keydown',e=>{if(document.activeElement===tx){
  if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();commit()}
  if(e.key==='Escape'){e.preventDefault();cancel()}return}
 if(e.ctrlKey||e.altKey||e.metaKey)return;const k=e.key.toLowerCase();
 if(k==='arrowleft')seek(-5);else if(k==='arrowright')seek(5);
 else if(k==='arrowup')louder(5);else if(k==='arrowdown')louder(-5);
 else if(k===',')frame(-1);else if(k==='.')frame(1);else if(k==='[')faster(-1);else if(k===']')faster(1);else if(k==='f'){if(!e.repeat)full()}
 else if(e.code==='Space'){if(!e.repeat)toggle()}else if(k==='g'){if(!e.repeat)git()}else if(k==='t'){if(!e.repeat)open_()}else return;
 e.preventDefault()},true);
// speed buttons; the choice survives a reload (Kamil 2026-11-23 "nie moge kliknac zeby szybciej sluchac")
const RATES=[1,1.25,1.5,1.75,2];
function rate(r){if(!RATES.includes(r))r=1;v.preservesPitch=true;v.playbackRate=r;v.defaultPlaybackRate=r;try{localStorage.setItem('rate',r)}catch(e){}
 document.querySelectorAll('#speed button').forEach(b=>b.classList.toggle('on',+b.dataset.r===r))}
document.querySelectorAll('#speed button').forEach(b=>b.onclick=()=>{rate(+b.dataset.r);b.blur()});
let saved=1;try{saved=+localStorage.getItem('rate')||1}catch(e){}rate(saved);  // a bad or blocked memory = 1x, never a dead page
// volume 0-100 %, remembered; 0 is a choice, only a missing or bad memory means full
function volume(x){const n=Number.isFinite(x)?Math.max(0,Math.min(100,Math.round(x))):100;v.volume=n/100;$('volume').value=n;$('volv').textContent=n+'%';
 try{localStorage.setItem('volume',n)}catch(e){}}
const louder=step=>volume(Math.round(v.volume*100)+step);
$('volume').oninput=()=>volume(+$('volume').value);$('volume').onchange=()=>$('volume').blur();
let loud=null;try{loud=localStorage.getItem('volume')}catch(e){}volume(loud===null||loud===''?100:+loud);
const faster=n=>rate(RATES[Math.max(0,Math.min(RATES.length-1,RATES.indexOf(v.playbackRate)+n))]);
const frame=n=>{if(v.paused)seek(n/30)};
const full=()=>{(document.fullscreenElement?document.exitFullscreen():v.requestFullscreen()).catch(e=>say('Pełny ekran niedostępny: '+e.message,true))};
// after a verdict: the way to the next short that waits, read from the list page (the hub only)
async function next(){if(!base)return;try{const d=new DOMParser().parseFromString(await (await fetch('/')).text(),'text/html');
  const a=[...d.querySelectorAll('#wait a')].find(a=>a.getAttribute('href')!==base+'/');if(!a)return;
  const l=document.createElement('a');l.href=a.getAttribute('href');l.textContent='Następny: '+a.textContent+' →';msg.append(' ',l)}catch(e){}}
face();fetch(base+'/notes').then(r=>{if(!r.ok)throw new Error(r.status);return r.json()}).then(s=>{state=s;draw()})
 .catch(e=>say('Nie udało się wczytać uwag: '+e.message,true));
</script></html>"""

# the list: short, waiting first; it keeps itself fresh, so one open tab is enough
LIST_PAGE = HEAD + """<title>Podgląd shortów</title><link rel="icon" href="data:,">
%CSS%
<main id="m">%BODY%</main>
<script>
// run_short.sh prints http://127.0.0.1:<port>/#s-<id>: that link opens the short's own page
function land(){const h=location.hash.match(/^#s-([0-9a-f]{8})$/);if(h)location.replace('/s/'+h[1]+'/')}
window.addEventListener('hashchange',land);land();
const m=document.getElementById('m');let shown=null;
setInterval(async()=>{try{const r=await fetch('/');if(!r.ok)throw new Error(r.status);
  const now=new DOMParser().parseFromString(await r.text(),'text/html').getElementById('m').innerHTML;
  if(now!==shown){shown=now;m.innerHTML=now}}
 catch(e){shown=null;m.innerHTML='<h1>Strona podglądu nie odpowiada</h1><p>Próbuję dalej, lista wróci sama.</p>'}},5000);
</script></html>"""


def film_page(rv: Review, base: str, label: str, meta: str, nav: str = "") -> str:
    """the page of one film; base is the URL prefix of its notes and video ("" in the single-film mode)"""
    fill = {"CSS": CSS, "BASE": base, "VERSION": str(rv.video.stat().st_mtime_ns), "NAV": nav, "LABEL": esc(label),
            "META": esc(meta), "DIFF": esc(style_diff_text(rv.work))}
    return re.sub(r"%([A-Z]+)%", lambda m: fill[m.group(1)], PAGE)  # one pass: a %X% inside a label stays text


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


class Refused(Exception):
    """a button the server will not take: the reason is shown to Kamil"""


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

    def reload(self) -> dict:
        """take the notes file as it is now (call under the lock): the editor writes "fixed" into it while the server runs,
        and saving the copy read at the start would wipe that. A file of another cut or a half-written one is not overwritten."""
        if self.notes_file.exists():
            disk = json.loads(self.notes_file.read_text())  # not JSON: ValueError, nothing is saved over it
            if not isinstance(disk, dict) or not isinstance(disk.get("notes"), list) or disk.get("cut_sha") != self.state.get("cut_sha"):
                raise Refused("plik uwag zmienił się na inne cięcie: odśwież stronę po nowym podglądzie")
            self.state = disk
        return self.state

    def save(self) -> dict:
        self.state["notes"].sort(key=lambda n: n["t"])
        tmp = self.notes_file.with_suffix(".json.part")
        tmp.write_text(json.dumps(self.state, ensure_ascii=False, indent=1)); tmp.replace(self.notes_file)
        return self.state

    def add(self, t: float, text: str) -> dict:
        with self.lock:
            self.reload()
            self.state["notes"].append(note(self.edl, self.words, t, text)); self.state["done"] = False
            return self.save()

    def delete(self, i: int) -> dict:
        with self.lock:
            self.reload()
            if 0 <= i < len(self.state["notes"]):
                self.state["notes"].pop(i)
                if not self.state["notes"]:  # the last sent note deleted is no Git: only the button gives that
                    self.state["done"] = False; self.state.pop("edl_sha", None)
            return self.save()

    def git(self, version: str) -> dict:
        """watched, nothing to fix: the state review_gate passes on (done, the cut he saw, no open note)"""
        with self.lock:
            self.reload()
            if version != str(self.video.stat().st_mtime_ns):
                raise Refused("jest nowszy podgląd: odśwież stronę i obejrzyj go")
            if review_gate.edl_sha(self.work, self.film) != self.state.get("cut_sha"):
                raise Refused("cięcie zmieniło się po zrobieniu tego podglądu: potrzebny nowy podgląd")
            if review_gate.open_notes(self.state["notes"]):
                raise Refused("są uwagi do poprawy: wyślij je albo usuń")
            self.state["done"] = True
            self.state["edl_sha"] = self.state["cut_sha"]
            return self.save()

    def ungit(self) -> dict:
        with self.lock:
            self.reload()
            self.state["done"] = False
            self.state.pop("edl_sha", None)
            return self.save()

    def done(self, inbox: Path | None = None, label: str = "") -> dict:
        with self.lock:
            self.reload()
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
            self.send_header("X-Frame-Options", "DENY"); self.send_header("Content-Security-Policy", "frame-ancestors 'none'")  # no click led here by another page
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

        def do_GET(self):
            if not self.own_host(): return self.send(403, b"other host", "text/plain")
            if rv is None: return self.send(404, b"", "text/plain")  # the hub serves its shorts under /s/<id>/
            if self.path == "/":
                page = film_page(rv, "", rv.film, Path(rv.work).resolve().name)
                return self.send(200, page.encode(), "text/html; charset=utf-8")
            return self.serve_get(rv)

        def serve_get(self, rv: Review):
            if self.path == "/notes":
                try:
                    with rv.lock: state = rv.reload()
                except (OSError, ValueError, Refused) as e:
                    print(f"review_player: notes not read: {e!r}", file=sys.stderr)
                    return self.send(500, f"notes not read: {e!r}".encode(), "text/plain; charset=utf-8")
                return self.send(200, json.dumps(state).encode(), "application/json")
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
                elif self.path == "/git": st = rv.git(str(body["v"]))
                elif self.path == "/ungit": st = rv.ungit()
                else: return self.send(404, b"", "text/plain")
            except Refused as e:
                return self.send(409, str(e).encode(), "text/plain; charset=utf-8")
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


def esc(x: object) -> str:
    return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def style_diff_text(work: Path) -> str:
    """the dry run's comparison with the ref shorts (run_short.sh step style_diff), shown closed on the film's page"""
    f = Path(work) / "style_diff.log"
    return f.read_text(errors="replace")[-4000:] if f.exists() else "jeszcze nie ma (style_diff.log po przebiegu)"


BROKEN = (OSError, ValueError, KeyError, TypeError, AttributeError, Refused)  # what a short's folder with a missing or damaged file raises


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

    def status(self, sid: str) -> tuple[bool, str]:
        """(still waiting for Kamil, what the list says). Opening the Review also sends the typed, unsent notes of an
        older cut to the inbox (NOTES_LOG 126), as loading the old one-page hub did."""
        try:
            got = self.review(sid)
            if not got: return True, "nie ma już filmu na dysku"
            rv = got[0]
            with rv.lock: st = rv.reload()
            notes = st.get("notes", [])
            git = st.get("done") is True and (bool(notes) or st.get("edl_sha") == review_gate.edl_sha(rv.work, rv.film))
        except BROKEN as e:  # one broken work dir does not take the list down
            print(f"review hub: short {sid} cannot be opened: {e!r}", file=sys.stderr)
            return True, "nie da się otworzyć (szczegóły w logu)"
        if not git: return True, f"czeka, uwagi niewysłane: {len(notes)}" if notes else "czeka"
        if not notes: return False, "Git"
        left = len(review_gate.open_notes(notes))
        return False, f"do poprawy: {left}" if left else f"poprawione: {len(notes)}"

    def page(self) -> str:
        wait, done = [], []
        for e in hub_entries(self.hub):
            if not Path(e.get("video", "")).exists(): continue
            waiting, note_ = self.status(e["id"])
            kind = " git" if note_ == "Git" else " fix" if note_.startswith("do poprawy") else ""
            row = (f'<li><a href="/s/{esc(e["id"])}/">{esc(e.get("label") or e["film"])}</a> <small>· {esc(e.get("added", ""))}</small>'
                   f'<span class="tag{kind}">{esc(note_)}</span></li>')
            (wait if waiting else done).append(row)
        if not wait and not done:
            body = "<h1>Podgląd shortów</h1><p>Brak shortów: run_short.sh &lt;work&gt; dry dopisuje je tutaj.</p>"
        else:
            body = f'<h1>{"Do obejrzenia" if wait else "Nic nie czeka na obejrzenie"}</h1><ul id="wait">{"".join(wait)}</ul>'
            if done: body += f'<h3>Obejrzane</h3><ul>{"".join(done)}</ul>'
        return LIST_PAGE.replace("%CSS%", CSS).replace("%BODY%", body)

    def short_page(self, sid: str) -> tuple[int, str]:
        back = '<a href="/">← wszystkie shorty</a>'
        got = self.review(sid)
        if not got:
            return 404, HEAD + CSS + f"<main><h1>Nie ma takiego shorta</h1><p>{back}</p></main>"
        rv, e = got
        meta = f'{e.get("added", "")} · {Path(e["work"]).name}'
        return 200, film_page(rv, f"/s/{sid}", e.get("label") or e["film"], meta, f"<nav>{back}</nav>")


def hub_handler(hb: Hub):
    base = handler(None)

    class H(base):
        def opened(self, answer) -> None:
            """answer() for one short; a folder that is not whole gives a page that names the file"""
            try: answer()
            except BROKEN as e:
                if isinstance(e, ConnectionError): raise
                print(f"review hub: {self.path}: {e!r}", file=sys.stderr)
                why = f"{type(e).__name__}: {e}"
                if self.command != "GET" or not re.fullmatch(r"/s/[0-9a-f]{8}/?", self.path):  # the page's own call shows the answer as it is
                    return self.send(500, f"Nie da się otworzyć tego shorta: {why}".encode(), "text/plain; charset=utf-8")
                self.send(500, (HEAD + CSS + f'<main><h1>Nie da się otworzyć tego shorta</h1><p>{esc(why)}</p><p><a href="/">← wszystkie shorty</a></p></main>').encode(), "text/html; charset=utf-8")

        def route(self):
            m = re.fullmatch(r"/s/([0-9a-f]{8})(/[a-z]+)", self.path)
            if not m: return None, None
            got = hb.review(m.group(1))
            return (got, m.group(2)) if got else (False, None)

        def do_GET(self):
            if not self.own_host(): return self.send(403, b"other host", "text/plain")
            if self.path in ("/", "/index.html"): return self.send(200, hb.page().encode(), "text/html; charset=utf-8")
            one = re.fullmatch(r"/s/([0-9a-f]{8})/?", self.path)
            if one:
                def show():
                    code, page = hb.short_page(one.group(1)); self.send(code, page.encode(), "text/html; charset=utf-8")
                return self.opened(show)
            # "code": the review_player.py this hub runs; run_short.sh restarts a hub that runs older code (pg-review code-3)
            if self.path == "/hub": return self.send(200, json.dumps({"code": CODE, "shorts": hub_entries(hb.hub)}).encode(), "application/json")
            return self.opened(self.get_part)

        def get_part(self):
            got, sub = self.route()
            if not got: return self.send(404, b"", "text/plain")
            self.rv, self.entry = got
            if sub in ("/notes", "/work", "/video"): self.path = str(sub); return self.serve_get(self.rv)
            return self.send(404, b"", "text/plain")

        def do_POST(self):
            # refuse another host before any file is read: a Review opens (and may archive) its notes (pg-review r2 security-1)
            if not self.own_host(): return self.send(403, b"other host", "text/plain")
            return self.opened(self.post_part)

        def post_part(self):
            got, sub = self.route()
            if not got: return self.send(404, b"", "text/plain")
            self.rv, e = got; self.path = str(sub)
            return self.serve_post(self.rv, lambda rv: rv.done(hb.inbox, e.get("label", "")))
    return H


def hub_main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="every short's dry film and its notes")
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
