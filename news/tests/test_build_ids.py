"""build.sh refuses a segment id that is not a plain slug (script.json is written from news pages)."""
import json
import subprocess
from pathlib import Path

import pytest

BUILD = Path(__file__).resolve().parents[1] / "build.sh"


@pytest.mark.parametrize("bad", ["a'];import os;os.system('id');#", "../../x", "A B"])
def test_bad_segment_id_stops_before_any_code_runs(tmp_path, bad):
    (tmp_path / "script.json").write_text(json.dumps({"segments": [{"id": bad}]}), encoding="utf-8")
    (tmp_path / "video").mkdir()
    (tmp_path / "video/meta.json").write_text("{}", encoding="utf-8")
    r = subprocess.run(["bash", str(BUILD)], cwd=tmp_path, capture_output=True, text=True, timeout=60, check=False)
    assert r.returncode != 0
    assert "BAD SEGMENT ID" in r.stderr


def test_python_slug_rule_matches_build_sh():
    import paths
    assert paths.segment_id("p1-lektor") == "p1-lektor"
    for bad in ["../x", "A", "a b", "", None]:
        with pytest.raises(SystemExit):
            paths.segment_id(bad)
