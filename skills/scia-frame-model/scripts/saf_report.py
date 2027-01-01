#!/usr/bin/env python3
"""Quantity take-off and load summary of a SAF xlsx, with a hand check of the vertical load.

    python saf_report.py model_saf.xlsx                 # print a Markdown report
    python saf_report.py model_saf.xlsx -o report.md    # write it to a file
    python saf_report.py model_saf.xlsx --csv q.csv     # members/plates per section as CSV

Gives, per section and per 2D thickness: count, length or area, volume, mass (when the area of the
section is known: rectangles, circles, or a filled 'A [m2]' column); per load case: the total vertical
load of surface, line and point actions; the self weight of everything with a known volume. Compare
the totals with the sum of reactions in SCIA after the calculation (they should match within a few %).
Works on any SAF file that saf_check.py can read. Needs openpyxl only.
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from saf_check import read_sheets, split  # noqa: E402

DEFAULT_DENSITY = {"concrete": 2500.0, "steel": 7850.0, "timber": 500.0, "aluminium": 2700.0, "masonry": 1800.0}
G = 9.81


def _f(v, default: float = 0.0) -> float:
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return default


def section_area(row: Dict[str, object]) -> Optional[float]:
    """Cross-section area in m2, or None when it cannot be derived from the sheet."""
    if row.get("A [m2]") not in (None, ""):
        return _f(row["A [m2]"])
    shape = str(row.get("Shape") or "").lower()
    p = [_f(v) / 1000.0 for v in split(row.get("Parameters [mm]"))]
    if shape.startswith("rect") and len(p) >= 2:
        return p[0] * p[1]
    if shape.startswith("circ") and p:
        return math.pi * p[0] ** 2 / 4
    return None


def polygon_area(pts: List[Tuple[float, float, float]]) -> float:
    n = len(pts)
    sx = sy = sz = 0.0
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        sx += a[1] * b[2] - a[2] * b[1]
        sy += a[2] * b[0] - a[0] * b[2]
        sz += a[0] * b[1] - a[1] * b[0]
    return 0.5 * math.sqrt(sx * sx + sy * sy + sz * sz)


def report(path: Path) -> Dict[str, object]:
    S = read_sheets(path)
    nodes = {str(r["Name"]): (_f(r.get("Coordinate X [m]")), _f(r.get("Coordinate Y [m]")), _f(r.get("Coordinate Z [m]")))
             for r in S.get("StructuralPointConnection", [])}
    dens = {}
    for r in S.get("StructuralMaterial", []):
        um = r.get("Unit mass [kg/m3]")
        dens[str(r["Name"])] = _f(um) if um not in (None, "") else DEFAULT_DENSITY.get(str(r.get("Type", "")).lower(), 0.0)
    secs = {str(r["Name"]): r for r in S.get("StructuralCrossSection", [])}

    def pts_of(names) -> List[Tuple[float, float, float]]:
        return [nodes[n] for n in split(names) if n in nodes]

    def length(r) -> float:
        if r.get("Length [m]") not in (None, ""):
            return _f(r["Length [m]"])
        p = pts_of(r.get("Nodes"))
        return sum(math.dist(a, b) for a, b in zip(p, p[1:]))

    mem_len: Dict[str, float] = {}
    by_sec: Dict[str, Dict[str, object]] = {}
    for r in S.get("StructuralCurveMember", []):
        sec = str(r.get("Cross section"))
        L = length(r)
        mem_len[str(r["Name"])] = L
        d = by_sec.setdefault(sec, {"count": 0, "length": 0.0})
        d["count"] += 1
        d["length"] += L
    sw_total = 0.0
    sw_unknown = []
    for sec, d in by_sec.items():
        row = secs.get(sec, {})
        A = section_area(row)
        mat = str(row.get("Material", ""))
        d["material"] = mat
        d["profile"] = row.get("Profile") or row.get("Shape") or ""
        d["volume"] = A * d["length"] if A is not None else None
        d["mass_t"] = d["volume"] * dens.get(mat, 0) / 1000 if d["volume"] is not None else None
        if d["mass_t"] is not None:
            sw_total += d["mass_t"] * G
        else:
            sw_unknown.append(sec)

    openings: Dict[str, float] = {}
    for r in S.get("StructuralSurfaceMemberOpening", []):
        openings[str(r.get("2D Member"))] = openings.get(str(r.get("2D Member")), 0.0) + polygon_area(pts_of(r.get("Nodes")))
    plate_area: Dict[str, float] = {}
    by_thk: Dict[Tuple[str, str, float], Dict[str, float]] = {}
    for r in S.get("StructuralSurfaceMember", []):
        name = str(r["Name"])
        gross = polygon_area(pts_of(r.get("Nodes")))
        # SAF 2.2.0: openings are separate objects placed in a 2D member; volume, mass, self weight and surface
        # loads use the net area (member polygon minus its openings). The gross area is kept for comparison with
        # saf_check.py, which reports both.
        A = gross - openings.get(name, 0.0)
        plate_area[name] = A
        t = _f(r.get("Thickness [mm]")) / 1000.0
        key = (str(r.get("Type", "Plate")), str(r.get("Material", "")), t)
        d = by_thk.setdefault(key, {"count": 0, "area": 0.0, "gross_area": 0.0})
        d["count"] += 1
        d["area"] += A
        d["gross_area"] += gross
    for (typ, mat, t), d in by_thk.items():
        d["volume"] = d["area"] * t
        d["mass_t"] = d["volume"] * dens.get(mat, 0) / 1000
        sw_total += d["mass_t"] * G

    loads: Dict[str, Dict[str, float]] = {}

    def add(case, kind, value):
        loads.setdefault(str(case), {"surface": 0.0, "line": 0.0, "point": 0.0})[kind] += value

    for r in S.get("StructuralSurfaceAction", []):
        if str(r.get("Direction", "Z")).upper() == "Z":
            add(r.get("Load case"), "surface", _f(r.get("Value [kN/m2]")) * plate_area.get(str(r.get("2D Member")), 0.0))
    for r in S.get("StructuralCurveAction", []):
        if str(r.get("Direction", "Z")).upper() != "Z" or not r.get("Member"):
            continue
        L = mem_len.get(str(r.get("Member")), 0.0)
        frac = abs(_f(r.get("End point [m]"), 1.0) - _f(r.get("Start point [m]"), 0.0))
        if str(r.get("Coordinate definition", "Relative")).lower().startswith("rel"):
            L *= frac or 1.0
        v1 = _f(r.get("Value 1 [kN/m]"))
        v2 = _f(r.get("Value 2 [kN/m]"), v1) if r.get("Value 2 [kN/m]") not in (None, "") else v1
        add(r.get("Load case"), "line", (v1 + v2) / 2 * L)
    for r in S.get("StructuralPointAction", []):
        if str(r.get("Direction", "Z")).upper() == "Z":
            add(r.get("Load case"), "point", _f(r.get("Value [kN]")))
    cases = {str(r["Name"]): r for r in S.get("StructuralLoadCase", [])}
    for name, r in cases.items():
        if str(r.get("Load type", "")).lower() == "self weight":
            loads.setdefault(name, {"surface": 0.0, "line": 0.0, "point": 0.0})["self_weight"] = -sw_total
    supports = len(S.get("StructuralPointSupport", [])) + len(S.get("StructuralEdgeConnection", []))
    return {"file": str(path), "by_section": by_sec, "by_thickness": by_thk, "loads": loads,
            "self_weight_kN": sw_total, "self_weight_missing": sw_unknown, "supports": supports, "cases": cases}


def to_markdown(R: Dict[str, object]) -> str:
    out = [f"# SAF report: {Path(str(R['file'])).name}", "", "## 1D members per section", "",
           "| Section | Material | Count | Length [m] | Volume [m3] | Mass [t] |", "|---|---|---:|---:|---:|---:|"]
    for sec, d in sorted(R["by_section"].items()):
        vol = "n/a" if d["volume"] is None else f"{d['volume']:.2f}"
        mass = "n/a" if d["mass_t"] is None else f"{d['mass_t']:.2f}"
        out.append(f"| {sec} | {d['material']} | {d['count']} | {d['length']:.2f} | {vol} | {mass} |")
    out += ["", "## 2D members per thickness (net area: openings deducted)", "",
            "| Type | Material | t [mm] | Count | Net area [m2] | Gross area [m2] | Volume [m3] | Mass [t] |",
            "|---|---|---:|---:|---:|---:|---:|---:|"]
    for (typ, mat, t), d in sorted(R["by_thickness"].items()):
        out.append(f"| {typ} | {mat} | {t * 1000:.0f} | {d['count']} | {d['area']:.2f} | {d.get('gross_area', d['area']):.2f} "
                   f"| {d['volume']:.2f} | {d['mass_t']:.2f} |")
    out += ["", "## Vertical load per load case (kN, negative = downwards)", "",
            "| Load case | Surface | Line | Point | Self weight | Total |", "|---|---:|---:|---:|---:|---:|"]
    for case, d in sorted(R["loads"].items()):
        sw = d.get("self_weight", 0.0)
        tot = d["surface"] + d["line"] + d["point"] + sw
        out.append(f"| {case} | {d['surface']:.1f} | {d['line']:.1f} | {d['point']:.1f} | {sw:.1f} | {tot:.1f} |")
    miss = R["self_weight_missing"]
    net_total = sum(d["area"] for d in R["by_thickness"].values())
    gross_total = sum(d.get("gross_area", d["area"]) for d in R["by_thickness"].values())
    out += ["", f"2D members: gross area {gross_total:.2f} m2 minus openings {gross_total - net_total:.2f} m2 "
            f"= net area {net_total:.2f} m2. Volume, mass, self weight and surface loads use the net area; "
            "the CSV lists the net area for 2D rows, and saf_check.py prints the same gross and net values.",
            "", f"Self weight of members with a known section area: {R['self_weight_kN']:.1f} kN"
            + (f"; not included (no area in the file, e.g. rolled profiles): {', '.join(sorted(miss))}." if miss else "."),
            "Beams and columns are measured centre line to centre line, so volumes at joints are counted twice (a few %).",
            f"Supports: {R['supports']}. After calculating in SCIA, the sum of vertical reactions per load case "
            "should equal minus the total above.", ""]
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Quantities and load totals of a SAF xlsx.")
    ap.add_argument("saf", type=Path)
    ap.add_argument("-o", "--out", type=Path, help="write the Markdown report here")
    ap.add_argument("--csv", type=Path, help="write the per-section and per-thickness quantities as CSV")
    a = ap.parse_args(argv)
    if not a.saf.is_file():
        print(f"ERROR file not found: {a.saf}")
        return 1
    R = report(a.saf)
    md = to_markdown(R)
    if a.out:
        a.out.write_text(md, encoding="utf-8")
        print(f"written {a.out}")
    else:
        print(md)
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["kind", "name", "material", "count", "length_m_or_area_m2", "volume_m3", "mass_t"])
            for sec, d in sorted(R["by_section"].items()):
                w.writerow(["1D", sec, d["material"], d["count"], round(d["length"], 3),
                            "" if d["volume"] is None else round(d["volume"], 3), "" if d["mass_t"] is None else round(d["mass_t"], 3)])
            for (typ, mat, t), d in sorted(R["by_thickness"].items()):
                w.writerow(["2D", f"{typ} {t * 1000:.0f} mm", mat, d["count"], round(d["area"], 3), round(d["volume"], 3), round(d["mass_t"], 3)])
        print(f"written {a.csv}")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows consoles: never crash on non-ASCII names
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(errors="replace")
    sys.exit(main())
