#!/usr/bin/env python3
"""saf_check.py - validate and summarise a SAF (Structural Analysis Format) xlsx file.

Works on any SAF file: one written by saf_writer.py, one exported from SCIA Engineer,
Dlubal, SOFiSTiK, Revit, or the SCIA AutoConverter. Nothing is changed.

Checks
  errors   (exit code 1): duplicate names, references to objects that do not exist
           (section -> material, member/surface -> node, opening -> 2D member, support -> node,
           load case -> load group, load -> member/2D member/load case, combination -> load case),
           zero-length members, edge count that does not match the node list, empty required cells
  warnings: nodes at the same position, unused nodes, members or surfaces not connected
           to any support, non-planar flat surfaces, unknown sheets
Summary: object counts, bounding box, storeys, member length per cross-section, slab area per thickness.

Usage
    python saf_check.py model.xlsx
    python saf_check.py model.xlsx --json report.json
    python saf_check.py a.xlsx b.xlsx c.xlsx          # several files, exit 1 if any has errors
Dependency: openpyxl.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    from openpyxl import load_workbook
except ImportError:  # pragma: no cover
    sys.exit("openpyxl is required: pip install openpyxl")

KNOWN = {
    "Project", "Model", "StructuralMaterial", "StructuralCrossSection", "CompositeShapeDef",
    "StructuralPointConnection", "StructuralCurveEdge", "StructuralCurveMember",
    "StructuralCurveMemberVarying", "StructuralCurveMemberRib", "StructuralSurfaceMember",
    "StructuralSurfaceMemberOpening", "StructuralSurfaceMemberRegion", "StructuralStorey",
    "StructuralProxyElement", "StructuralProxyElementVertices", "StructuralProxyElementFaces",
    "StructuralPointSupport", "StructuralSurfaceConnection", "StructuralCurveConnection",
    "StructuralEdgeConnection", "RelConnectsStructuralMember", "RelConnectsSurfaceEdge",
    "RelConnectsRigidCross", "RelConnectsRigidLink", "RelConnectsRigidMember", "StructuralLoadGroup",
    "StructuralLoadCase", "StructuralLoadCombination", "StructuralPointAction", "StructuralPointMoment",
    "StructuralCurveAction", "StructuralCurveMoment", "StructuralSurfaceAction",
    "StructuralSurfaceActionThermal", "StructuralCurveActionThermal", "StructuralPointActionFree",
    "StructuralCurveActionFree", "StructuralSurfaceActionFree", "StructuralSurfaceActionDistri",
    "StructuralSurfaceActionDistribution", "StructuralPointSupportDeformation",
    "ResultInternalForce1D", "ResultInternalForce2DEdge",
}
REQUIRED = {
    "StructuralMaterial": ["Name", "Type", "Quality"],
    "StructuralCrossSection": ["Name", "Material", "Cross-section Type"],
    "StructuralPointConnection": ["Name", "Coordinate X [m]", "Coordinate Y [m]", "Coordinate Z [m]"],
    "StructuralCurveMember": ["Name", "Cross section", "Nodes", "Segments"],
    "StructuralSurfaceMember": ["Name", "Material", "Thickness [mm]", "Nodes", "Edges"],
    "StructuralSurfaceMemberOpening": ["Name", "2D Member", "Nodes", "Edges"],
    "StructuralPointSupport": ["Name", "Node"],
    "StructuralLoadGroup": ["Name", "Load group type"],
    "StructuralLoadCase": ["Name", "Action type", "Load group", "Load type"],
}
TOL = 0.001


def split(v) -> List[str]:
    return [s.strip() for s in str(v).split(";") if s.strip()] if v not in (None, "") else []


def read_sheets(path: Path) -> Dict[str, List[Dict[str, object]]]:
    wb = load_workbook(path, read_only=True, data_only=True)
    out: Dict[str, List[Dict[str, object]]] = {}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        if ws.title in ("Project", "Model"):
            out[ws.title] = [{"key": r[0], "value": r[1] if len(r) > 1 else None} for r in rows if r and r[0]]
            continue
        if not rows:
            out[ws.title] = []
            continue
        hdr = [str(h).strip() if h is not None else "" for h in rows[0]]
        out[ws.title] = [dict(zip(hdr, r)) for r in rows[1:] if r and any(c not in (None, "") for c in r)]
    wb.close()
    return out


def check(path: Path) -> Dict[str, object]:
    S = read_sheets(path)
    err: List[str] = []
    warn: List[str] = []
    names: Dict[str, set] = {}
    for sheet, rows in S.items():
        if sheet not in KNOWN:
            warn.append(f"unknown sheet '{sheet}' (ignored by most importers)")
        if sheet in ("Project", "Model"):
            continue
        seen = set()
        for i, r in enumerate(rows, start=2):
            n = r.get("Name") or r.get("Structural proxy element")
            for col in REQUIRED.get(sheet, []):
                if r.get(col) in (None, ""):
                    err.append(f"{sheet} row {i}: required '{col}' is empty")
            if "Name" in r and n is not None:
                if n in seen:
                    err.append(f"{sheet}: duplicate name '{n}'")
                seen.add(n)
        names[sheet] = seen

    def has(sheet: str, n) -> bool:
        return n in names.get(sheet, set())

    xyz: Dict[str, Tuple[float, float, float]] = {}
    for r in S.get("StructuralPointConnection", []):
        try:
            xyz[r["Name"]] = (float(r["Coordinate X [m]"]), float(r["Coordinate Y [m]"]), float(r["Coordinate Z [m]"]))
        except (TypeError, ValueError, KeyError):
            err.append(f"node {r.get('Name')}: coordinates are not numbers")
    pos = defaultdict(list)
    for n, p in xyz.items():
        pos[tuple(round(c / TOL) for c in p)].append(n)
    for group in pos.values():
        if len(group) > 1:
            warn.append(f"nodes at the same position: {', '.join(map(str, group))}")

    for r in S.get("StructuralCrossSection", []):
        if r.get("Material") and not has("StructuralMaterial", r["Material"]):
            err.append(f"cross-section {r['Name']}: material '{r['Material']}' not found")

    used = set()
    adj = defaultdict(set)
    seclen = defaultdict(float)
    pairs: Dict[frozenset, object] = {}
    for r in S.get("StructuralCurveMember", []):
        nm = r.get("Name")
        if r.get("Cross section") and not has("StructuralCrossSection", r["Cross section"]):
            err.append(f"member {nm}: cross-section '{r['Cross section']}' not found")
        ns = split(r.get("Nodes"))
        segs = split(r.get("Segments"))
        miss = [n for n in ns if n not in xyz]
        if miss:
            err.append(f"member {nm}: nodes {miss} not found")
            continue
        if len(ns) < 2:
            err.append(f"member {nm}: needs at least 2 nodes")
            continue
        if segs and all(s == "Line" for s in segs) and len(segs) != len(ns) - 1:
            err.append(f"member {nm}: {len(ns)} nodes need {len(ns) - 1} Line segments, got {len(segs)}")
        L = sum(math.dist(xyz[a], xyz[b]) for a, b in zip(ns, ns[1:]))
        if L < TOL:
            err.append(f"member {nm}: zero length")
        seclen[r.get("Cross section")] += L
        key = frozenset((ns[0], ns[-1]))
        if key in pairs and len(ns) == 2:
            warn.append(f"members {pairs[key]} and {nm} join the same two nodes")
        pairs.setdefault(key, nm)
        used.update(ns)
        for a, b in zip(ns, ns[1:]):
            adj[a].add(b)
            adj[b].add(a)

    surf_area = defaultdict(float)
    for sheet in ("StructuralSurfaceMember", "StructuralSurfaceMemberOpening"):
        for r in S.get(sheet, []):
            nm = r.get("Name")
            if sheet == "StructuralSurfaceMember" and r.get("Material") and not has("StructuralMaterial", r["Material"]):
                err.append(f"2D member {nm}: material '{r['Material']}' not found")
            if sheet == "StructuralSurfaceMemberOpening" and not has("StructuralSurfaceMember", r.get("2D Member")):
                err.append(f"opening {nm}: 2D member '{r.get('2D Member')}' not found")
            ns = split(r.get("Nodes"))
            edges = split(r.get("Edges"))
            miss = [n for n in ns if n not in xyz]
            if miss:
                err.append(f"{sheet} {nm}: nodes {miss} not found")
                continue
            if len(ns) < 3:
                err.append(f"{sheet} {nm}: needs at least 3 nodes")
                continue
            if edges and all(e == "Line" for e in edges) and len(edges) != len(ns):
                err.append(f"{sheet} {nm}: {len(ns)} corner nodes need {len(ns)} Line edges, got {len(edges)}")
            pts = [xyz[n] for n in ns]
            nx = ny = nz = 0.0
            for i, p in enumerate(pts):
                q = pts[(i + 1) % len(pts)]
                nx += (p[1] - q[1]) * (p[2] + q[2])
                ny += (p[2] - q[2]) * (p[0] + q[0])
                nz += (p[0] - q[0]) * (p[1] + q[1])
            nn = math.sqrt(nx * nx + ny * ny + nz * nz)
            if nn < 1e-9:
                err.append(f"{sheet} {nm}: zero area")
                continue
            used.update(ns)
            if sheet == "StructuralSurfaceMember":
                if str(r.get("Shape") or "Flat") == "Flat" and all(e == "Line" for e in edges):
                    u = (nx / nn, ny / nn, nz / nn)
                    off = max(abs(sum((p[k] - pts[0][k]) * u[k] for k in range(3))) for p in pts)
                    if off > 0.005:
                        warn.append(f"2D member {nm}: not planar (max {off * 1000:.0f} mm off its plane)")
                surf_area[str(r.get("Thickness [mm]"))] += nn / 2
                for a, b in zip(ns, ns[1:] + ns[:1]):
                    adj[a].add(b)
                    adj[b].add(a)

    for sheet in ("StructuralSurfaceMemberRegion", "StructuralCurveEdge", "StructuralCurveMemberRib"):
        for r in S.get(sheet, []):
            ns = split(r.get("Nodes"))
            miss = [n for n in ns if n not in xyz]
            if miss:
                err.append(f"{sheet} {r.get('Name')}: nodes {miss} not found")
            used.update(n for n in ns if n in xyz)
    for r in S.get("StructuralSurfaceMemberOpening", []):
        host = next((row for row in S.get("StructuralSurfaceMember", []) if row.get("Name") == r.get("2D Member")), None)
        if host:
            hn = split(host.get("Nodes"))
            for n in split(r.get("Nodes")):
                if hn and n in xyz:
                    adj[n].add(hn[0])
                    adj[hn[0]].add(n)

    supported = set()
    for r in S.get("StructuralPointSupport", []):
        n = r.get("Node")
        if n and n not in xyz:
            err.append(f"support {r.get('Name')}: node '{n}' not found")
        elif n:
            supported.add(n)
    for r in S.get("StructuralCurveConnection", []) + S.get("RelConnectsStructuralMember", []):
        if r.get("Member") and not has("StructuralCurveMember", r["Member"]):
            err.append(f"{r.get('Name')}: member '{r['Member']}' not found")
    for r in S.get("StructuralEdgeConnection", []) + S.get("StructuralSurfaceConnection", []):
        s = r.get("2D Member")
        if s and not has("StructuralSurfaceMember", s):
            err.append(f"{r.get('Name')}: 2D member '{s}' not found")
        elif s:
            for row in S.get("StructuralSurfaceMember", []):
                if row.get("Name") == s:
                    supported.update(split(row.get("Nodes")))
    for r in S.get("StructuralCurveConnection", []):
        for row in S.get("StructuralCurveMember", []):
            if row.get("Name") == r.get("Member"):
                supported.update(split(row.get("Nodes")))

    if used:
        seen, stack = set(supported & used), list(supported & used)
        while stack:
            for b in adj[stack.pop()]:
                if b not in seen:
                    seen.add(b)
                    stack.append(b)
        floating = sorted(used - seen)
        if not supported:
            warn.append("no supports defined: the model cannot be calculated")
        elif floating:
            warn.append(f"{len(floating)} nodes are not connected to any support, e.g. {floating[:8]}")
    unused = sorted(set(xyz) - used - supported)
    if unused:
        warn.append(f"{len(unused)} nodes are not used by any member or 2D member, e.g. {unused[:8]}")

    for r in S.get("StructuralLoadCase", []):
        if r.get("Load group") and not has("StructuralLoadGroup", r["Load group"]):
            err.append(f"load case {r['Name']}: load group '{r['Load group']}' not found")
    ref_cols = {"Member": "StructuralCurveMember", "Reference member": "StructuralCurveMember",
                "2D Member": "StructuralSurfaceMember", "Reference node": "StructuralPointConnection",
                "Load case": "StructuralLoadCase"}
    for sheet in ("StructuralPointAction", "StructuralPointMoment", "StructuralCurveAction",
                  "StructuralCurveMoment", "StructuralSurfaceAction", "StructuralSurfaceActionThermal",
                  "StructuralCurveActionThermal", "StructuralPointActionFree", "StructuralCurveActionFree",
                  "StructuralSurfaceActionFree"):
        for r in S.get(sheet, []):
            for col, target in ref_cols.items():
                v = r.get(col)
                if v not in (None, "") and not (target == "StructuralPointConnection" and v in xyz) and not has(target, v):
                    err.append(f"{sheet} {r.get('Name')}: {col} '{v}' not found")
    for r in S.get("StructuralLoadCombination", []):
        for k, v in r.items():
            if k.startswith("Load Case name") and v not in (None, "") and not has("StructuralLoadCase", v):
                err.append(f"combination {r.get('Name')}: load case '{v}' not found")

    model = {d["key"]: d["value"] for d in S.get("Model", [])}
    bbox = None
    if xyz:
        cs = list(zip(*xyz.values()))
        bbox = [[round(min(c), 3) for c in cs], [round(max(c), 3) for c in cs]]
    return {
        "file": str(path),
        "saf_version": model.get("SAF Version"),
        "counts": {s: len(r) for s, r in S.items() if s not in ("Project", "Model") and r},
        "bounding_box_m": bbox,
        "storeys": [(r.get("Name"), r.get("Height level [m]")) for r in S.get("StructuralStorey", [])],
        "member_length_m_by_section": {str(k): round(v, 2) for k, v in sorted(seclen.items(), key=lambda kv: str(kv[0]))},
        "surface_area_m2_by_thickness_mm": {k: round(v, 2) for k, v in sorted(surf_area.items())},
        "errors": err,
        "warnings": warn,
    }


def print_report(rep: Dict[str, object]) -> None:
    print(f"== {rep['file']}  (SAF {rep['saf_version'] or '?'})")
    for k, v in rep["counts"].items():
        print(f"  {k:32s} {v}")
    if rep["bounding_box_m"]:
        print(f"  bounding box [m]: min {rep['bounding_box_m'][0]}  max {rep['bounding_box_m'][1]}")
    for n, z in rep["storeys"]:
        print(f"  storey {n}: {z} m")
    for k, v in rep["member_length_m_by_section"].items():
        print(f"  section {k}: {v} m")
    for k, v in rep["surface_area_m2_by_thickness_mm"].items():
        print(f"  2D members t={k} mm: {v} m2")
    for w in rep["warnings"]:
        print(f"  WARNING {w}")
    for e in rep["errors"]:
        print(f"  ERROR   {e}")
    print(f"  result: {len(rep['errors'])} errors, {len(rep['warnings'])} warnings")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Validate and summarise SAF xlsx files.")
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--json", type=Path, help="also write the report(s) as JSON")
    a = ap.parse_args(argv)
    reports = []
    for f in a.files:
        if not f.is_file():
            print(f"ERROR file not found: {f}")
            reports.append({"file": str(f), "errors": ["file not found"], "warnings": []})
            continue
        rep = check(f)
        print_report(rep)
        reports.append(rep)
    if a.json:
        a.json.write_text(json.dumps(reports if len(reports) > 1 else reports[0], indent=2, ensure_ascii=False), encoding="utf-8")
    return 1 if any(r["errors"] for r in reports) else 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows consoles: never crash on non-ASCII names
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(errors="replace")
    sys.exit(main())
