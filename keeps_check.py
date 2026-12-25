"""keeps_check.py <work dir>: a film's gen.py that times its cards on a list KEEPS of its own times them on the words the cut keeps
(plan.json "keeps"). A word added to one of the two lists moved every card by 0.11 s (2026-12-19), and the message came much later,
from another check. A gen.py without a literal KEEPS writes one list only: nothing to compare, and it says so.
Exit 0 the same or nothing to compare, 1 different."""
import ast
import json
import sys
from pathlib import Path


def literal_keeps(gen: Path) -> list[tuple[int, int]] | None:
    for node in ast.parse(gen.read_text()).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "KEEPS" for t in node.targets):
            try:
                return [(int(a), int(b)) for a, b, *_ in ast.literal_eval(node.value)]
            except (ValueError, TypeError):
                return None
    return None


def main(wd: Path) -> int:
    clock = literal_keeps(wd / "gen.py")
    if clock is None:
        print("keeps_check: gen.py has no literal KEEPS: not checked"); return 0
    cut = [(int(k[0]), int(k[1])) for k in json.loads((wd / "plan.json").read_text())["keeps"]]
    if clock == cut:
        print(f"keeps_check: OK, {len(cut)} ranges"); return 0
    print(f"keeps_check: FAIL the card clock (gen.py KEEPS) {clock} != the cut (plan.json keeps) {cut}: "
          "a word kept in one list only moves every card; change both lists together")
    return 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else ".")))
