#!/usr/bin/env python3
"""End-to-end tests: run with `python tests/test_skills.py` (or pytest). Needs openpyxl, PyYAML, matplotlib."""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENG = ROOT / "skills" / "scia-engineer" / "scripts"
FRM = ROOT / "skills" / "scia-frame-model" / "scripts"
sys.path.insert(0, str(ENG))

from saf_writer import SafError, SafModel  # noqa: E402
from saf_check import check  # noqa: E402


def run(*args):
    r = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def test_demo_roundtrip():
    with tempfile.TemporaryDirectory() as t:
        out = Path(t) / "demo.xlsx"
        code, log = run(ENG / "saf_writer.py", "--demo", out)
        assert code == 0, log
        rep = check(out)
        assert not rep["errors"], rep["errors"]
        assert not rep["warnings"], rep["warnings"]
        assert rep["counts"]["StructuralCurveMember"] == 13
        assert rep["saf_version"] == "2.0.0"
        code, log = run(ENG / "saf_preview.py", out)
        assert code == 0 and (Path(t) / "demo_preview.png").is_file(), log


def test_headers_match_official_example():
    m = SafModel("t")
    for sheet in ("StructuralCurveMember", "StructuralSurfaceMember", "StructuralPointSupport"):
        assert m.headers[sheet][0] == "Name" and m.headers[sheet][-1] == "Id"


def test_writer_rejects_bad_input():
    m = SafModel("bad")
    m.add_material("C30/37")
    m.add_rect_section("R", "C30/37", 500, 300)
    for fn in (lambda: m.add_member((0, 0, 0), (0, 0, 0), "R"),
               lambda: m.add_member((0, 0, 0), (1, 0, 0), "NOPE"),
               lambda: m.add_surface([(0, 0, 0), (1, 0, 0), (2, 0, 0)], "C30/37", 200),
               lambda: m.add_surface([(0, 0, 0), (1, 0, 0), (1, 1, 0.5), (0, 1, 0)], "C30/37", 200),
               lambda: m.add_material("C30/37")):
        try:
            fn()
        except SafError:
            continue
        raise AssertionError("expected SafError")
    assert m.add_member((0, 0, 0), (1, 0, 0), "R") == m.add_member((1, 0, 0), (0, 0, 0), "R")


def test_frame_example_and_batch():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        ex = ROOT / "skills" / "scia-frame-model" / "assets" / "params.example.yaml"
        code, log = run(FRM / "frame_builder.py", ex, "-o", t / "ex.xlsx", "--preview")
        assert code == 0, log
        rep = check(t / "ex.xlsx")
        assert not rep["errors"] and not rep["warnings"], (rep["errors"], rep["warnings"])
        assert (t / "ex_preview.png").is_file()
        base = t / "base.yaml"
        base.write_text(ex.read_text(encoding="utf-8"), encoding="utf-8")
        (t / "variants.yaml").write_text(
            "- name: s1\n  storeys: [{name: Base, level: 0}, {name: L1, level: 4200}, {name: Roof, level: 8100}]\n"
            "- name: s2\n  grids: {x: {labels: '1-6', spacing: [7200]}}\n", encoding="utf-8")
        code, log = run(FRM / "batch.py", "--variants", base, t / "variants.yaml", "-o", t / "jobs")
        assert code == 0, log
        assert (t / "jobs" / "batch_summary.md").is_file()
        assert (t / "jobs" / "s2" / "out" / "s2_saf.xlsx").is_file()


def test_examples_folder():
    for p in sorted((ROOT / "examples").glob("*.yaml")):
        with tempfile.TemporaryDirectory() as t:
            code, log = run(FRM / "frame_builder.py", p, "-o", Path(t) / "m.xlsx")
            assert code == 0, f"{p.name}: {log}"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok {fn.__name__}")
    print(f"{len(tests)} tests passed")
