"""ADR-0050: the news path and the rest of the repo never import each other (docs/PATHS.md, path 4).

- no module outside news/ imports `news` or a news module by name
- no news module imports a module of the repo root (it may RUN two root tools as programs: see news/paths.py)
- no news module has the name of a root module (a plain `import x` must never resolve to the other side)
"""
import ast
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
NEWS = REPO / "news"
SKIP = {".git", ".venv", "node_modules", "render", "matte", "panel", "news", "whisper.cpp"}


def py_files(top: Path, skip: set[str]) -> list[Path]:
    """skip only TOP-level dirs (a nested dir that happens to be named like one is still scanned)"""
    return [p for p in top.rglob("*.py") if p.relative_to(top).parts[0] not in skip]


def imported(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import): names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level: names.add(node.module.split(".")[0])
    return names


# root modules AND root packages/dirs with Python (music/, matte/, tests/, ...): `import music.make_beds` counts too
ROOT_MODS = {p.stem for p in REPO.glob("*.py")} | {d.name for d in REPO.iterdir()
                                                   if d.is_dir() and d.name != "news" and not d.name.startswith(".")
                                                   and any(d.rglob("*.py"))}
NEWS_MODS = {p.stem for p in NEWS.rglob("*.py") if "tests" not in p.parts}

# static import, export-from, dynamic import() and require(): every way a .mjs can load another file
JS_SPEC = re.compile(r"""(?:\bimport\b[^'"`;]*?\bfrom\s*|\bexport\b[^'"`;]*?\bfrom\s*|\bimport\s*\(\s*|\brequire\s*\(\s*|^\s*import\s+)['"`]([^'"`]+)['"`]""", re.MULTILINE)


def test_root_never_imports_news():
    bad = [f"{p.relative_to(REPO)}: {sorted(imported(p) & (NEWS_MODS | {'news'}))}"
           for p in py_files(REPO, SKIP) if imported(p) & (NEWS_MODS | {"news"})]
    assert not bad, bad


def test_news_never_imports_root():
    bad = [f"{p.relative_to(REPO)}: {sorted(imported(p) & (ROOT_MODS - NEWS_MODS))}"
           for p in NEWS.rglob("*.py") if imported(p) & (ROOT_MODS - NEWS_MODS)]
    assert not bad, bad


def test_no_shared_module_names():
    assert not ROOT_MODS & NEWS_MODS, sorted(ROOT_MODS & NEWS_MODS)


def test_news_scripts_import_only_news_and_the_browser():
    """the .mjs of news/ import only each other, node: built-ins and playwright-core (news/browser.mjs), never gfx/
    or another project's node_modules; static import, export-from, dynamic import() and require() all count"""
    bad = []
    for p in NEWS.rglob("*.mjs"):
        text = p.read_text(encoding="utf-8")
        if "createRequire" in text: bad.append(f"{p.relative_to(REPO)}: createRequire")
        for spec in JS_SPEC.findall(text):
            inside = spec.startswith(".") and (p.parent / spec).resolve().is_relative_to(NEWS)
            if not (inside or spec.startswith("node:") or spec == "playwright-core"):
                bad.append(f"{p.relative_to(REPO)}: {spec}")
    assert not bad, bad


def test_nothing_outside_news_calls_it():
    """no root script, shell entry, card or workflow outside news/ names news/ (the CI step that tests it is the one exception)"""
    allowed = {Path(".github/workflows/quality.yml")}  # code only: docs may name the path
    bad = []
    for p in REPO.rglob("*"):
        rel = p.relative_to(REPO)
        if (not p.is_file() or rel.parts[0] in SKIP or rel.parts[0].startswith(".") and rel.parts[0] != ".github"
                or p.suffix not in {".py", ".mjs", ".js", ".sh", ".yml", ".json"} or rel in allowed):
            continue
        if re.search(r"(?<![\w-])news/", p.read_text(encoding="utf-8", errors="replace")): bad.append(str(rel))
    assert not bad, bad


def test_the_detector_catches_violations(tmp_path):
    """the rules above are not blind: a planted root import and a planted gfx import are found"""
    bad_py = tmp_path / "x.py"
    bad_py.write_text("import music.make_beds\nfrom build_edl import main\n", encoding="utf-8")
    assert imported(bad_py) & ROOT_MODS == {"music", "build_edl"}
    js = "import { a } from './x.mjs';\nexport * from '../gfx/theme_lib.mjs';\nconst m = await import('../../stills.mjs');\nrequire('fs');"
    assert JS_SPEC.findall(js) == ["./x.mjs", "../gfx/theme_lib.mjs", "../../stills.mjs", "fs"]
