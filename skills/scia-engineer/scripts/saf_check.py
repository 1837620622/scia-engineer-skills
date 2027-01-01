#!/usr/bin/env python3
"""saf_check.py - validate and summarise a SAF (Structural Analysis Format) xlsx file.

Works on any SAF file: one written by saf_writer.py, one exported from SCIA Engineer,
Dlubal, SOFiSTiK, Revit, or the SCIA AutoConverter. Nothing is changed.

Checks
  errors   (exit code 1): duplicate names, references to objects that do not exist
           (section -> material, member/surface -> node, opening -> 2D member, support -> node
           or member, load case -> load group, load -> member/2D member/load case,
           combination -> load case),
           zero-length members, edge count that does not match the node list, empty required cells
  warnings: nodes at the same position, unused nodes, members or surfaces not connected
           to any support, non-planar flat surfaces, unknown sheets
Summary: object counts, bounding box, storeys, member length per cross-section, slab area per thickness (gross
         polygon area before openings, and net area after subtracting StructuralSurfaceMemberOpening polygons).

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
    "StructuralSurfaceActionDistribution", "StructuralPointSupportDef", "StructuralPointSupportDeformation",
    "ResultInternalForce1D", "ResultInternalForce2DEdge",
}
REQUIRED = {
    "StructuralMaterial": ["Name", "Type", "Quality"],
    "StructuralCrossSection": ["Name", "Material", "Cross-section Type"],
    "StructuralPointConnection": ["Name", "Coordinate X [m]", "Coordinate Y [m]", "Coordinate Z [m]"],
    "StructuralCurveMember": ["Name", "Cross section", "Nodes", "Segments"],
    "StructuralSurfaceMember": ["Name", "Material", "Thickness [mm]", "Nodes", "Edges"],
    "StructuralSurfaceMemberOpening": ["Name", "2D Member", "Nodes", "Edges"],
    "StructuralPointSupport": ["Name"],   # Node or Member depends on 'Boundary condition', see check()
    "StructuralLoadGroup": ["Name", "Load group type"],
    "StructuralLoadCase": ["Name", "Action type", "Load group", "Load type"],
}
TOL = 0.001


def split(v) -> List[str]:
    return [s.strip() for s in str(v).split(";") if s.strip()] if v not in (None, "") else []


# Unit factors to SI base (m, N, Pa, kg, rad). Files exported in imperial units or with other
# metric prefixes are converted to the metric columns of SAF 2.0.0 the scripts work in.
_UNITS = {
    "m": ("L", 1.0), "mm": ("L", 1e-3), "cm": ("L", 1e-2), "ft": ("L", 0.3048), "in": ("L", 0.0254),
    "m2": ("A", 1.0), "mm2": ("A", 1e-6), "cm2": ("A", 1e-4), "ft2": ("A", 0.09290304), "in2": ("A", 6.4516e-4),
    "m4": ("I", 1.0), "mm4": ("I", 1e-12), "cm4": ("I", 1e-8), "in4": ("I", 4.162314e-7), "ft4": ("I", 8.630975e-3),
    "n": ("F", 1.0), "kn": ("F", 1e3), "mn": ("F", 1e6), "kip": ("F", 4448.2216), "lbf": ("F", 4.4482216),
    "kn/m": ("Q", 1e3), "n/m": ("Q", 1.0), "kip/ft": ("Q", 14593.903), "lbf/ft": ("Q", 14.593903), "kip/in": ("Q", 175126.84),
    "kn/m2": ("P", 1e3), "n/m2": ("P", 1.0), "kpa": ("P", 1e3), "mpa": ("P", 1e6), "gpa": ("P", 1e9),
    "n/mm2": ("P", 1e6), "ksf": ("P", 47880.26), "kip/ft2": ("P", 47880.26), "psf": ("P", 47.880259),
    "lbf/ft2": ("P", 47.880259), "ksi": ("P", 6894757.3), "psi": ("P", 6894.7573),
    "kg/m3": ("D", 1.0), "lb/ft3": ("D", 16.018463), "pcf": ("D", 16.018463),
    "knm": ("M", 1e3), "nm": ("M", 1.0), "kipft": ("M", 1355.8179), "kip.ft": ("M", 1355.8179), "kip*ft": ("M", 1355.8179),
    "deg": ("R", math.pi / 180), "rad": ("R", 1.0),
}
_HEADER_FILE = Path(__file__).resolve().parent.parent / "assets" / "saf-2.0.0-headers.json"


def _unit_key(u: str) -> str:
    return u.strip().lower().replace(" ", "").replace("^", "").replace("\u00b2", "2").replace("\u00b3", "3").replace("\u2074", "4")


def _split_header(h: str) -> Tuple[str, Optional[str]]:
    h = " ".join(str(h).split())
    if h.endswith("]") and "[" in h:
        i = h.rindex("[")
        return h[:i].strip(), h[i + 1:-1].strip()
    return h, None


def _metric_headers() -> Dict[str, Dict[str, str]]:
    """sheet -> {lower-case base name: official SAF 2.0.0 header}."""
    try:
        with _HEADER_FILE.open(encoding="utf-8") as fh:
            sheets = json.load(fh)["sheets"]
    except (OSError, ValueError, KeyError):
        return {}
    return {s: {_split_header(h)[0].lower(): h for h in hs} for s, hs in sheets.items()}


_METRIC = _metric_headers()


def to_float(v):
    """Number from a cell; accepts '3,5' and '3.5' text. Returns None when it is not a number."""
    if isinstance(v, bool) or v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).strip().replace(",", "."))
    except ValueError:
        return None


def _normalise(sheet: str, hdr: List[str]) -> List[Tuple[str, Optional[float]]]:
    """For each column: the header the scripts use, and a factor to convert its values (None = keep)."""
    ref = _METRIC.get(sheet, {})
    out: List[Tuple[str, Optional[float]]] = []
    for h in hdr:
        base, unit = _split_header(h)
        target = ref.get(base.lower())
        if target is None:
            out.append((" ".join(h.split()), None))
            continue
        _, tunit = _split_header(target)
        factor = None
        if unit and tunit and _unit_key(unit) != _unit_key(tunit):
            a, b = _UNITS.get(_unit_key(unit)), _UNITS.get(_unit_key(tunit))
            if a and b and a[0] == b[0]:
                factor = a[1] / b[1]
            else:  # unknown unit: keep the original header so nothing is silently misread
                out.append((" ".join(h.split()), None))
                continue
        out.append((target, factor))
    return out


NAME_COLS = {"Name", "Node", "Member", "2D Member", "Reference node", "Reference member", "Load case",
             "Load group", "Material", "Cross section", "Begin node", "End node", "Nodes"}


def read_sheets(path: Path) -> Dict[str, List[Dict[str, object]]]:
    """All sheets as lists of dicts, normalised to SAF 2.0.0 metric headers.

    Accepts SAF 1.0.5 to 2.2.0 files from any exporter: headers are matched without regard to case
    and spacing, imperial or other units (ft, in, kip, psf, ...) are converted to the metric columns,
    a curve member with only 'Begin node'/'End node' gets 'Nodes'/'Segments', and the SAF version
    'V1.0.5' style of old files is read as '1.0.5'.
    """
    wb = load_workbook(path, read_only=True, data_only=True)
    out: Dict[str, List[Dict[str, object]]] = {}
    for ws in wb.worksheets:
        title = ws.title.strip()
        rows = list(ws.iter_rows(values_only=True))
        if title in ("Project", "Model"):
            kv = []
            for r in rows:
                if r and r[0]:
                    v = r[1] if len(r) > 1 else None
                    if str(r[0]).strip().lower() == "saf version" and isinstance(v, str):
                        v = v.strip().lstrip("Vv").strip()
                    kv.append({"key": str(r[0]).strip(), "value": v})
            out[title] = kv
            continue
        if not rows:
            out[title] = []
            continue
        cols = _normalise(title, [str(h).strip() if h is not None else "" for h in rows[0]])
        recs = []
        for r in rows[1:]:
            if not r or not any(c not in (None, "") for c in r):
                continue
            d: Dict[str, object] = {}
            for (h, f), v in zip(cols, r):
                if f is not None:
                    x = to_float(v)
                    v = x * f if x is not None else v
                if h in d and v in (None, ""):
                    continue
                d[h] = v
            for k in NAME_COLS.intersection(d):  # names typed as numbers (1, 2.0) must match '1', '2' in Nodes
                if isinstance(d[k], (int, float)) and not isinstance(d[k], bool):
                    d[k] = str(int(d[k])) if float(d[k]).is_integer() else str(d[k])
            recs.append(d)
        if title == "StructuralCurveMember":
            for d in recs:
                if d.get("Nodes") in (None, "") and d.get("Begin node") and d.get("End node"):
                    ns = [str(d["Begin node"])] + split(d.get("Internal nodes")) + [str(d["End node"])]
                    d["Nodes"] = ";".join(ns)
                    if d.get("Segments") in (None, ""):
                        d["Segments"] = ";".join(["Line"] * (len(ns) - 1))
        out[title] = recs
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
            if sheet == "StructuralPointSupport":
                # SAF 2.2.0: 'On beam' supports sit on a member (Member + Position x); only 'In node' needs Node
                if str(r.get("Boundary condition") or "In node").strip() == "On beam":
                    if r.get("Member") in (None, ""):
                        err.append(f"{sheet} row {i}: required 'Member' is empty (Boundary condition = On beam)")
                elif r.get("Node") in (None, ""):
                    err.append(f"{sheet} row {i}: required 'Node' is empty")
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
            xyz[r["Name"]] = (float(to_float(r["Coordinate X [m]"])), float(to_float(r["Coordinate Y [m]"])),
                              float(to_float(r["Coordinate Z [m]"])))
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
    opening_area = defaultdict(float)
    surf_thickness = {}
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
                surf_thickness[nm] = str(r.get("Thickness [mm]"))
                for a, b in zip(ns, ns[1:] + ns[:1]):
                    adj[a].add(b)
                    adj[b].add(a)
            else:
                # SAF 2.2.0: an opening is its own object with its own area; it cuts a hole in its 2D member, so the
                # slab area after openings (net) is the member polygon minus the openings placed in it.
                host = surf_thickness.get(str(r.get("2D Member")))
                if host is not None:
                    opening_area[host] += nn / 2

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
    members_by_name = {row.get("Name"): row for row in S.get("StructuralCurveMember", [])}
    for r in S.get("StructuralPointSupport", []):
        if str(r.get("Boundary condition") or "In node").strip() == "On beam":
            mname = r.get("Member")
            if mname in (None, ""):
                continue  # reported above as an empty required cell
            if mname not in members_by_name:
                err.append(f"support {r.get('Name')}: member '{mname}' not found")
            else:
                supported.update(split(members_by_name[mname].get("Nodes")))
            continue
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

    model = {" ".join(str(d["key"]).split()).lower(): d["value"] for d in S.get("Model", [])}
    ver = str(model.get("saf version") or "").strip().lstrip("Vv")
    vt = tuple(int(x) for x in ver.split(".")[:3] if x.isdigit()) if ver else ()
    if not vt:
        warn.append("Model sheet has no 'SAF Version'; SCIA may refuse the file")
    elif vt > (2, 1, 0):
        warn.append(f"SAF {ver}: SCIA Engineer up to 26 imports SAF 1.0.5 to 2.1.0; export as 2.0.0 or 2.1.0 instead")
    elif vt < (2, 0, 0):
        warn.append(f"SAF {ver}: legacy format for SCIA 19.1 to 21.0; SCIA 21.1 and later also read it, "
                    "but angled loads and eccentricities need SAF 2.0.0")
    bbox = None
    if xyz:
        cs = list(zip(*xyz.values()))
        bbox = [[round(min(c), 3) for c in cs], [round(max(c), 3) for c in cs]]
    gross_area = {k: round(v, 2) for k, v in sorted(surf_area.items())}
    openings_by_thk = {k: round(opening_area.get(k, 0.0), 2) for k in gross_area}
    net_area = {k: round(surf_area[k] - opening_area.get(k, 0.0), 2) for k in gross_area}
    return {
        "file": str(path),
        "saf_version": (str(model.get("saf version")).strip().lstrip("Vv") if model.get("saf version") else None),
        "counts": {s: len(r) for s, r in S.items() if s not in ("Project", "Model") and r},
        "bounding_box_m": bbox,
        "storeys": [(r.get("Name"), r.get("Height level [m]")) for r in S.get("StructuralStorey", [])],
        "member_length_m_by_section": {str(k): round(v, 2) for k, v in sorted(seclen.items(), key=lambda kv: str(kv[0]))},
        "surface_area_m2_by_thickness_mm": gross_area,
        "surface_area_gross_m2_by_thickness_mm": gross_area,
        "surface_area_net_m2_by_thickness_mm": net_area,
        "openings_area_m2_by_thickness_mm": openings_by_thk,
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
    net_by_thk = rep.get("surface_area_net_m2_by_thickness_mm", {})
    open_by_thk = rep.get("openings_area_m2_by_thickness_mm", {})
    for k, v in rep["surface_area_m2_by_thickness_mm"].items():
        net = net_by_thk.get(k, v)
        opens = open_by_thk.get(k, 0.0)
        print(f"  2D members t={k} mm: {v} m2 gross, {net} m2 net (openings {opens} m2)")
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
