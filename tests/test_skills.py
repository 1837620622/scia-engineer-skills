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
    import os
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    r = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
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
    versions["CHANGELOG"] = re.search(r"^## (?!Unreleased)(\S+)", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M).group(1)
    for readme in ("README.md", "README.en.md"):
        m = re.search(r"badge/version-([0-9.]+)-", (ROOT / readme).read_text(encoding="utf-8"))
        versions[readme] = m.group(1) if m else None
    assert len(set(versions.values())) == 1, versions


def _demo_model(version="2.0.0", name="t"):
    m = SafModel(name, saf_version=version)
    m.add_material("C30/37")
    m.add_rect_section("R", "C30/37", 500, 300)
    m.add_member((0, 0, 0), (6, 0, 0), "R")
    return m


def test_saf_versions_and_injection_guard():
    from openpyxl import load_workbook
    with tempfile.TemporaryDirectory() as t:
        m = _demo_model("1.0.5", "=HYPERLINK(\"http://x\")")
        out = m.save(Path(t) / "legacy.xlsx")
        wb = load_workbook(out)
        model = {r[0].value: r[1].value for r in wb["Model"].iter_rows()}
        assert model["SAF Version"] == "V1.0.5" and "National code" not in model, model
        assert wb["Project"]["B1"].data_type == "s"  # a name starting with '=' is text, not a formula
        hdr = [c.value for c in wb["StructuralCurveMember"][1]]
        assert "Parent ID" in hdr and not any("Eccentricity" in h for h in hdr), hdr
        rep = check(out)
        assert rep["saf_version"] == "1.0.5" and not rep["errors"], rep
        assert any("legacy format" in w for w in rep["warnings"]), rep["warnings"]
        rep = check(_demo_model().save(Path(t) / "v2.xlsx"))
        assert rep["saf_version"] == "2.0.0" and not any("SAF" in w for w in rep["warnings"]), rep["warnings"]
    try:
        SafModel("x", saf_version="2.2.0")
    except SafError:
        pass
    else:
        raise AssertionError("SAF 2.2.0 must be refused: SCIA does not import it")


def test_reads_other_exporters():
    """Imperial units, odd header spacing/case, Begin/End node only, 'V' version prefix, comma decimals."""
    from openpyxl import Workbook
    from saf_check import read_sheets
    with tempfile.TemporaryDirectory() as t:
        wb = Workbook()
        wb.remove(wb.active)
        ws = wb.create_sheet("Model")
        ws.append(["SAF version", "V1.0.5"])
        ws = wb.create_sheet("StructuralMaterial")
        ws.append(["Name", "Type", "Quality"])
        ws.append(["S1", "Steel", "S235"])
        ws = wb.create_sheet("StructuralCrossSection")
        ws.append(["Name", "Material", "Cross-section Type"])
        ws.append(["CS1", "S1", "Manufactured"])
        ws = wb.create_sheet("StructuralPointConnection")
        ws.append(["Name", "coordinate  x [ft]", "Coordinate Y [ft]", "Coordinate Z [ft]"])
        ws.append(["N1", 0, 0, 0])
        ws.append(["N2", 10, "0", "3,5"])
        ws = wb.create_sheet("StructuralCurveMember")
        ws.append(["Name", "Type", "Cross section", "Begin node", "End node"])
        ws.append(["B1", "Beam", "CS1", "N1", "N2"])
        p = Path(t) / "imperial.xlsx"
        wb.save(p)
        S = read_sheets(p)
        n2 = S["StructuralPointConnection"][1]
        assert abs(n2["Coordinate X [m]"] - 3.048) < 1e-9 and abs(n2["Coordinate Z [m]"] - 1.0668) < 1e-9, n2
        assert S["StructuralCurveMember"][0]["Nodes"] == "N1;N2"
        rep = check(p)
        assert rep["saf_version"] == "1.0.5" and not rep["errors"], rep["errors"]
        assert abs(sum(rep["member_length_m_by_section"].values()) - 3.2299) < 1e-3, rep


def test_safe_filenames():
    from saf_writer import safe_filename
    assert safe_filename("..") == "model" and safe_filename("CON") == "_CON"
    assert safe_filename("方案 一/A") == "方案_一_A" and safe_filename("a.") == "a"
    with tempfile.TemporaryDirectory() as t:
        base = ROOT / "examples" / "variants" / "base.yaml"
        v = Path(t) / "v.yaml"
        v.write_text("- {name: 方案一}\n- {name: 方案二}\n- {name: '../escape'}\n", encoding="utf-8")
        code, log = run(FRM / "batch.py", "--variants", base, v, "-o", Path(t) / "jobs")
        assert code == 0, log
        names = sorted(d.name for d in (Path(t) / "jobs").iterdir() if d.is_dir())
        assert names == ["escape", "方案一", "方案二"], names
        assert not (Path(t) / "escape").exists()


def test_cad_extract():
    try:
        import ezdxf
    except ImportError:
        return  # optional dependency
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        d = ezdxf.new()
        d.header["$INSUNITS"] = 4
        m = d.modelspace()
        xs, ys = [0, 6000, 13200], [0, 7200]
        for ox in (0, 60000):  # two plans side by side, like a Chinese drawing sheet
            for i, x in enumerate(xs):
                m.add_line((ox + x, -1500), (ox + x, 8700), dxfattribs={"layer": "DOTE"})
                m.add_text(str(i + 1), dxfattribs={"layer": "AXIS_TEXT", "insert": (ox + x, -2100)})
            for j, y in enumerate(ys):
                m.add_line((ox - 1500, y), (ox + 14700, y), dxfattribs={"layer": "DOTE"})
                m.add_text("AB"[j], dxfattribs={"layer": "AXIS_TEXT", "insert": (ox - 2100, y)})
            for x in xs:
                for y in ys:
                    m.add_lwpolyline([(ox + x - 250, y - 250), (ox + x + 250, y - 250), (ox + x + 250, y + 250),
                                      (ox + x - 250, y + 250)], close=True, dxfattribs={"layer": "COLU"})
        d.saveas(t / "plan.dxf")
        code, log = run(FRM / "cad_extract.py", t / "plan.dxf")
        assert code == 0 and "2 plans" in log, log
        code, log = run(FRM / "cad_extract.py", t / "plan.dxf", "--plan", "1", "-o", t / "p.yaml")
        assert code == 0 and "6 columns (6 on grid points" in log, log
        assert "1@0, 2@6000, 3@13200" in log and "A@0, B@7200" in log, log
        code, log = run(FRM / "frame_builder.py", t / "p.yaml", "-o", t / "p.xlsx")
        assert code == 0, log
        assert not check(t / "p.xlsx")["errors"]



def test_saf_220_on_beam_support_and_truncated_sheets():
    """Official SAF 2.2.0 layout: 'On beam' point support (Member + Position x, no Node) and the
    31-character sheet names StructuralPointSupportDef / StructuralSurfaceActionDistri."""
    from openpyxl import Workbook
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "v220.xlsx"
        wb = Workbook()
        wb.remove(wb.active)
        ws = wb.create_sheet("Model")
        ws.append(["SAF version", "2.2.0"])
        ws = wb.create_sheet("StructuralMaterial")
        ws.append(["Name", "Type", "Quality"])
        ws.append(["S1", "Steel", "S235"])
        ws = wb.create_sheet("StructuralCrossSection")
        ws.append(["Name", "Material", "Cross-section Type"])
        ws.append(["CS1", "S1", "Manufactured"])
        ws = wb.create_sheet("StructuralPointConnection")
        ws.append(["Name", "Coordinate X [m]", "Coordinate Y [m]", "Coordinate Z [m]"])
        ws.append(["N1", 0, 0, 0])
        ws.append(["N2", 5, 0, 0])
        ws = wb.create_sheet("StructuralCurveMember")
        ws.append(["Name", "Type", "Cross section", "Nodes", "Segments"])
        ws.append(["B1", "Beam", "CS1", "N1;N2", "Line"])
        ws = wb.create_sheet("StructuralPointSupport")
        ws.append(["Name", "Type", "Boundary condition", "Node", "Member", "Coordinate system", "Origin",
                   "Coordinate definition", "Position x [m]"])
        ws.append(["Sn1", "Fixed", "In node", "N1", None, None, None, None, None])
        ws.append(["Sb1", "Hinged", "On beam", None, "B1", "Global", "From start", "Relative", 0.5])
        ws = wb.create_sheet("StructuralPointSupportDef")
        ws.append(["Name", "Point support", "Direction", "Translation value [mm]", "Load case"])
        ws.append(["TRS1", "Sn1", "Z", -500, "LC1"])
        ws = wb.create_sheet("StructuralSurfaceActionDistri")
        ws.append(["Name", "Type", "Nodes", "Edges"])
        wb.save(p)
        rep = check(p)
        assert not rep["errors"], rep["errors"]
        assert not any("unknown sheet" in w for w in rep["warnings"]), rep["warnings"]
        # An On beam support alone supports the member it sits on (no 'not connected to any support' warning)
        wb["StructuralPointSupport"].delete_rows(2)
        wb.save(p)
        rep = check(p)
        assert not rep["errors"], rep["errors"]
        assert not any("not connected to any support" in w for w in rep["warnings"]), rep["warnings"]
        # On beam without Member, and In node without Node, are errors
        wb["StructuralPointSupport"].append(["Sb2", "Fixed", "On beam", None, None, "Global", "From start", "Relative", 0])
        wb["StructuralPointSupport"].append(["Sn2", "Fixed", "In node", None, None, None, None, None, None])
        wb.save(p)
        rep = check(p)
        assert any("'Member' is empty" in e for e in rep["errors"]), rep["errors"]
        assert any("'Node' is empty" in e for e in rep["errors"]), rep["errors"]


def test_openapi_version_resolution():
    import scia_openapi_demo as demo
    demo.installed_versions = lambda: ["24.0", "25.0", "26.0"]
    assert demo.resolve_version(None) == "26.0"
    assert demo.resolve_version("24") == "24.0"
    assert demo.resolve_version("25.0") == "25.0"
    assert demo.resolve_version(26.0) == "26.0"
    try:
        demo.resolve_version("22")
    except SystemExit as e:
        assert "24.0" in str(e)
    else:
        raise AssertionError("22 should not resolve")


def test_cad_extract_block_labels_in_metres():
    try:
        import ezdxf
    except ImportError:
        return
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        d = ezdxf.new()  # $INSUNITS 6 = metres
        m = d.modelspace()
        b = d.blocks.new("AXISBUB")
        b.add_circle((0, 0), 0.4)
        b.add_attdef("NO", (0, 0))
        for i, x in enumerate([0, 6, 12]):
            m.add_line((x, -1.5), (x, 8.7), dxfattribs={"layer": "轴线"})
            m.add_blockref("AXISBUB", (x, -2.1), dxfattribs={"layer": "轴号"}).add_auto_attribs({"NO": str(i + 1)})
        for j, y in enumerate([0, 7.2]):
            m.add_line((-1.5, y), (13.5, y), dxfattribs={"layer": "轴线"})
            m.add_blockref("AXISBUB", (-2.1, y), dxfattribs={"layer": "轴号"}).add_auto_attribs({"NO": "AB"[j]})
        d.saveas(t / "m.dxf")
        code, log = run(FRM / "cad_extract.py", t / "m.dxf")
        assert code == 0 and "1@0, 2@6000, 3@12000" in log and "A@0, B@7200" in log, log
        assert "no label found" not in log, log



def test_auto_names_skip_hand_given_names():
    from saf_writer import SafModel
    m = SafModel("t")
    m.node(0, 0, 0, name="N2")
    assert m.node(1, 0, 0) == "N1" and m.node(2, 0, 0) == "N3"


def test_check_numeric_node_names():
    from openpyxl import load_workbook
    from saf_writer import SafModel
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "num.xlsx"
        m = SafModel("t")
        m.add_material("C30/37")
        m.add_rect_section("R", "C30/37", 500, 300)
        m.add_member((0, 0, 0), (0, 0, 3), "R", "Column")
        m.add_point_support((0, 0, 0))
        m.save(f)
        wb = load_workbook(f)  # exporters that write node names as numbers: 1 instead of 'N1'
        for title, cols in (("StructuralPointConnection", ("Name",)), ("StructuralPointSupport", ("Node",)),
                            ("StructuralCurveMember", ("Begin node", "End node", "Nodes"))):
            ws = wb[title]
            hdr = [c.value for c in ws[1]]
            for row in ws.iter_rows(min_row=2):
                for c, h in zip(row, hdr):
                    if h in cols and isinstance(c.value, str):
                        parts = [x[1:] for x in c.value.split(";")]
                        c.value = int(parts[0]) if len(parts) == 1 else ";".join(parts)
        wb.save(f)
        code, log = run(ENG / "saf_check.py", f)
        assert code == 0 and "0 errors" in log, log


def test_cad_extract_dote_and_unique_labels():
    try:
        import ezdxf
    except ImportError:
        return
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        d = ezdxf.new()
        d.header["$INSUNITS"] = 4
        m = d.modelspace()
        # Main plan on DOTE + noisy elevation single line on AXIS + short unlabeled partition line on DOTE
        for i, x in enumerate([0, 7200, 14400]):
            m.add_line((x, -1500), (x, 12000), dxfattribs={"layer": "DOTE"})
            m.add_text(str(i + 1), dxfattribs={"layer": "AXIS_TEXT", "insert": (x, -2100)})
        # Short unlabeled partition line (len < 0.75 * 13500)
        m.add_line((3600, 6000), (3600, 12000), dxfattribs={"layer": "DOTE"})
        # Full-length unlabeled auxiliary line -> must not collide with label '2' or '3'
        m.add_line((10800, -1500), (10800, 12000), dxfattribs={"layer": "DOTE"})
        for j, y in enumerate([0, 7200, 10200]):
            m.add_line((-1500, y), (15900, y), dxfattribs={"layer": "DOTE"})
            m.add_text("ABC"[j], dxfattribs={"layer": "AXIS_TEXT", "insert": (-2100, y)})
        m.add_text("首层平面图", dxfattribs={"layer": "PUB_TEXT", "insert": (7200, -4000)})
        # Elevation noise on AXIS far below
        m.add_line((0, -50000), (14400, -50000), dxfattribs={"layer": "AXIS"})
        d.saveas(t / "tarch.dxf")
        code, log = run(FRM / "cad_extract.py", t / "tarch.dxf", "-o", t / "p.yaml")
        assert code == 0, log
        assert "首层平面图" in log, log
        assert "1@0, 2@7200" in log and "3@14400" in log, log
        # Must build cleanly (no duplicate grid labels overwriting each other)
        code, log = run(FRM / "frame_builder.py", t / "p.yaml", "-o", t / "p.xlsx")
        assert code == 0, log
        assert not check(t / "p.xlsx")["errors"]


def test_frame_no_supports_and_fractional_grid():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        p = t / "nosup.yaml"
        p.write_text(
            "name: nosup\n"
            "grids:\n"
            "  x: {labels: [1, 2], coords: [0, 7200]}\n"
            "  y: {labels: [A, B], coords: [0, 7200]}\n"
            "  extra_x: {'1/2': 3600, '1a': -1500}\n"
            "storeys: [{name: Base, level: 0}, {name: L1, level: 4200}]\n"
            "sections:\n"
            "  - {name: C600, shape: rect, h: 600, b: 600}\n"
            "  - {name: B300x600, shape: rect, h: 600, b: 300}\n"
            "defaults: {column_section: C600, beam_section: B300x600, slab_thickness: 120}\n"
            "columns: [{at: main, from: Base, to: L1}]\n"
            "beams: [{level: L1}]\n"
            "extra_beams: [{from: '1/2/A@L1', to: '1/2/B@L1'}]\n"
            "slabs: [{name: S1, level: L1, outline: main}]\n"
            "supports: none\n",
            encoding="utf-8",
        )
        code, log = run(FRM / "frame_builder.py", p, "-o", t / "nosup.xlsx")
        assert code == 0, log
        rep = check(t / "nosup.xlsx")
        assert not rep["errors"], rep["errors"]
        assert "StructuralPointSupport" not in rep["counts"], rep["counts"]
        assert any("no supports" in w for w in rep["warnings"]), rep["warnings"]
        # at: main places 4 columns (only grids.x x grids.y, skipping extra_x); outline: main is 7.2 x 7.2 = 51.84 m2
        assert abs(rep["member_length_m_by_section"]["C600"] - 4 * 4.2) < 1e-6, rep["member_length_m_by_section"]
        assert abs(sum(rep["surface_area_m2_by_thickness_mm"].values()) - 51.84) < 1e-3, rep["surface_area_m2_by_thickness_mm"]
        # Also verify saf_preview --4k produces a 3840x2160 PNG
        code, log = run(ENG / "saf_preview.py", t / "nosup.xlsx", "-o", t / "p4k.png", "--4k")
        assert code == 0 and (t / "p4k.png").is_file(), log
        hdr = (t / "p4k.png").read_bytes()[:24]
        w, h = int.from_bytes(hdr[16:20], "big"), int.from_bytes(hdr[20:24], "big")
        assert (w, h) == (3840, 2160), (w, h)
        # Also verify saf_to_dxf --offset
        code, log = run(ENG / "saf_to_dxf.py", t / "nosup.xlsx", "-o", t / "off.dxf", "--mm", "--offset", "1000,2000")
        assert code == 0 and (t / "off.dxf").is_file(), log
        assert "1000.000000" in (t / "off.dxf").read_text(encoding="ascii")


def test_cad_extract_non_ascii_temp_fallback():
    import importlib.util
    if importlib.util.find_spec("ezdxf") is None:
        return
    sys.path.insert(0, str(FRM))
    import cad_extract as ce
    orig_gettempdir = ce.tempfile.gettempdir
    orig_parent = ce._ascii_temp_parent
    try:
        # Non-ASCII %TEMP% (e.g. Chinese Windows username) must not raise UnicodeEncodeError
        ce.tempfile.gettempdir = lambda: r"C:\Users\张三\AppData\Local\Temp"
        p = ce._ascii_temp_parent()
        assert p is None or str(p).isascii(), p
        # When no ASCII temp directory is available, _dwg_via_accoreconsole returns None cleanly
        ce._ascii_temp_parent = lambda: None
        assert ce._dwg_via_accoreconsole(Path("dummy.dwg"), Path("accoreconsole.exe")) is None
    finally:
        ce.tempfile.gettempdir = orig_gettempdir
        ce._ascii_temp_parent = orig_parent


def test_frame_support_type_default_from_defaults():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        p = t / "sup.yaml"
        p.write_text(
            "name: sup\n"
            "grids:\n"
            "  x: {labels: [1, 2], coords: [0, 6000]}\n"
            "  y: {labels: [A, B], coords: [0, 6000]}\n"
            "storeys: [{name: Base, level: 0}, {name: L1, level: 3600}]\n"
            "sections:\n"
            "  - {name: C400, shape: rect, h: 400, b: 400}\n"
            "  - {name: B250x500, shape: rect, h: 500, b: 250}\n"
            "defaults: {column_section: C400, beam_section: B250x500, support: Hinged}\n"
            "columns: [{at: all, from: Base, to: L1}]\n"
            "beams: [{level: L1}]\n"
            "supports: {at: column_bases}\n",
            encoding="utf-8",
        )
        code, log = run(FRM / "frame_builder.py", p, "-o", t / "sup.xlsx")
        assert code == 0, log
        sys.path.insert(0, str(ENG))
        from saf_check import read_sheets
        rows = read_sheets(t / "sup.xlsx").get("StructuralPointSupport", [])
        assert len(rows) == 4, rows
        assert all("Hinged" in " ".join(str(v) for v in r.values()) for r in rows), rows


def test_cad_extract_prefers_dote_skips_elevations_unique_labels():
    import importlib.util
    if importlib.util.find_spec("ezdxf") is None:
        return
    import ezdxf
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        d = ezdxf.new()
        d.header["$INSUNITS"] = 4
        m = d.modelspace()
        xs, ys = [0, 7200, 14400, 21600, 28800], [0, 7200, 10200]
        for i, x in enumerate(xs):
            m.add_line((x, -2000), (x, 12200), dxfattribs={"layer": "DOTE"})
            if i:  # first line has no bubble; the others are 1..4, so a fallback "1" would clash
                m.add_text(str(i), dxfattribs={"layer": "AXIS_TEXT", "insert": (x, -3000), "height": 500})
        for j, y in enumerate(ys):
            m.add_line((-2000, y), (30800, y), dxfattribs={"layer": "DOTE"})
            m.add_text("ABC"[j], dxfattribs={"layer": "AXIS_TEXT", "insert": (-3000, y), "height": 500})
        for k in range(10):  # AXIS noise (ticks) must be ignored when DOTE exists
            m.add_line((k * 500, -5000), (k * 500 + 300, -5000), dxfattribs={"layer": "AXIS"})
        for k in range(4):  # elevation: horizontal lines only, not a plan
            m.add_line((60000, k * 3600), (80000, k * 3600), dxfattribs={"layer": "DOTE"})
        d.saveas(t / "plan.dxf")
        code, log = run(FRM / "cad_extract.py", t / "plan.dxf")
        assert code == 0, log
        assert "Plan 1" in log and "5 x grid lines, 3 y grid lines" in log, log
        assert "X1@0" in log and "1@7200" in log, log


def test_saf_results_plan_and_check():
    import yaml
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        code, log = run(FRM / "frame_builder.py", ROOT / "skills" / "scia-frame-model" / "assets" / "params.example.yaml",
                        "-o", t / "frame_saf.xlsx")
        assert code == 0, log
        model = t / "frame_saf.xlsx"
        code, log = run(ENG / "saf_results.py", "plan", model, "--scia-version", "2026")
        assert code == 0, log
        plan_md = (t / "results_plan.md").read_text(encoding="utf-8")
        assert "3D displacement" in plan_md and "3D stress" in plan_md and "new interface" in plan_md
        form = yaml.safe_load((t / "results.yaml").read_text(encoding="utf-8"))
        assert form["deflection_limit"]["span_m"] > 0 and form["reactions"]
        code, log = run(ENG / "saf_results.py", "check", model, t / "results.yaml")
        assert code == 1 and "MISSING" in log, log
        for case, d in form["reactions"].items():
            d["scia_Rz_kN"] = d["expected_Rz_kN"] * 1.005
        form["results"] = {k: 1.0 for k in form["results"]}
        import struct
        png = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 3840, 2160) + b"\x08\x02\x00\x00\x00"
        for f in form["figures"]:
            (t / f["file"]).write_bytes(png)
            f["done"] = True
        (t / "results.yaml").write_text(yaml.safe_dump(form), encoding="utf-8")
        code, log = run(ENG / "saf_results.py", "check", model, t / "results.yaml")
        assert code == 0 and "All checks passed" in log and "3840x2160" in log, log
        code, log = run(ENG / "saf_results.py", "check", model, t / "results.yaml", "--exact-4k")
        assert code == 0, log
        small = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 1920, 1080) + b"\x08\x02\x00\x00\x00"
        (t / form["figures"][0]["file"]).write_bytes(small)
        code, log = run(ENG / "saf_results.py", "check", model, t / "results.yaml")
        assert code == 1 and "TOO SMALL" in log, log
        code, log = run(ENG / "saf_results.py", "check", model, t / "results.yaml", "--min-width", "0")
        assert code == 0, log
        (t / form["figures"][0]["file"]).write_bytes(png)
        first = next(iter(form["reactions"]))
        form["reactions"][first]["scia_Rz_kN"] = form["reactions"][first]["expected_Rz_kN"] * 1.5
        form["results"]["max_displacement_mm"] = form["deflection_limit"]["limit_mm"] * 2
        (t / "results.yaml").write_text(yaml.safe_dump(form), encoding="utf-8")
        code, log = run(ENG / "saf_results.py", "check", model, t / "results.yaml")
        assert code == 1 and "FAIL" in log and "EXCEEDS" in log, log
        assert (FRM / "saf_results.py").read_text(encoding="utf-8") == (ENG / "saf_results.py").read_text(encoding="utf-8")


def test_openapi_existing_session_is_not_touched():
    from types import SimpleNamespace
    from unittest.mock import Mock, patch
    import scia_openapi_demo as demo

    # Mock Windows process enumeration; no native program is launched.
    active = Mock()
    active.info = {"pid": 124, "name": "SCIAEngineer.EXE"}
    unrelated = Mock()
    unrelated.info = {"pid": 456, "name": "other.exe"}
    fake_psutil = SimpleNamespace(process_iter=Mock(return_value=[unrelated, active]))
    with tempfile.TemporaryDirectory() as t:
        base = Path(t)
        sentinel = base / "existing-project.tmp"
        sentinel.write_bytes(b"keep")
        with patch.dict(sys.modules, {"psutil": fake_psutil}), \
                patch.object(demo, "os", SimpleNamespace(name="nt")), \
                patch.object(demo, "resolve_version") as resolve, \
                patch.object(demo, "new_demo_directory") as make_dir:
            try:
                demo.run("24.0", 6000, -10, base / "out", False)
            except SystemExit as e:
                assert "SCIA is already running" in str(e) and "PID 124" in str(e), e
            else:
                raise AssertionError("existing SCIA session must block the demo")
            resolve.assert_not_called()
            make_dir.assert_not_called()
        active.kill.assert_not_called()
        unrelated.kill.assert_not_called()
        assert sentinel.read_bytes() == b"keep"
        assert list(base.iterdir()) == [sentinel]


def test_openapi_rechecks_after_model_preparation():
    from types import SimpleNamespace
    from unittest.mock import Mock, patch
    import scia_openapi_demo as demo

    active = Mock()
    active.info = {"pid": 99, "name": "esa.exe"}
    fake_psutil = SimpleNamespace(process_iter=Mock(side_effect=[[], [active]]))
    with tempfile.TemporaryDirectory() as t:
        base = Path(t)
        with patch.dict(sys.modules, {"psutil": fake_psutil}), \
                patch.object(demo, "os", SimpleNamespace(name="nt")), \
                patch.object(demo, "resolve_version", return_value="24.0"), \
                patch.object(demo, "scia_paths", return_value=(base, base, base)), \
                patch.object(demo, "add_references"), patch.object(demo, "build_model"), \
                patch.object(demo, "new_demo_directory") as make_dir:
            try:
                demo.run("24.0", 6000, -10, base / "out", False)
            except SystemExit as e:
                assert "PID 99" in str(e)
            else:
                raise AssertionError("new SCIA session must block the demo")
            make_dir.assert_not_called()
        active.kill.assert_not_called()
        assert not list(base.iterdir())


def test_openapi_failed_start_disposes_without_opening_project():
    from types import SimpleNamespace
    from unittest.mock import Mock, patch
    import scia_openapi_demo as demo

    fake_psutil = SimpleNamespace(process_iter=Mock(return_value=[]))
    env = Mock()
    env.RunSCIAEngineer.return_value = False
    factory = Mock(return_value=env)
    factory.GuiMode = SimpleNamespace(ShowWindowShow=1, ShowWindowHide=0)
    getter = Mock()
    utils = SimpleNamespace(SciaFileGetter=getter)
    results = SimpleNamespace()
    api = SimpleNamespace(Environment=factory, SaveMode=Mock(), ApiGuid=Mock(), Utils=utils, Results=results)
    modules = {
        "psutil": fake_psutil,
        "SCIA": SimpleNamespace(OpenAPI=api),
        "SCIA.OpenAPI": api,
        "SCIA.OpenAPI.Utils": utils,
        "SCIA.OpenAPI.Results": results,
        "SciaTools.Kernel.ModelExchangerExtension.Models.Exchange": SimpleNamespace(AdmChangeStatus=Mock()),
        "Results64Enums": SimpleNamespace(),
    }
    with tempfile.TemporaryDirectory() as t:
        base = Path(t)
        sentinel = base / "existing.tmp"
        sentinel.write_bytes(b"keep")
        with patch.dict(sys.modules, modules), patch.object(demo, "os", SimpleNamespace(name="nt")), \
                patch.object(demo, "resolve_version", return_value="24.0"), \
                patch.object(demo, "scia_paths", return_value=(base, base, base)), \
                patch.object(demo, "add_references"), patch.object(demo, "build_model"):
            assert demo.run("24.0", 6000, -10, base / "out", False) == 1
        env.Dispose.assert_called_once()
        env.OpenProject.assert_not_called()
        getter.assert_not_called()
        working = Path(factory.call_args.args[1])
        assert working.is_dir() and working.parent == base and not list(working.iterdir())
        assert sentinel.read_bytes() == b"keep"


def test_openapi_temp_isolation_and_inventory():
    from types import SimpleNamespace
    from unittest.mock import Mock, patch
    import scia_openapi_demo as demo

    fake_psutil = SimpleNamespace(process_iter=Mock(return_value=[]))
    with patch.dict(sys.modules, {"psutil": fake_psutil}):
        demo.require_scia_idle()
    with tempfile.TemporaryDirectory() as t:
        base = Path(t)
        sentinel = base / "keep.tmp"
        sentinel.write_text("keep", encoding="utf-8")
        first = demo.new_demo_directory(base)
        second = demo.new_demo_directory(base)
        assert first != second and first.parent == second.parent == base
        assert not list(first.iterdir()) and not list(second.iterdir())
        assert sentinel.read_text(encoding="utf-8") == "keep"
    with patch.object(sys, "argv", ["scia_openapi_demo.py", "--list-versions"]), \
            patch.object(demo, "os", SimpleNamespace(name="nt")), \
            patch.object(demo, "installed_versions", return_value=["24.0"]), \
            patch.object(demo, "require_scia_idle") as guard, \
            patch.object(demo, "new_demo_directory") as create:
        assert demo.main() == 0
        guard.assert_not_called()
        create.assert_not_called()


def test_preview_cjk_font_fallback_and_4k_label_size():
    import contextlib
    import io
    import warnings
    import saf_preview

    for name in ("Microsoft YaHei", "SimHei", "PingFang SC", "Noto Sans CJK SC", "Noto Sans CJK KR",
                 "Noto Sans CJK JP", "Noto Sans CJK TC", "Source Han Sans SC", "WenQuanYi Zen Hei",
                 "WenQuanYi Micro Hei"):
        assert name in saf_preview.CJK_FONT_CANDIDATES, name
    families = saf_preview.matplotlib.rcParams["font.sans-serif"]
    assert families[-1] == "DejaVu Sans" and all(f in families for f in saf_preview.CJK_FONTS)
    assert saf_preview.uhd_label_fontsize() == 8.1  # 27 px at 3840 px wide, 240 dpi
    assert saf_preview.uhd_label_fontsize(240, 7680) == 16.2  # scales with the canvas width
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        m = SafModel("中文测试模型")
        m.add_material("混凝土", "Concrete", "C30/37")
        m.add_rect_section("框架柱-500", "混凝土", 500, 500)
        m.add_storey("首层", 0.0)
        m.add_member((0, 0, 0), (0, 0, 3.6), "框架柱-500", "Column", name="框架柱-1")
        m.add_member((0, 0, 3.6), (6, 0, 3.6), "框架柱-500", "Beam", name="框架梁-1")
        p = m.save(t / "cn.xlsx")
        out = t / "cn.png"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = saf_preview.main([str(p), "-o", str(out), "--labels", "--4k"])
        assert code == 0 and out.is_file(), buf.getvalue()
        hdr = out.read_bytes()[:24]
        assert (int.from_bytes(hdr[16:20], "big"), int.from_bytes(hdr[20:24], "big")) == (3840, 2160)
        if not saf_preview.CJK_FONTS:
            print("skipping CJK glyph render check: matplotlib found no Chinese font on this machine")
            return
        assert families[0] in saf_preview.CJK_FONTS, families
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            saf_preview.draw(p, out, labels=True, dpi=240, uhd=True)
        missing = [str(w.message) for w in caught if "missing from font" in str(w.message)]
        assert not missing, missing


def test_preview_layout_scale_colours_and_views():
    import contextlib
    import hashlib
    import io
    from PIL import Image, ImageChops
    import saf_preview

    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        m = SafModel("绘图质量检查")
        m.add_material("C30", "Concrete", "C30/37")
        m.add_rect_section("C500", "C30", 500, 500)
        m.add_storey("Base", 0.0)
        m.add_storey("Top", 4.5)
        xs, ys, h = (0.0, 6.0, 12.0), (0.0, 6.0), 4.5
        for x in xs:
            for y in ys:
                m.add_point_support((x, y, 0), "Fixed")
                m.add_member((x, y, 0), (x, y, h), "C500", "Column", name=f"ZK-{int(x)}-{int(y)}")
        for y in ys:
            for i, (x1, x2) in enumerate(zip(xs, xs[1:])):
                m.add_member((x1, y, h), (x2, y, h), "C500", "Beam", name=f"XL-{int(y)}-{i}")
        for x in xs:
            m.add_member((x, 0, h), (x, 6, h), "C500", "Beam", name=f"XLY-{int(x)}")
        s = m.add_surface([(0, 0, h), (12, 0, h), (12, 6, h), (0, 6, h)], "C30", 200, name="S1")
        m.add_opening(s, [(1, 1, h), (3, 1, h), (3, 3, h), (1, 3, h)], name="O1")
        p = m.save(t / "model.xlsx")

        # plan: equal scale on both axes, axes box hugs the 12 x 6 m geometry with a 6 % margin, no stretched canvas
        fig = saf_preview.build_figure(p, view="plan")
        fig.canvas.draw()
        ax = fig.axes[0]
        assert ax.get_aspect() == 1.0
        x0, x1 = ax.get_xlim()
        y0, y1 = ax.get_ylim()
        assert abs((x1 - x0) - 12.0 * 1.12) < 1e-6 and abs((y1 - y0) - (6.0 + 0.72 * 2)) < 1e-6, (x0, x1, y0, y1)
        plan_px_per_m = ax.bbox.width / (x1 - x0)
        assert abs(plan_px_per_m - ax.bbox.height / (y1 - y0)) < 1e-6
        saf_preview.plt.close(fig)

        # elevation: two panels, equal scale, the same pixels per metre as the plan (switching view keeps the scale)
        fig = saf_preview.build_figure(p, labels=True, view="elevation")
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        assert len(fig.axes) == 2
        for a in fig.axes:
            assert a.get_aspect() == 1.0
            u0, u1 = a.get_xlim()
            v0, v1 = a.get_ylim()
            assert abs(a.bbox.width / (u1 - u0) - plan_px_per_m) < 1e-6
            assert abs(a.bbox.height / (v1 - v0) - plan_px_per_m) < 1e-6
        # coincident projected members lose their duplicate labels; the remaining labels stay inside and never overlap
        assert len(fig._saf_dropped_labels) >= 6, fig._saf_dropped_labels
        visible = [tx for a in fig.axes for tx in a.texts if tx.get_visible()]
        assert visible
        boxes = [saf_preview._label_box(tx, renderer) for tx in visible]
        W, H = fig.bbox.x1, fig.bbox.y1
        for bx0, by0, bx1, by1 in boxes:
            assert bx0 >= 0 and by0 >= 0 and bx1 <= W and by1 <= H, (bx0, by0, bx1, by1, W, H)
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a0, b0, a1, b1 = boxes[i]
                c0, d0, c1, d1 = boxes[j]
                assert a1 < c0 or c1 < a0 or b1 < d0 or d1 < b0, (visible[i].get_text(), visible[j].get_text())
        saf_preview.plt.close(fig)

        # sheet: orthographic 3D box keeps the X:Y:Z proportions, plan equal scale, labels inside and apart
        fig = saf_preview.build_figure(p, labels=True, view="sheet")
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        ax3d, axpl = fig.axes[0], fig.axes[1]
        assert ax3d.elev == 30 and ax3d.azim == -60
        bx, by, bz = ax3d.get_box_aspect()
        assert abs(bx / by - (12.0 + 1.2) / (6.0 + 1.2)) < 1e-6 and abs(bz / by - 5.7 / (6.0 + 1.2)) < 1e-6, (bx, by, bz)
        assert axpl.get_aspect() == 1.0
        u0, u1 = axpl.get_xlim()
        v0, v1 = axpl.get_ylim()
        assert abs(axpl.bbox.width / (u1 - u0) - axpl.bbox.height / (v1 - v0)) < 1e-6
        visible = [tx for a in fig.axes for tx in a.texts if tx.get_visible()]
        assert len(visible) >= 13
        boxes = [saf_preview._label_box(tx, renderer) for tx in visible]
        W, H = fig.bbox.x1, fig.bbox.y1
        for bx0, by0, bx1, by1 in boxes:
            assert bx0 >= 0 and by0 >= 0 and bx1 <= W and by1 <= H
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a0, b0, a1, b1 = boxes[i]
                c0, d0, c1, d1 = boxes[j]
                assert a1 < c0 or c1 < a0 or b1 < d0 or d1 < b0, (visible[i].get_text(), visible[j].get_text())
        saf_preview.plt.close(fig)

        # colours: one fixed colour-blind safe palette, line style and hatch so types also differ in black and white
        assert saf_preview.COLORS == {"Column": "#D55E00", "Beam": "#0072B2"}
        assert saf_preview.LINESTYLES["Column"] != saf_preview.LINESTYLES["Beam"]
        assert saf_preview.SURFACE_HATCH and saf_preview.OPENING_HATCH
        assert saf_preview.SURFACE_HATCH != saf_preview.OPENING_HATCH

        def luminance(hex_colour):
            r, g, b = (int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
            return 0.2126 * r + 0.7152 * g + 0.0722 * b

        assert abs(luminance(saf_preview.COLORS["Column"]) - luminance(saf_preview.COLORS["Beam"])) > 0.06
        assert abs(luminance(saf_preview.SURFACE_FILL) - luminance(saf_preview.OPENING_FILL)) > 0.2
        fig = saf_preview.build_figure(p, view="iso")
        styles = {ln.get_color(): ln.get_linestyle() for ln in fig.axes[0].lines}
        assert styles[saf_preview.COLORS["Column"]] == saf_preview.LINESTYLES["Column"]
        assert styles[saf_preview.COLORS["Beam"]] == saf_preview.LINESTYLES["Beam"]
        saf_preview.plt.close(fig)
        a, b = t / "a.png", t / "b.png"
        saf_preview.draw(p, a, dpi=110)
        saf_preview.draw(p, b, dpi=110)
        assert hashlib.sha256(a.read_bytes()).hexdigest() == hashlib.sha256(b.read_bytes()).hexdigest()

        # views as explicit CLI parameters; --4k belongs to the sheet only
        for view in ("sheet", "iso", "plan", "elevation"):
            out = t / ("v_" + view + ".png")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                assert saf_preview.main([str(p), "-o", str(out), "--view", view]) == 0, buf.getvalue()
            assert out.is_file()
            if view in ("plan", "elevation"):
                im = Image.open(out).convert("RGB")
                bx = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).getbbox()
                w, h = im.size
                assert bx[0] / w < 0.03 and bx[1] / h < 0.05 and (w - bx[2]) / w < 0.03 and (h - bx[3]) / h < 0.05, (view, bx, im.size)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            assert saf_preview.main([str(p), "-o", str(t / "bad.png"), "--4k", "--view", "plan"]) == 2


def test_check_and_report_label_gross_and_net_slab_area():
    import contextlib
    import io
    from saf_report import report, to_markdown
    import saf_check

    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        m = SafModel("开洞楼板")
        m.add_material("C30", "Concrete", "C30/37")
        m.add_rect_section("C500", "C30", 500, 500)
        m.add_storey("首层", 0.0)
        m.add_point_support((0, 0, 0), "Fixed")
        m.add_member((0, 0, 0), (0, 0, 4.5), "C500", "Column", name="柱-1")
        s = m.add_surface([(0, 0, 4.5), (12, 0, 4.5), (12, 6, 4.5), (0, 6, 4.5)], "C30", 200, name="楼板-1")
        m.add_opening(s, [(1, 1, 4.5), (3, 1, 4.5), (3, 3, 4.5), (1, 3, 4.5)], name="洞口-1")
        p = m.save(t / "slab.xlsx")
        rep = check(p)
        assert not rep["errors"], rep["errors"]
        assert rep["surface_area_m2_by_thickness_mm"] == {"200": 72.0}
        assert rep["surface_area_gross_m2_by_thickness_mm"] == {"200": 72.0}
        assert rep["surface_area_net_m2_by_thickness_mm"] == {"200": 68.0}
        assert rep["openings_area_m2_by_thickness_mm"] == {"200": 4.0}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            saf_check.print_report(rep)
        assert "2D members t=200 mm: 72.0 m2 gross, 68.0 m2 net (openings 4.0 m2)" in buf.getvalue(), buf.getvalue()
        R = report(p)
        d = R["by_thickness"][("Plate", "C30", 0.2)]
        assert round(d["area"], 3) == 68.0 and round(d["gross_area"], 3) == 72.0, d
        md = to_markdown(R)
        assert "Net area [m2] | Gross area [m2]" in md, md
        assert "| Plate | C30 | 200 | 1 | 68.00 | 72.00 |" in md, md
        assert "gross area 72.00 m2 minus openings 4.00 m2 = net area 68.00 m2" in md, md


def test_preview_warns_missing_cjk_font_for_chinese_title_or_labels():
    import contextlib
    import io
    import saf_preview

    def run_main(args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = saf_preview.main([str(x) for x in args])
        return code, out.getvalue() + err.getvalue()

    def model(member_name):
        m = SafModel("t")
        m.add_material("C30", "Concrete", "C30/37")
        m.add_rect_section("C500", "C30", 500, 500)
        m.add_storey("Base", 0.0)
        m.add_member((0, 0, 0), (0, 0, 3.0), "C500", "Column", name=member_name)
        return m

    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        en = model("COL-1").save(t / "model.xlsx")
        cn_labels = model("柱-1").save(t / "labels_cn.xlsx")
        cn_title = model("COL-1").save(t / "中文模型.xlsx")

        saved = saf_preview.CJK_FONTS
        saf_preview.CJK_FONTS = []
        try:
            # Chinese file name in the title, no --labels: the note still prints (previously only --labels did)
            code, log = run_main([cn_title, "-o", t / "a.png"])
            assert code == 0, log
            assert "no Chinese-capable font found" in log, log

            # ASCII file name, --labels with a Chinese member name: note prints
            code, log = run_main([cn_labels, "-o", t / "b.png", "--labels"])
            assert code == 0, log
            assert "no Chinese-capable font found" in log, log

            # Pure English model and file name: no note, with or without labels, 4K or another view
            for extra, name in (([], "c.png"), (["--labels"], "d.png"), (["--4k"], "e.png"),
                                (["--view", "plan"], "f.png"), (["--view", "iso"], "g.png")):
                code, log = run_main([en, "-o", t / name, *extra])
                assert code == 0, log
                assert "no Chinese-capable font found" not in log, (extra, log)

            # helper: title comes from the file name (stem on the 4K sheet), plan/elevation titles are fixed English
            assert saf_preview._drawn_text_has_cjk(cn_title)
            assert saf_preview._drawn_text_has_cjk(cn_title, uhd=True)
            assert saf_preview._drawn_text_has_cjk(cn_title, view="iso")
            assert not saf_preview._drawn_text_has_cjk(cn_title, view="plan")
            assert not saf_preview._drawn_text_has_cjk(cn_title, view="elevation")
            assert not saf_preview._drawn_text_has_cjk(cn_labels)
            assert saf_preview._drawn_text_has_cjk(cn_labels, labels=True)
            assert not saf_preview._drawn_text_has_cjk(en, labels=True)
            assert saf_preview._has_cjk("框架梁") and not saf_preview._has_cjk("Beam B-1")
        finally:
            saf_preview.CJK_FONTS = saved


def test_bundled_font_assets_and_coverage():
    import hashlib

    from matplotlib.ft2font import FT2Font

    font_dir = ROOT / "skills" / "scia-engineer" / "assets" / "fonts"
    font_file = font_dir / "SourceHanSansSC-Regular.otf"
    copies = [p for p in ROOT.rglob("SourceHanSansSC-Regular.otf") if ".git" not in p.parts and "tests" not in p.parts]
    assert copies == [font_file], copies
    assert font_file.stat().st_size == 16_529_832
    assert hashlib.sha256(font_file.read_bytes()).hexdigest() == (
        "f1d8611151880c6c336aabeac4640ef434fa13cbfbf1ffe82d0a71b2a5637256"
    )
    licence = (font_dir / "LICENSE.txt").read_text(encoding="utf-8")
    assert "SIL OPEN FONT LICENSE Version 1.1" in licence
    manifest = (font_dir / "README.md").read_text(encoding="utf-8")
    assert "ef7364f7ac2564be1ae9c1d74276de2653fe38b73449070398c4fc0b7e032ff1" in manifest
    assert "09_SourceHanSansSC.zip" in manifest and "2.005R" in manifest
    charmap = FT2Font(str(font_file)).get_charmap()
    hanzi = [
        bytes([hi, lo]).decode("gb2312")
        for hi in range(0xB0, 0xF8)
        for lo in range(0xA1, 0xFF)
        if bytes([hi, lo]).decode("gb2312", errors="ignore")
    ]
    assert len(hanzi) == 6763
    assert [char for char in hanzi if ord(char) not in charmap] == []
    assert [chr(code) for code in range(32, 127) if code not in charmap] == []
    assert [ch for ch in "−–—±×÷≥≤°％‰·…“”‘’（）【】《》、。，：？！｜ηΩμ" if ord(ch) not in charmap] == []
    missing = set()
    for path in (ROOT / "skills").rglob("*"):
        if not path.is_file() or path.suffix.lower() in {".otf", ".ttf", ".ttc", ".png", ".pyc", ".xlsx"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for char in text:
            if char.isspace() or ord(char) < 0x20 or ord(char) == 0x7F:
                continue
            if ord(char) not in charmap:
                missing.add(char)
    assert missing == set(), "".join(sorted(missing))


def test_preview_uses_bundled_font_by_default():
    import saf_preview

    assert saf_preview.BUNDLED_FONT and saf_preview.BUNDLED_FONT.is_file()
    assert saf_preview.BUNDLED_FAMILY == "Source Han Sans SC"
    assert saf_preview.CJK_FONTS[0] == "Source Han Sans SC"
    assert saf_preview.matplotlib.rcParams["font.sans-serif"][0] == "Source Han Sans SC"
    assert saf_preview.matplotlib.rcParams["axes.unicode_minus"] is False


def test_preview_renders_chinese_4k_without_system_cjk_fonts():
    import os

    from PIL import Image

    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        m = SafModel("中文测试模型")
        m.add_material("混凝土", "Concrete", "C30/37")
        m.add_rect_section("框架柱-500", "混凝土", 500, 500)
        m.add_storey("首层", 0.0)
        m.add_member((0, 0, 0), (0, 0, 3.6), "框架柱-500", "Column", name="框架柱-1")
        m.add_member((0, 0, 3.6), (6, 0, 3.6), "框架柱-500", "Beam", name="框架梁-1")
        p = m.save(t / "中文测试模型.xlsx")
        out = t / "out.png"
        mplconfig = t / "mplconfig"
        mplconfig.mkdir()
        code = (
            "import json, sys\n"
            "from matplotlib import font_manager\n"
            "from matplotlib.ft2font import FT2Font\n"
            "kept = []\n"
            "for entry in font_manager.fontManager.ttflist:\n"
            "    try:\n"
            "        cmap = FT2Font(entry.fname).get_charmap()\n"
            "    except (OSError, RuntimeError):\n"
            "        continue\n"
            "    if ord('中') in cmap:\n"
            "        continue\n"
            "    kept.append(entry)\n"
            "font_manager.fontManager.ttflist = kept\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "import saf_preview\n"
            "print(json.dumps({'cj': saf_preview.CJK_FONTS,\n"
            "                  'sans': saf_preview.matplotlib.rcParams['font.sans-serif']}, ensure_ascii=False))\n"
            "sys.exit(saf_preview.main([sys.argv[2], '-o', sys.argv[3], '--labels', '--4k']))\n"
        )
        env = dict(
            os.environ,
            MPLCONFIGDIR=str(mplconfig),
            PYTHONUTF8="1",
            PYTHONIOENCODING="utf-8",
        )
        done = subprocess.run(
            [sys.executable, "-c", code, str(ENG), str(p), str(out)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=120,
        )
        assert done.returncode == 0, done.stdout + done.stderr
        assert "Source Han Sans SC" in done.stdout, done.stdout
        assert "missing from font" not in done.stderr, done.stderr
        assert "缺少以下字形" not in done.stderr, done.stderr
        assert "no Chinese-capable font found" not in done.stderr, done.stderr
        assert out.is_file()
        with Image.open(out) as image:
            assert image.size == (3840, 2160)


def test_preview_warns_missing_rare_glyph_and_keeps_matplotlib_warning():
    import contextlib
    import io
    import warnings

    import saf_preview

    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        rare = "\U00020000"  # CJK Extension B: not in the bundled Source Han Sans SC
        m = SafModel("t")
        m.add_material("C30", "Concrete", "C30/37")
        m.add_rect_section("C500", "C30", 500, 500)
        m.add_storey("Base", 0.0)
        m.add_member((0, 0, 0), (0, 0, 3.0), "C500", "Column", name="库存" + rare)
        p = m.save(t / "rare.xlsx")
        err = io.StringIO()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            with contextlib.redirect_stderr(err):
                saf_preview.draw(p, t / "rare.png", labels=True, dpi=80)
        log = err.getvalue()
        assert "字体缺少以下字形，这些字符无法渲染" in log, log
        assert rare in log, log
        messages = [str(w.message) for w in caught]
        assert any("missing from font" in msg and "131072" in msg for msg in messages), messages


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok {fn.__name__}")
    print(f"{len(tests)} tests passed")

