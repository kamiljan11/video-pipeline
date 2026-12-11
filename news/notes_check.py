"""Every review note Kamil left on this episode, as a check. Run it after each stage:

    python3 notes_check.py script        # pass 1: the script and the code (before recording)
    python3 notes_check.py video         # pass 2: after record.mjs (video/meta.json, webm lengths)
    python3 notes_check.py final         # pass 3: after build.sh (out/odcinek.mp4)

Each line: OK / FAIL, the note (Kamil's words, shortened) and what was checked. Exit 1 on any FAIL.
"""
import json
import re
import subprocess
import sys

import paths

ROOT = paths.EPISODE  # episode folder (ADR-0050)
results = []


def check(note, ok, how):
    results.append((bool(ok), note, how))


def seg_text(script, sid):
    return next(s["text"] for s in script["segments"] if s["id"] == sid)


def script_pass():
    sc = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    segs = sc["segments"]
    ids = [s["id"] for s in segs]
    allt = " ".join(s["text"] for s in segs)
    rec = (paths.CODE / "record.mjs").read_text(encoding="utf-8")
    build = (paths.CODE / "build.sh").read_text(encoding="utf-8")
    tts = (paths.CODE / "tts.py").read_text(encoding="utf-8")
    intro = (ROOT / "intro/intro.html").read_text(encoding="utf-8")
    opis = (ROOT / "opis-youtube.txt").read_text(encoding="utf-8")
    hook = seg_text(sc, "00-haczyk")

    # intro
    check("intro: mów od razu 'Cześć, z tej strony Kamil Jan' (nie 'AI Kamila')", hook.startswith("Cześć, z tej strony Kamil Jan")
          and "AI Kamila" not in allt, "00-haczyk text")
    check("na początku nie mówimy, że to AI", "to też AI" not in allt and "głos, którego słuchacie" not in allt, "all texts")
    check("intro: najgorętsze tematy + 'i więcej' + zapraszam + jedziemy", all(k in hook for k in
          ("Co było najgorętsze", "dużo więcej", "Zapraszam do oglądania", "Jedziemy")), "00-haczyk text")
    check("intro: część Polska, część świat", "W Polsce" in hook and "Na świecie" in hook and "potem świat" in hook, "00-haczyk")
    cues = segs[0]["hold"]["cues"]
    check("intro: elementy rysowane w chwili, gdy o nich mówię", all(p in hook for _, p in cues)
          and all(f'data-cue="{n}"' in intro or f"'{n}'" in intro for n, _ in cues), f"{len(cues)} cues: phrase in text and element in intro.html")
    check("intro: efekty dźwiękowe przy wejściu elementów", "CUE_SFX" in (paths.CODE / "beds.py").read_text(encoding="utf-8"), "beds.py")
    check("muzyka w tle", "out/beds/music.wav" in build and "sidechaincompress" in build, "build.sh mix")

    # structure
    pl = [s["id"] for s in segs if "POLSKA" in s.get("tag", "")]
    first_world = ids.index("02-ipo")
    check("Polska najpierw, temat z Polski w bloku Polski (14:30)", all(ids.index(i) < first_world for i in pl)
          and "13-oszustwa" in pl, f"polish block: {pl}")
    check("nie mów 'koniec bloku polskiego', gdy jest jeszcze news z Polski",
          [s["id"] for s in segs if "Tyle z Polski" in s["text"]] == [pl[-1]] and "ostatnia z Polski" not in allt, "Tyle z Polski only in the last one")
    check("bez etykiet 'Wniosek:', 'Dla kogo to ważne:', 'Cena:'", not re.search(r"Wniosek:|[Dd]la kogo to ważne|Co z tego dla Was\?|Cena:", allt), "regex")
    check("bloki zapowiadane 'teraz powiedzmy o…'", allt.count("powiedzmy o") >= 3, f"{allt.count('powiedzmy o')}x")
    check("pytania do widzów przy emocjonalnych tematach (2-3)", 2 <= allt.count("komentarz") <= 5, f"{allt.count('komentarz')}x 'komentarz'")
    check("głosowanie: jaką branżę wziąć pod lupę", "Wygrywa ta" in seg_text(sc, "14-branza-hr") and "pod lupę" in opis, "14 + opis")
    check("matematyk tylko w intro i w ciekawostce", [s["id"] for s in segs if re.search("Riemann|matematyk", s["text"])]
          == ["00-haczyk", "15b-ciekawostka"], "segments mentioning him")
    check("ciekawostka ze zdjęciem", any(a.get("goto", "").startswith("https://pl.wikipedia.org") for s in segs
          if s["id"] == "15b-ciekawostka" for a in s["actions"] if isinstance(a, dict)), "15b goto wikipedia")
    check("nie 'wróżbici', bez rozliczania prognoz", "wróżbic" not in allt and "rozliczę" not in allt, "texts")
    k = next(s for s in segs if s["id"] == "16-wrozbici")
    check("kalendarz pokazuje wszystkie sprawy, o których mówię", sum(1 for a in k["actions"] if isinstance(a, dict) and a.get("goto")) >= 2,
          "16: page per item (url + gotos)")
    check("bez 'presja na OpenAI' (brzmiało jak cytat)", "presja na OpenAI" not in allt, "texts")
    end = seg_text(sc, "17-koniec")
    check("koniec: dziękuję, subskrypcja, automatyzacja, co poprawić, do zobaczenia w styczniu", all(k in end for k in
          ("Dziękuję za uwagę", "subskrypcję", "automatyzacji", "lepiej", "w styczniu")), "17 text")
    check("ekran końcowy nie biały, jaśniejsza wersja kolorów intro, ruchomy", "@keyframes drift" in rec and "#EEF9FC" in rec
          and "stop_duration=${len}" in build, "plateHtml + tpad")

    # sources and screen
    check("pokazujemy ekrany, nie planszę", not [s["id"] for s in segs if s.get("card_only")], "no card_only")
    check("najbardziej wiarygodne źródło (pozew: prokurator)", next(s for s in segs if s["id"] == "12b-kalifornia")["url"].startswith("https://oag.ca.gov"), "12b url")
    check("fałszywy alarm blokady (Wallet)", "looksBlocked" in rec and (paths.CODE / "blocked.mjs").exists(), "record.mjs uses blocked.mjs")
    check("okna cookies schowane, nigdy klikane (16:11)", "truste_box_overlay" in rec and ".click(" not in rec.split("DECLUTTER")[1][:6000], "DECLUTTER")
    check("pasek na dole nie rozmazany (8:50)", "attachShadow" in rec, "ticker in shadow DOM")
    bad = [(s["id"], a["at"]) for s in segs for a in s.get("actions", []) if isinstance(a, dict) and a.get("at") and a["at"] not in s["text"]]
    check("to, co pokazuję, zgadza się z tym, co mówię", not bad, f"all 'at' anchors in text; missing: {bad}")

    # voice
    check("HR czytane 'ha er'", '"HR": "ha er"' in tts, "tts.py SPELLED")
    check("końcówki zdań nie ucinane", "from voice_joins import" in tts, "tts.py joins with fades")
    check("nazwy i całe zdania sprawdzane uchem (16:33 'po rusku')", "~sentence" in (paths.CODE / "voice_check.py").read_text(encoding="utf-8"), "voice_check.py")
    gate = subprocess.run([sys.executable, str(paths.CODE / "month_gate.py")], capture_output=True, text=True, cwd=ROOT, check=False)
    check("tylko newsy z danego miesiąca, bez powtórek", gate.returncode == 0, "month_gate.py exit 0")
    narr = ROOT / "out" / "narration.txt"
    narr.parent.mkdir(exist_ok=True)
    narr.write_text("\n".join(s["text"] for s in segs), encoding="utf-8")
    hz = paths.HUMANIZER
    if hz.exists():
        r = json.loads(subprocess.run([sys.executable, str(hz), str(narr)], capture_output=True, text=True, env={"PYTHONIOENCODING": "utf-8"}, check=False).stdout)
        banned = [w for w in r["review_candidates"].get("banned_phrase", []) if not w.startswith("stanowisk")]
        check("brzmi po ludzku (humanizer)", not banned and r["hard_tells"].get("exclamations", 0) <= 1, f"banned: {banned}, ! {r['hard_tells'].get('exclamations', 0)}")


def probe(path, entry):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", entry, "-of", "json", str(path)], capture_output=True, text=True, check=False).stdout
    return json.loads(out or "{}")


def video_pass():
    meta = json.loads((ROOT / "video/meta.json").read_text(encoding="utf-8"))
    sc = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
    short = []
    for s in sc["segments"]:
        n = probe(ROOT / f"video/{s['id']}.webm", "format=duration").get("format", {}).get("duration")
        need = meta[s["id"]]["seconds"]
        if n is None or float(n) + 3 < need:
            short.append((s["id"], n, need))
    check("każdy segment ma obraz na całą długość (biały koniec v1)", not short, f"webm shorter than voice: {short}")
    ids = {s["id"] for s in sc["segments"]}  # meta.json may keep segments since dropped from the script
    blocked = [k for k, v in meta.items() if k in ids and v.get("blocked") and k not in ("00-haczyk", "17-koniec")]
    check("pokazujemy ekrany, nie planszę (po nagraniu)", not blocked, f"segments shown as card: {blocked}")
    nocue = [k for k, v in meta.items() if k == "00-haczyk" and len(v.get("cues", [])) < 13]
    check("intro: wszystkie elementy dostały swój moment", not nocue, "meta 00-haczyk cues")


def final_pass():
    mp4 = ROOT / "out/odcinek.mp4"
    st = probe(mp4, "stream=codec_type,duration,width,height")["streams"]
    v = next(x for x in st if x["codec_type"] == "video")
    a = next(x for x in st if x["codec_type"] == "audio")
    check("obraz do końca filmu (nie biały/pusty koniec)", abs(float(v["duration"]) - float(a["duration"])) < 1.0, f"video {v['duration']} vs audio {a['duration']}")
    check("format YT long 1080p", (v["width"], v["height"]) == (1920, 1080), f"{v['width']}x{v['height']}")
    frame = ROOT / "out/_end.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-sseof", "-5", "-i", str(mp4), "-frames:v", "1", str(frame)], check=False)
    check("ekran końcowy coś pokazuje", frame.exists() and frame.stat().st_size > 20000, f"last frame {frame.stat().st_size if frame.exists() else 0} B")


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "script"
    {"script": script_pass, "video": video_pass, "final": final_pass}[stage]()
    for ok, note, how in results:
        print(f"{'OK  ' if ok else 'FAIL'} {note}  [{how}]")
    fails = sum(1 for ok, *_ in results if not ok)
    print(f"{len(results) - fails}/{len(results)} OK ({stage})")
    sys.exit(1 if fails else 0)
