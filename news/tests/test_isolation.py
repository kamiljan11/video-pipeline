"""ADR-0050: the news path and the rest of the repo never import each other (docs/PATHS.md, path 4).

- no module outside news/ imports `news` or a news module by name
- no news module imports a module of the repo root (it may RUN two root tools as programs: see news/paths.py)
- no news module has the name of a root module (a plain `import x` must never resolve to the other side)
"""
import ast
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
NEWS = REPO / "news"
SKIP = {".git", ".venv", "node_modules", "render", "matte", "panel", "news", "whisper.cpp"}


def py_files(top: Path, skip: set[str]) -> list[Path]:
    return [p for p in top.rglob("*.py") if not set(p.relative_to(top).parts[:-1]) & skip]


def imported(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import): names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level: names.add(node.module.split(".")[0])
    return names


ROOT_MODS = {p.stem for p in REPO.glob("*.py")}
NEWS_MODS = {p.stem for p in NEWS.rglob("*.py") if "tests" not in p.parts}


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
    or another project's node_modules"""
    import re
    bad = []
    for p in NEWS.rglob("*.mjs"):
        for spec in re.findall(r"""^\s*import\b[^'"]*['"]([^'"]+)['"]""", p.read_text(encoding="utf-8"), re.MULTILINE):
            inside = spec.startswith(".") and (p.parent / spec).resolve().is_relative_to(NEWS)
            if not (inside or spec.startswith("node:") or spec == "playwright-core"):
                bad.append(f"{p.relative_to(REPO)}: {spec}")
    assert not bad, bad
