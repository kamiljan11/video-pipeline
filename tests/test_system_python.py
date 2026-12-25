"""The run scripts start many programs with the system's python3, not with .venv: what those need from outside the standard library
must be in the README's "Quick start" and in install/check.sh (review 2026-12-24: numpy stood in neither, so on a fresh machine
"voice_clean": "repair" and the sound checks stopped at an import)."""
import ast
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = {"numpy": "python3-numpy", "cv2": "python3-opencv"}  # module -> Ubuntu package


def imports(f: Path) -> set[str]:
    """every module a file imports, also inside its functions"""
    out: set[str] = set()
    for n in ast.walk(ast.parse(f.read_text())):
        if isinstance(n, ast.Import): out |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level: out.add(n.module.split(".")[0])
    return out


def from_outside(start: Path) -> dict[str, str]:
    """module -> the file of this repository that imports it, over everything `start` pulls in"""
    seen: set[Path] = set(); todo = [start]; out: dict[str, str] = {}
    while todo:
        f = todo.pop()
        if f in seen: continue
        seen.add(f)
        for m in imports(f):
            own = next((p for p in (ROOT / f"{m}.py", ROOT / "music" / f"{m}.py") if p.is_file()), None)
            if own: todo.append(own)
            elif m not in sys.stdlib_module_names: out.setdefault(m, f.name)
    return out


class SystemPython(unittest.TestCase):
    def needed(self) -> dict[str, str]:
        out: dict[str, str] = {}
        for sh in ("run_short.sh", "run_v4.sh", "precheck_short.sh"):
            code = "\n".join(re.sub(r"(^|\s)#.*$", "", ln) for ln in (ROOT / sh).read_text().splitlines())
            started = re.findall(r'(?<![\w/$}])python3 "?\$(?:P|VP)/([\w/]+\.py)', code)
            self.assertGreater(len(started), 10, sh)
            for s in started: out |= from_outside(ROOT / s)
        return out

    def test_what_the_loops_need_is_installed_and_checked(self):
        need = self.needed()
        self.assertEqual({m: f for m, f in need.items() if m not in PACKAGE}, {}, "a new package for the system python3: name it here, in the README and in install/check.sh")
        readme, check = (ROOT / "README.md").read_text(), (ROOT / "install" / "check.sh").read_text()
        apt = next(ln for ln in readme.splitlines() if ln.startswith("sudo apt install git "))
        for m in need:
            with self.subTest(m): self.assertIn(PACKAGE[m], apt); self.assertIn(f"{m}:{PACKAGE[m]}", check)


if __name__ == "__main__":
    unittest.main()
