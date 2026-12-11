"""Writes out/youtube/long.md (the YouTube package: titles, description, tags, sources comment) for the upload step.

    python3 <repo>/news/yt_md.py        (from the episode folder, after description.py)

Data, not code: title A is the fixed series title "Nowości ze świata AI: <miesiąc rrrr>"; titles B/C (story-led, for
the Studio A/B test) and the tags come from the episode's yt.json:
    {"titles": {"B": ["<title>", "<segments it comes from>"], "C": [...]}, "tags": ["AI", ...]}
"""
import json

import months
import paths

ROOT = paths.EPISODE  # episode folder (ADR-0050)
SERIES = "Nowości ze świata AI"
TITLE_MAX = 60
BASE_TAGS = ["AI", "sztuczna inteligencja", "nowości AI", "newsy AI"]


def titles(month: str, yt: dict) -> dict[str, tuple[str, str]]:
    out = {"A": (f"{SERIES}: {months.nominative(month)}", "series name")}
    out.update({k: (t, src) for k, (t, src) in sorted(yt.get("titles", {}).items())})
    return out


def problems(rows: dict[str, tuple[str, str]], tags: list[str]) -> list[str]:
    bad = [f"title {k} has {len(t)} characters (max {TITLE_MAX})" for k, (t, _) in rows.items() if len(t) > TITLE_MAX]
    bad += [f"title {k} holds < or > (YouTube refuses them)" for k, (t, _) in rows.items() if "<" in t or ">" in t]
    if len(rows) < 2: bad.append("only title A: add B (and C) to yt.json for the Studio title test")
    if len(", ".join(tags)) > 500: bad.append(f"tags {len(', '.join(tags))} characters (max 500)")
    return bad


def build(month: str, rows: dict, tags: list[str], opis: str, comment: str) -> str:
    table = "\n".join(f"| {k} | {t} | {src} |" for k, (t, src) in rows.items())
    return (f"# {SERIES}: {months.nominative(month)}\n\n## Tytuły\n\n| wariant | tytuł | źródło |\n|---|---|---|\n{table}\n\n"
            f"## Opis\n\n{opis.strip()}\n\n## Tagi\n\n{', '.join(tags)}\n\n## Kategoria\n\n28\n\n## Język\n\npl\n\n"
            f"## Przypięty komentarz\n\n{comment.strip()}\n")


def main() -> None:
    month = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))["month"]
    yt = json.loads((ROOT / "yt.json").read_text(encoding="utf-8"))
    rows = titles(month, yt)
    tags = BASE_TAGS + [t for t in yt.get("tags", []) if t not in BASE_TAGS]
    bad = problems(rows, tags)
    opis = (ROOT / "opis-youtube.txt").read_text(encoding="utf-8")
    if "(po montażu)" in opis: bad.append("chapters missing: run description.py on the final cut first")
    if bad: raise SystemExit("\n".join(f"FAIL {b}" for b in bad))
    md = build(month, rows, tags, opis, (ROOT / "komentarz-zrodla.txt").read_text(encoding="utf-8"))
    out = ROOT / "out/youtube/long.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(f"{out.relative_to(ROOT)}: {len(md)} chars, titles {', '.join(f'{k}={len(t)}' for k, (t, _) in rows.items())}")


if __name__ == "__main__":
    main()
