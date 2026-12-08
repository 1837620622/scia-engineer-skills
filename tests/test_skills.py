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


def test_report_diff_dxf_and_loads():
    sys.path.insert(0, str(FRM))
    from saf_report import report
    from saf_diff import diff
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        ex = ROOT / "skills" / "scia-frame-model" / "assets" / "params.example.yaml"
        code, log = run(FRM / "frame_builder.py", ex, "-o", t / "ex.xlsx")
        assert code == 0, log
        R = report(t / "ex.xlsx")
        L = R["loads"]
        # area loads go only where `on:` points (YAML reads a bare `on` key as True)
        assert abs(L["Q_office"]["surface"] - (-3.0 * 912)) < 0.5, L["Q_office"]
        assert abs(L["Q_roof"]["surface"] - (-3.0 * 900)) < 0.5, L["Q_roof"]
        # perimeter of the 36 m x 28.5 m grid = 129 m, 8 kN/m; two 20 kN point loads
        assert abs(L["G_facade"]["line"] - (-8.0 * 129)) < 0.5, L["G_facade"]
        assert abs(L["G_facade"]["point"] + 40.0) < 1e-6
        assert R["self_weight_kN"] > 0
        code, log = run(ENG / "saf_report.py", t / "ex.xlsx", "-o", t / "r.md", "--csv", t / "r.csv")
        assert code == 0 and (t / "r.md").is_file() and (t / "r.csv").is_file(), log
        code, log = run(ENG / "saf_to_dxf.py", t / "ex.xlsx")
        txt = (t / "ex.dxf").read_text(encoding="ascii")
        assert code == 0 and txt.rstrip().endswith("EOF") and txt.count("\nLINE\n") > 100, log
        assert diff(t / "ex.xlsx", t / "ex.xlsx") == {}
        hall = ROOT / "examples" / "steel-portal-hall.yaml"
        run(FRM / "frame_builder.py", hall, "-o", t / "hall.xlsx")
        D = diff(t / "ex.xlsx", t / "hall.xlsx")
        assert "StructuralCurveMember" in D
        code, _ = run(ENG / "saf_diff.py", t / "ex.xlsx", t / "hall.xlsx")
        assert code == 1


def test_bad_params_message():
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "bad.yaml"
        p.write_text("name: bad\ngrids: {x: {labels: '1-3', spacing: [6000]}, y: {labels: [A, B], spacing: [5000]}}\n"
                     "storeys: [{name: Base, level: 0}, {name: L1, level: 3500}]\n"
                     "sections: [{name: C, shape: rect, h: 400, b: 400}]\n"
                     "columns: [{at: all, from: Base, to: L9, section: C}]\n", encoding="utf-8")
        code, log = run(FRM / "frame_builder.py", p)
        assert code == 1 and "unknown storey 'L9'" in log, log


def test_versions_agree():
    import json
    import re
    versions = {}
    for sk in (ROOT / "skills").iterdir():
        if (sk / "SKILL.md").is_file():
            m = re.search(r'^\s+version:\s*"([^"]+)"', (sk / "SKILL.md").read_text(encoding="utf-8"), re.M)
            versions[sk.name] = m.group(1) if m else None
    mk = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    versions["marketplace"] = mk.get("metadata", {}).get("version")
    for i, pl in enumerate(mk.get("plugins", [])):
        versions[f"marketplace[{i}]"] = pl.get("version")
    versions["CHANGELOG"] = re.search(r"^## (\S+)", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M).group(1)
    for readme in ("README.md", "README.en.md"):
        m = re.search(r"badge/version-([0-9.]+)-", (ROOT / readme).read_text(encoding="utf-8"))
        versions[readme] = m.group(1) if m else None
    assert len(set(versions.values())) == 1, versions


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok {fn.__name__}")
    print(f"{len(tests)} tests passed")
