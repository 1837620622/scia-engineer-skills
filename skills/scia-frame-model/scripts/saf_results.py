#!/usr/bin/env python3
"""Results pictures (contour plots, 云图) and the numbers behind them, for a model calculated in SCIA.

The script cannot calculate anything: SCIA does. It makes sure every picture a report needs gets
taken with the right settings, and that every number written in the report comes from SCIA and
passes the hand checks.

    python saf_results.py plan  model_saf.xlsx               # writes results.yaml + results_plan.md next to it
    python saf_results.py check model_saf.xlsx results.yaml  # after SCIA: reactions vs hand totals, limits, gaps

plan  reads the load cases, combinations, members and slabs of the SAF file and writes
      - results_plan.md: one row per picture (SCIA tree path, result case, value, settings, file name)
      - results.yaml: a form to fill in with values read in SCIA (reaction per load case with the
        expected total already in it, extreme displacement, moment, axial force, stress, each with
        where it occurs) and the picture list with a done flag
check reads the filled results.yaml and reports per load case how far the SCIA reaction is from the
      hand total, whether the displacement meets span/limit, which values and pictures are missing,
      and the pixel size of every picture (4K: width 3840 by default, --exact-4k for 3840x2160).
      Exit code 1 when a value is missing, a picture file is missing or a check fails.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from saf_check import read_sheets, split  # noqa: E402
from saf_report import report  # noqa: E402

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

# SCIA Engineer 24 to 26 result tree (help.scia.net/24.0/en/results/basics/results_basics.htm)
RESULT_KEYS = [
    ("max_displacement_mm", "largest total displacement, SLS (3D displacement, U_total)"),
    ("max_displacement_at", "where (member or node name and storey)"),
    ("beam_max_My_kNm", "largest beam bending moment |My|, ULS (Beams > 1D internal forces)"),
    ("beam_max_My_at", "which beam"),
    ("column_max_N_kN", "largest column axial force |N|, ULS (Beams > 1D internal forces, filter columns)"),
    ("column_max_N_at", "which column"),
    ("max_stress_MPa", "largest stress, ULS (3D stress, value as in the picture)"),
    ("max_stress_at", "where"),
    ("stress_value", "which stress value was plotted (sigma_x, sigma_E ...)"),
]
SLAB_KEYS = [
    ("slab_max_uz_mm", "largest slab deflection uz, SLS (2D Members > 2D displacement)"),
    ("slab_max_uz_at", "which slab / storey"),
]


def image_size(path: Path) -> Optional[Tuple[int, int]]:
    """(width, height) of a PNG, JPEG or BMP file from its header, None for other formats."""
    import struct
    with open(path, "rb") as fh:
        head = fh.read(32)
        if head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
            return struct.unpack(">II", head[16:24])
        if head[:2] == b"BM" and len(head) >= 26:
            w, h = struct.unpack("<ii", head[18:26])
            return w, abs(h)
        if head[:2] == b"\xff\xd8":
            fh.seek(2)
            while True:
                b = fh.read(1)
                while b and b != b"\xff":
                    b = fh.read(1)
                while b == b"\xff":
                    b = fh.read(1)
                if not b:
                    return None
                marker = b[0]
                seg = fh.read(2)
                if len(seg) < 2:
                    return None
                ln = struct.unpack(">H", seg)[0]
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    data = fh.read(5)
                    h, w = struct.unpack(">HH", data[1:5])
                    return w, h
                fh.seek(ln - 2, 1)
    return None


def _f(v, d=0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


def _is_column(r) -> bool:
    return str(r.get("Type", "")).lower() == "column"


def pick_combinations(S) -> Tuple[Optional[str], Optional[str]]:
    """(ULS name, SLS name) from StructuralLoadCombination, by category / national standard / name."""
    uls = sls = None
    for r in S.get("StructuralLoadCombination", []):
        text = " ".join(str(r.get(k, "")) for k in ("Name", "Category", "National standard", "Description")).upper()
        if uls is None and "ULS" in text:
            uls = str(r["Name"])
        elif sls is None and "SLS" in text:
            sls = str(r["Name"])
    return uls, sls


def longest_beam_span(S) -> float:
    """Longest straight span between columns: consecutive collinear beams through nodes without a
    column are merged, so a beam split at a secondary beam still counts as one span."""
    nodes = {str(r["Name"]): (_f(r.get("Coordinate X [m]")), _f(r.get("Coordinate Y [m]")), _f(r.get("Coordinate Z [m]")))
             for r in S.get("StructuralPointConnection", [])}
    col_nodes, beams = set(), []
    for r in S.get("StructuralCurveMember", []):
        ns = split(r.get("Nodes"))
        if len(ns) < 2 or ns[0] not in nodes or ns[-1] not in nodes:
            continue
        if _is_column(r):
            col_nodes.update((ns[0], ns[-1]))
        else:
            beams.append((ns[0], ns[-1]))
    best = 0.0
    adj: Dict[str, List[str]] = {}
    for a, b in beams:
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)

    def unit(a, b):
        pa, pb = nodes[a], nodes[b]
        d = math.dist(pa, pb)
        return tuple((q - p) / d for p, q in zip(pa, pb)) if d > 1e-9 else (0.0, 0.0, 0.0)

    for a, b in beams:
        u = unit(a, b)
        ends = []
        for start, nxt, sign in ((a, b, 1), (b, a, -1)):
            cur, prev = start, nxt
            while cur not in col_nodes:
                step = [n for n in adj.get(cur, []) if n != prev and
                        all(abs(x - sign * -y) < 1e-6 for x, y in zip(unit(cur, n), u))]
                if not step:
                    break
                prev, cur = cur, step[0]
            ends.append(cur)
        best = max(best, math.dist(nodes[ends[0]], nodes[ends[1]]))
    return best


# Result tree per SCIA Engineer version. The names below (3D displacement, 3D stress, Supports > Reactions,
# Beams > 1D internal forces, 2D Members > 2D displacement / internal forces) are the same from 19.1 to 26;
# 3D stress on 2D members exists since 14.1. SCIA 26/2027 has the new interface: same commands, found in
# the Results workstation or with the command search.
VERSIONS = {"19": "classic", "20": "classic", "21": "classic", "22": "classic", "23": "classic",
            "24": "classic", "25": "classic", "26": "new", "2026": "new", "2027": "new"}


def ui_note(version: str) -> str:
    v = str(version).split(".")[0]
    ui = VERSIONS.get(v)
    if ui is None:
        return (f"SCIA {version}: not a version these paths were checked for (19.1 to 26/2027); "
                "find each command by name with the command search.")
    if ui == "new":
        return (f"SCIA {version} (new interface): open the Results workstation; the command names below are "
                "the same, use the command search when a path differs.")
    return f"SCIA {version} (classic interface): Main tree > Results after the calculation."


def figure_list(S, uls: Optional[str], sls: Optional[str]) -> List[Dict[str, str]]:
    has_cols = any(_is_column(r) for r in S.get("StructuralCurveMember", []))
    has_beams = any(not _is_column(r) for r in S.get("StructuralCurveMember", []))
    has_slabs = bool(S.get("StructuralSurfaceMember"))
    U = f"Combination {uls}" if uls else "the ULS combination (none in the file: create EN-ULS (STR/GEO) Set B)"
    L = f"Combination {sls}" if sls else "the SLS combination (none in the file: create EN-SLS Characteristic)"
    F = [
        {"id": "model_3d", "file": "01_model_3d.png", "path": "Rendered axonometric view of the whole model (Render button, axonometry)",
         "case": "-", "value": "-", "settings": "Show structure with cross-sections rendered, grid labels on",
         "report": "model, 3D"},
        {"id": "model_plan", "file": "02_model_plan.png", "path": "View > Set view > Top view, one storey (Activity: by storey)",
         "case": "-", "value": "-", "settings": "Grid labels and dimensions on, member names off", "report": "model, 2D"},
        {"id": "loads", "file": "03_loads.png", "path": "Main tree > Load cases / Loads, active load case chosen in the toolbar",
         "case": "each load case", "value": "-", "settings": "Load values on (View parameters > Loads > Labels)",
         "report": "loading"},
        {"id": "displacement_3d", "file": "04_3d_displacement.png", "path": "Results > 3D displacement",
         "case": L, "value": "U_total (or u_z)", "report": "results, displacement",
         "settings": "Selection All, Deformed structure On, Refresh; legend on; read the extreme from the legend or Preview"},
        {"id": "stress_3d", "file": "05_3d_stress.png", "path": "Results > 3D stress",
         "case": U, "value": "Basic magnitudes sigma_x (concrete) or Principal magnitudes sigma_E (von Mises)",
         "report": "results, stress",
         "settings": "Selection All, 1D members On, 2D positive and negative face On, Deformed structure Off, Refresh"},
    ]
    if has_slabs:
        F.append({"id": "slab_uz", "file": "06_slab_uz.png", "path": "Results > 2D Members > 2D displacement",
                  "case": L, "value": "uz", "report": "results, slab deflection",
                  "settings": "Location In nodes, avg. on macro; Drawing setup 2D: Isobands, Numbers on extremes; select one storey"})
    if has_beams:
        F.append({"id": "beam_My", "file": "07_beam_My.png", "path": "Results > Beams > 1D internal forces",
                  "case": U, "value": "My", "report": "results, internal forces",
                  "settings": "Filter Type of beam = beam (or one frame selected), Drawing setup 1D: values on extremes"})
    if has_cols:
        F.append({"id": "column_N", "file": "08_column_N.png", "path": "Results > Beams > 1D internal forces",
                  "case": U, "value": "N", "report": "results, internal forces",
                  "settings": "Filter Type of beam = column, values on extremes"})
    F.append({"id": "reactions", "file": "09_reactions.png", "path": "Results > Supports > Reactions; Resultant of reactions",
              "case": "each load case, then ULS", "value": "Rz", "report": "check (keep, not always in the report)",
              "settings": "Resultant of reactions gives the sum per load case directly: copy it into results.yaml"})
    return F


def plan(saf: Path, out_dir: Path, ratio: float, uls_name: Optional[str] = None,
         sls_name: Optional[str] = None, version: str = "24") -> Tuple[Path, Path]:
    S = read_sheets(saf)
    R = report(saf)
    uls, sls = pick_combinations(S)
    uls, sls = uls_name or uls, sls_name or sls
    names = {str(r["Name"]) for r in S.get("StructuralLoadCombination", [])}
    for n in (uls_name, sls_name):
        if n and n not in names:
            print(f"WARNING combination {n} is not in the file; create it in SCIA with this name")
    span = longest_beam_span(S)
    figs = figure_list(S, uls, sls)
    reactions = {}
    for case, d in sorted(R["loads"].items()):
        tot = d["surface"] + d["line"] + d["point"] + d.get("self_weight", 0.0)
        reactions[case] = {"expected_Rz_kN": round(-tot, 1), "scia_Rz_kN": None}
    has_slabs = bool(S.get("StructuralSurfaceMember"))
    form = {
        "model": saf.name,
        "scia_version": version,
        "combinations": {"uls": uls, "sls": sls},
        "deflection_limit": {"span_m": round(span, 3), "ratio": ratio,
                             "limit_mm": round(span * 1000 / ratio, 1) if span else None},
        "reactions": reactions,
        "results": {k: None for k, _ in RESULT_KEYS + (SLAB_KEYS if has_slabs else [])},
        "figures": [{"id": f["id"], "file": f["file"], "done": False} for f in figs],
        "notes": "Fill every value from SCIA (legend, Preview table or Resultant of reactions); never estimate.",
    }
    yml = out_dir / "results.yaml"
    if yaml is None:
        raise SystemExit("ERROR PyYAML is needed: pip install PyYAML")
    head = "# Fill from SCIA, then: python saf_results.py check <model> results.yaml\n"
    yml.write_text(head + yaml.safe_dump(form, allow_unicode=True, sort_keys=False), encoding="utf-8")

    md = [f"# Results plan: {saf.name}", "",
          f"ULS combination: {uls or 'none in the file'}; SLS combination: {sls or 'none in the file'}. "
          f"Longest beam span {span:.2f} m, deflection limit span/{ratio:g} = "
          f"{span * 1000 / ratio:.1f} mm." if span else "No beams found, no deflection limit.", "",
          ui_note(version), "",
          "Calculate first (Linear calculation). Every picture is SCIA's own drawing, saved by SCIA: "
          "right-click in the scene > Save image to file > PNG or JPG > width 3840 px (4K UHD; height follows "
          "the window, so keep the graphic window 16:9 for 3840x2160), anti-aliasing Super, JPEG quality 100, "
          "isoline palette (legend) On. No screenshots, no redrawn or retouched contours.", "",
          "| # | File | SCIA tree | Result case | Value | Settings | For |", "|---|---|---|---|---|---|---|"]
    for i, f in enumerate(figs, 1):
        md.append(f"| {i} | {f['file']} | {f['path']} | {f['case']} | {f['value']} | {f['settings']} | {f['report']} |")
    md += ["", "## Numbers to read (into results.yaml)", ""]
    for k, txt in RESULT_KEYS + (SLAB_KEYS if has_slabs else []):
        md.append(f"- `{k}`: {txt}")
    md += ["- `reactions`: Results > Supports > Resultant of reactions, Rz per load case (expected values are filled in)", "",
           "Then run `saf_results.py check` and write only checked numbers into the report.", ""]
    mdp = out_dir / "results_plan.md"
    mdp.write_text("\n".join(md), encoding="utf-8")
    return yml, mdp


def check(saf: Path, yml: Path, tol: float, sw_tol: float, min_width: int = 3840,
          exact: Optional[Tuple[int, int]] = None) -> Tuple[str, bool]:
    if yaml is None:
        raise SystemExit("ERROR PyYAML is needed: pip install PyYAML")
    data = yaml.safe_load(yml.read_text(encoding="utf-8")) or {}
    R = report(saf)
    ok = True
    out = [f"# Results check: {saf.name}", "", "## Reactions (sum of Rz per load case)", "",
           "| Load case | Expected [kN] | SCIA [kN] | Difference | Status |", "|---|---:|---:|---:|---|"]
    sw_cases = {c for c, d in R["loads"].items() if "self_weight" in d}
    reactions = data.get("reactions") or {}
    for case, d in sorted(R["loads"].items()):
        exp = -(d["surface"] + d["line"] + d["point"] + d.get("self_weight", 0.0))
        got = (reactions.get(case) or {}).get("scia_Rz_kN")
        if got in (None, ""):
            out.append(f"| {case} | {exp:.1f} | missing | - | MISSING |")
            ok = False
            continue
        got = _f(got)
        sign = ""
        if exp and got and (got > 0) != (exp > 0):
            sign = " (opposite sign: check the reaction sign convention)"
            got_cmp = -got
        else:
            got_cmp = got
        diff = (got_cmp - exp) / exp * 100 if exp else 0.0
        lim = sw_tol if case in sw_cases else tol
        status = "ok" if abs(diff) <= lim else "FAIL"
        if case in sw_cases and R["self_weight_missing"] and status == "FAIL":
            status = ("not checked: no section area in the file for "
                      + ", ".join(sorted(R["self_weight_missing"])) + "; compare by hand")
        if status == "FAIL":
            ok = False
        note = " (self weight: joints counted twice by hand, a few % is normal)" if case in sw_cases else ""
        out.append(f"| {case} | {exp:.1f} | {got:.1f} | {diff:+.1f}% | {status}{sign}{note} |")
    extra = sorted(set(reactions) - set(R["loads"]))
    if extra:
        out.append(f"\nIn results.yaml but not in the model: {', '.join(extra)}")

    out += ["", "## Values", ""]
    res = data.get("results") or {}
    for k, txt in RESULT_KEYS + (SLAB_KEYS if "slab_max_uz_mm" in res else []):
        v = res.get(k)
        if v in (None, ""):
            out.append(f"- MISSING `{k}`: {txt}")
            ok = False
        else:
            out.append(f"- `{k}` = {v}")
    lim = (data.get("deflection_limit") or {}).get("limit_mm")
    for k in ("max_displacement_mm", "slab_max_uz_mm"):
        v = res.get(k)
        if v not in (None, "") and lim:
            st = "ok" if abs(_f(v)) <= _f(lim) else "EXCEEDS"
            out.append(f"- {k} {abs(_f(v)):.1f} mm vs limit {_f(lim):.1f} mm: {st}"
                       + (" (say so in the report; do not reword it as acceptable)" if st != "ok" else ""))

    out += ["", "## Pictures", ""]
    for f in data.get("figures") or []:
        p = (yml.parent / str(f.get("file", ""))) if f.get("file") else None
        exists = p is not None and p.is_file()
        if not f.get("done"):
            out.append(f"- TODO {f.get('id')}: {f.get('file')}")
            ok = False
        elif not exists:
            out.append(f"- MISSING FILE {f.get('id')}: {p}")
            ok = False
        else:
            size = image_size(p)
            if size is None:
                out.append(f"- ok {f.get('id')}: {f.get('file')} (size not read: not PNG/JPEG/BMP)")
                continue
            w, h = size
            msg = f"{f.get('file')} {w}x{h}"
            if exact and (w, h) != exact:
                out.append(f"- WRONG SIZE {f.get('id')}: {msg}, needs {exact[0]}x{exact[1]} "
                           "(Save image to file width 3840 with the graphic window at 16:9)")
                ok = False
            elif w < min_width:
                out.append(f"- TOO SMALL {f.get('id')}: {msg}, needs width >= {min_width} "
                           "(right-click > Save image to file, width 3840, anti-aliasing super)")
                ok = False
            else:
                ratio = "" if abs(w / h - 16 / 9) < 0.01 else " (not 16:9: window aspect differs)"
                out.append(f"- ok {f.get('id')}: {msg}{ratio}")
    out += ["", "All checks passed." if ok else "Not finished: fix the items above before writing the report.", ""]
    return "\n".join(out), ok


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Plan and check SCIA result pictures (contour plots) and numbers.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="write results_plan.md and results.yaml for a SAF model")
    p.add_argument("saf", type=Path)
    p.add_argument("-o", "--out-dir", type=Path, help="folder for the two files (default: next to the model)")
    p.add_argument("--ratio", type=float, default=250.0, help="deflection limit span/ratio (default 250)")
    p.add_argument("--uls", help="name of the ULS combination to use (default: found in the file)")
    p.add_argument("--sls", help="name of the SLS combination to use (default: found in the file)")
    p.add_argument("--scia-version", default="24", help="SCIA Engineer version the pictures are made in (19 to 26, 2027)")
    c = sub.add_parser("check", help="check a filled results.yaml against the model")
    c.add_argument("saf", type=Path)
    c.add_argument("results", type=Path)
    c.add_argument("--tol", type=float, default=2.0, help="allowed reaction difference in %% (default 2)")
    c.add_argument("--sw-tol", type=float, default=6.0, help="allowed difference for the self-weight case in %% (default 6)")
    c.add_argument("--min-width", type=int, default=3840,
                   help="smallest picture width in pixels (default 3840 = 4K UHD; 0 skips the size check)")
    c.add_argument("--exact-4k", action="store_true", help="every picture must be exactly 3840x2160")
    c.add_argument("-o", "--out", type=Path, help="write the Markdown check here")
    a = ap.parse_args(argv)
    if not a.saf.is_file():
        print(f"ERROR file not found: {a.saf}")
        return 1
    if a.cmd == "plan":
        out_dir = a.out_dir or a.saf.parent
        out_dir.mkdir(parents=True, exist_ok=True)
        if a.ratio <= 0:
            print("ERROR --ratio must be positive")
            return 1
        for f in plan(a.saf, out_dir, a.ratio, a.uls, a.sls, a.scia_version):
            print(f"written {f}")
        return 0
    if not a.results.is_file():
        print(f"ERROR file not found: {a.results}")
        return 1
    md, ok = check(a.saf, a.results, a.tol, a.sw_tol, a.min_width, (3840, 2160) if a.exact_4k else None)
    if a.out:
        a.out.write_text(md, encoding="utf-8")
        print(f"written {a.out}")
    print(md)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
