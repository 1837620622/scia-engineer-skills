#!/usr/bin/env python3
"""saf_writer.py - write Structural Analysis Format (SAF 2.0.0) xlsx files.

SAF is the open Excel-based exchange format managed by SCIA (https://www.saf.guide).
SCIA Engineer opens it with File > Open from > SAF model, and Dlubal, SOFiSTiK,
AxisVM, FEM-Design, RISA and others import it too.

Only dependency: openpyxl (pip install openpyxl). Python 3.9+.

Conventions (as in the SAF specification):
  * coordinates and lengths in metres (m)
  * cross-section dimensions and plate thicknesses in millimetres (mm)
  * forces in kN, line loads in kN/m, surface loads in kN/m2
  * global Z is vertical, gravity loads are negative Z

Column headers are read from ../assets/saf-2.0.0-headers.json, which was taken
from the header row of every sheet of the official SAF 2.0.0 example file, so the
writer never invents a column name.

Library use:
    from saf_writer import SafModel
    m = SafModel("Demo")
    m.add_material("C30/37", "Concrete", "C30/37")
    m.add_rect_section("R300x600", "C30/37", h_mm=600, b_mm=300)
    a = m.node(0, 0, 0); b = m.node(0, 0, 3.5)
    m.add_member(a, b, "R300x600", member_type="Column")
    m.add_point_support(a, "Fixed")
    m.save("demo_saf.xlsx")

Command line:
    python saf_writer.py --demo out.xlsx     # writes a small portal frame + slab
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple, Union

try:
    from openpyxl import Workbook
except ImportError:  # pragma: no cover
    sys.exit("openpyxl is required: pip install openpyxl")

SAF_VERSION = "2.0.0"
# Which file to write for which SCIA Engineer:
#   "2.0.0" (default)  SCIA Engineer 21.1 and every later release (22, 23, 24, 25, 26, 2027).
#                      SCIA reads SAF 1.0.5 to 2.1.0, so 2.0.0 sits in the middle of what every
#                      current SCIA (and Dlubal, SOFiSTiK, AxisVM, FEM-Design ...) imports.
#   "1.0.5" (legacy)   SCIA Engineer 19.1, 20.0 and 21.0, which predate SAF 2.0. Columns added after
#                      1.0.5 are left out (release notes on saf.guide). Best effort: not checked
#                      against a real 19.x/20.x install.
SUPPORTED_SAF_VERSIONS = ("2.0.0", "1.0.5")
_LEGACY_DROP = {  # columns that SAF 1.0.5 does not have
    "*": {"Vector (X;Y;Z) [kN]", "Vector 1(X;Y;Z) [kN/m]", "Vector 2(X;Y;Z) [kN/m]"},
    "StructuralCurveMember": {"Structural Y Eccentricity of Beg Node [mm]", "Structural Y Eccentricity of End Node [mm]",
                              "Structural Z Eccentricity of Beg Node [mm]", "Structural Z Eccentricity of End Node [mm]",
                              "Analysis Y Eccentricity of Beg Node [mm]", "Analysis Y Eccentricity of End Node [mm]",
                              "Analysis Z Eccentricity of Beg Node [mm]", "Analysis Z Eccentricity of End Node [mm]"},
    "StructuralSurfaceMember": {"Area [m2]", "Structural Z Eccentricity [mm]", "Analysis Z Eccentricity [mm]"},
    "StructuralSurfaceMemberOpening": {"Area [m2]", "Parent ID"},
    "StructuralCurveConnection": {"Parent ID"}, "RelConnectsStructuralMember": {"Parent ID"},
    "StructuralCurveAction": {"Parent ID"}, "StructuralSurfaceAction": {"Parent ID"},
}
_HERE = Path(__file__).resolve().parent
_HEADER_FILE = _HERE.parent / "assets" / "saf-2.0.0-headers.json"
_NS = uuid.UUID("6f1c2a52-6a8e-4a77-9a55-5af0c0de0001")  # namespace for stable ids

Point = Tuple[float, float, float]
NodeRef = Union[str, Sequence[float]]

# Sheets are written in this order (the order of the official example).
SHEET_ORDER = [
    "Project", "Model", "StructuralMaterial", "StructuralCrossSection",
    "StructuralPointConnection", "StructuralCurveMember", "StructuralSurfaceMember",
    "StructuralSurfaceMemberOpening", "StructuralStorey", "StructuralPointSupport",
    "StructuralCurveConnection", "RelConnectsStructuralMember", "StructuralLoadGroup",
    "StructuralLoadCase", "StructuralLoadCombination", "StructuralPointAction",
    "StructuralCurveAction", "StructuralSurfaceAction",
]

MATERIAL_TYPES = {"Concrete", "Steel", "Timber", "Aluminium", "Masonry", "Other"}
SUPPORT_PRESETS = {
    "Fixed": ("Rigid",) * 6,
    "Hinged": ("Rigid", "Rigid", "Rigid", "Free", "Free", "Free"),
    "Sliding": ("Free", "Free", "Rigid", "Free", "Free", "Free"),
}
COMBO_CATEGORIES = {
    "ULS": "ULS (Ultimate Limit State)",
    "SLS": "SLS (Serviceability Limit State)",
    "ALS": "ALS (Accidental Limit State)",
}


_WIN_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def safe_filename(name: object, fallback: str = "model") -> str:
    """A file or folder name that is valid on Windows, macOS and Linux and cannot leave its folder.

    Keeps letters of any script (Chinese names stay readable), digits, '_', '-', '.'; replaces the rest
    with '_'; strips leading/trailing dots and spaces ('..' and 'a.' are unsafe on Windows); avoids
    reserved device names such as CON or NUL; caps the length at 100 characters.
    """
    s = re.sub(r"[^\w.-]+", "_", str(name), flags=re.UNICODE).strip(" ._")[:100].rstrip(" .")
    if not s:
        s = fallback
    if s.split(".")[0].upper() in _WIN_RESERVED:
        s = "_" + s
    return s


class SafError(ValueError):
    """Raised for invalid model input, with a message that says what to fix."""


def load_headers(path: Path = _HEADER_FILE) -> Dict[str, List[str]]:
    if not path.is_file():
        raise SafError(f"header file not found: {path}. Keep assets/ next to scripts/.")
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)["sheets"]


def _sub(a: Point, b: Point) -> Point:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a: Point, b: Point) -> Point:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(a: Point) -> float:
    return math.sqrt(_dot(a, a))


def polygon_normal(pts: Sequence[Point]) -> Point:
    """Newell normal; its length is twice the polygon area."""
    nx = ny = nz = 0.0
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        nx += (p[1] - q[1]) * (p[2] + q[2])
        ny += (p[2] - q[2]) * (p[0] + q[0])
        nz += (p[0] - q[0]) * (p[1] + q[1])
    return (nx, ny, nz)


def polygon_area(pts: Sequence[Point]) -> float:
    return _norm(polygon_normal(pts)) / 2.0


class SafModel:
    """In-memory SAF model. Every add_* returns the object's name."""

    def __init__(self, name: str, description: str = "", national_code: str = "EC-Standard-EN",
                 tolerance: float = 0.001, source_application: str = "scia-engineer-skills",
                 node_prefix: str = "N", saf_version: str = SAF_VERSION):
        if str(saf_version) not in SUPPORTED_SAF_VERSIONS:
            raise SafError(f"saf_version must be one of {', '.join(SUPPORTED_SAF_VERSIONS)} (got {saf_version!r})")
        self.saf_version = str(saf_version)
        self.name = name
        self.description = description
        self.national_code = national_code
        self.tol = tolerance
        self.source_application = source_application
        self.node_prefix = node_prefix
        self.headers = load_headers()
        self.rows: Dict[str, List[Dict[str, object]]] = {s: [] for s in SHEET_ORDER}
        self._names: Dict[str, set] = {s: set() for s in SHEET_ORDER}
        self._node_index: Dict[Tuple[int, int, int], str] = {}
        self._node_xyz: Dict[str, Point] = {}
        self._counters: Dict[str, int] = {}
        self._combo_width = 2
        self._member_pairs: Dict[frozenset, str] = {}

    # ------------------------------------------------------------------ helpers
    def _next(self, prefix: str) -> str:
        """Next free automatic name; skips names the caller already chose (N3 given by hand, then auto)."""
        while True:
            self._counters[prefix] = self._counters.get(prefix, 0) + 1
            cand = f"{prefix}{self._counters[prefix]}"
            if not any(cand in names for names in self._names.values()):
                return cand

    def _id(self, sheet: str, name: str) -> str:
        return str(uuid.uuid5(_NS, f"{self.name}|{sheet}|{name}"))

    def _add(self, sheet: str, row: Dict[str, object]) -> str:
        name = str(row["Name"])
        if name in self._names[sheet]:
            raise SafError(f"duplicate name '{name}' in {sheet}")
        unknown = [k for k in row if k not in self.headers[sheet] and not k.startswith(("Load Factor", "Multiplier", "Load Case name"))]
        if unknown:
            raise SafError(f"{sheet}: unknown columns {unknown}")
        row.setdefault("Id", self._id(sheet, name))
        self._names[sheet].add(name)
        self.rows[sheet].append(row)
        return name

    def _require(self, sheet: str, name: str, what: str) -> None:
        if name not in self._names[sheet]:
            raise SafError(f"{what} '{name}' does not exist in {sheet}; add it first")

    def xyz(self, ref: NodeRef) -> Point:
        if isinstance(ref, str):
            if ref not in self._node_xyz:
                raise SafError(f"unknown node '{ref}'")
            return self._node_xyz[ref]
        if len(ref) != 3:
            raise SafError(f"a point needs 3 coordinates, got {ref!r}")
        return (float(ref[0]), float(ref[1]), float(ref[2]))

    def _node_name(self, ref: NodeRef) -> str:
        return ref if isinstance(ref, str) and ref in self._node_xyz else self.node(*self.xyz(ref))

    # ---------------------------------------------------------------- libraries
    def add_material(self, name: str, mat_type: str = "Concrete", quality: Optional[str] = None,
                     unit_mass: Optional[float] = None, e_mpa: Optional[float] = None,
                     g_mpa: Optional[float] = None, poisson: Optional[float] = None,
                     thermal: Optional[float] = None, subtype: Optional[str] = None) -> str:
        """Leave the numbers empty to let SCIA take them from its library by quality (C30/37, S235...)."""
        if mat_type not in MATERIAL_TYPES:
            raise SafError(f"material type must be one of {sorted(MATERIAL_TYPES)}")
        return self._add("StructuralMaterial", {
            "Name": name, "Type": mat_type, "Subtype": subtype, "Quality": quality or name,
            "Unit mass [kg/m3]": unit_mass, "E modulus [MPa]": e_mpa, "G modulus [MPa]": g_mpa,
            "Poisson coefficient": poisson, "Thermal expansion [1/K]": thermal,
        })

    def add_parametric_section(self, name: str, material: str, shape: str, params_mm: Sequence[float]) -> str:
        """shape and parameter order as in the SAF annex 'Supported shapes of parametric cross-section'
        (Rectangle: H; B, Circle: D, I section: H; Bh; Bs; ts; th; s ...)."""
        self._require("StructuralMaterial", material, "material")
        return self._add("StructuralCrossSection", {
            "Name": name, "Material": material, "Cross-section Type": "Parametric", "Shape": shape,
            "Parameters [mm]": ";".join(_fmt(p) for p in params_mm),
        })

    def add_rect_section(self, name: str, material: str, h_mm: float, b_mm: float) -> str:
        if h_mm <= 0 or b_mm <= 0:
            raise SafError("section height and width must be > 0 mm")
        return self.add_parametric_section(name, material, "Rectangle", [h_mm, b_mm])

    def add_circle_section(self, name: str, material: str, d_mm: float) -> str:
        return self.add_parametric_section(name, material, "Circle", [d_mm])

    def add_manufactured_section(self, name: str, material: str, profile: str, form_code: int,
                                 description_id: Optional[int] = None) -> str:
        """Rolled profile from the library, e.g. profile='HEB300', form_code=1 (I section).
        Form codes: SAF annex 'Formcodes'."""
        self._require("StructuralMaterial", material, "material")
        return self._add("StructuralCrossSection", {
            "Name": name, "Material": material, "Cross-section Type": "Manufactured",
            "Profile": profile, "Form code": form_code, "Description ID of the profile": description_id,
        })

    # ----------------------------------------------------------------- geometry
    def node(self, x: float, y: float, z: float, name: Optional[str] = None) -> str:
        """Return the node at (x, y, z) in metres, creating it if needed (merged within tolerance)."""
        key = (round(x / self.tol), round(y / self.tol), round(z / self.tol))
        if key in self._node_index:
            return self._node_index[key]
        name = name or self._next(self.node_prefix)
        self._add("StructuralPointConnection", {
            "Name": name, "Coordinate X [m]": _r(x), "Coordinate Y [m]": _r(y), "Coordinate Z [m]": _r(z),
        })
        self._node_index[key] = name
        self._node_xyz[name] = (float(x), float(y), float(z))
        return name

    def add_member(self, start: NodeRef, end: NodeRef, section: str, member_type: str = "General",
                   name: Optional[str] = None, layer: Optional[str] = None, rotation_deg: float = 0.0,
                   system_line: str = "Centre", behaviour: str = "Standard") -> str:
        """Straight 1D member. member_type: General, Beam, Column, ... (free text in SAF)."""
        self._require("StructuralCrossSection", section, "cross-section")
        n1, n2 = self._node_name(start), self._node_name(end)
        pair = frozenset((n1, n2))
        if pair in self._member_pairs:  # same two nodes already joined: keep the first member
            return self._member_pairs[pair]
        p1, p2 = self._node_xyz[n1], self._node_xyz[n2]
        axis = _sub(p2, p1)
        length = _norm(axis)
        if length < self.tol:
            raise SafError(f"member {name or ''} has zero length ({n1} -> {n2})")
        vertical = abs(axis[2]) / length > 0.999
        lcs, vec = ("Y by vector", (0.0, 1.0, 0.0)) if vertical else ("Z by vector", (0.0, 0.0, 1.0))
        name = name or self._next("B")
        self._member_pairs[pair] = name
        return self._add("StructuralCurveMember", {
            "Name": name, "Type": member_type, "Cross section": section, "Nodes": f"{n1};{n2}",
            "Segments": "Line", "Begin node": n1, "End node": n2, "Internal nodes": "",
            "Length [m]": _r(length), "Geometrical shape": "Line", "LCS": lcs,
            "LCS Rotation [deg]": rotation_deg, "Coordinate X [m]": vec[0], "Coordinate Y [m]": vec[1],
            "Coordinate Z [m]": vec[2], "System line": system_line,
            "Structural Y Eccentricity of Beg Node [mm]": 0, "Structural Y Eccentricity of End Node [mm]": 0,
            "Structural Z Eccentricity of Beg Node [mm]": 0, "Structural Z Eccentricity of End Node [mm]": 0,
            "Analysis Y Eccentricity of Beg Node [mm]": 0, "Analysis Y Eccentricity of End Node [mm]": 0,
            "Analysis Z Eccentricity of Beg Node [mm]": 0, "Analysis Z Eccentricity of End Node [mm]": 0,
            "Layer": layer or member_type, "Behaviour in analysis": behaviour,
        })

    def _polygon(self, pts_ref: Sequence[NodeRef], what: str) -> Tuple[List[str], List[Point]]:
        names = [self._node_name(p) for p in pts_ref]
        if len(names) >= 2 and names[0] == names[-1]:
            names = names[:-1]  # closing point repeated: drop it
        if len(names) < 3 or len(set(names)) != len(names):
            raise SafError(f"{what} needs at least 3 distinct corner points, got {names}")
        pts = [self._node_xyz[n] for n in names]
        nrm = polygon_normal(pts)
        area = _norm(nrm) / 2.0
        if area < self.tol ** 2:
            raise SafError(f"{what} has zero area (points are collinear)")
        unit = tuple(c / (2 * area) for c in nrm)
        for p in pts:
            if abs(_dot(_sub(p, pts[0]), unit)) > max(self.tol * 10, 0.005):
                raise SafError(f"{what} is not planar; split it into flat pieces")
        return names, pts

    def add_surface(self, corners: Sequence[NodeRef], material: str, thickness_mm: float,
                    surface_type: str = "Plate", name: Optional[str] = None, layer: Optional[str] = None,
                    behaviour: str = "Isotropic", system_plane: str = "Centre") -> str:
        """Flat 2D member bounded by straight edges. surface_type: Plate, Wall, Shell."""
        self._require("StructuralMaterial", material, "material")
        if thickness_mm <= 0:
            raise SafError("thickness must be > 0 mm")
        name = name or self._next("S")
        names, pts = self._polygon(corners, f"surface {name}")
        edge = _sub(pts[1], pts[0])
        ln = _norm(edge)
        return self._add("StructuralSurfaceMember", {
            "Name": name, "Type": surface_type, "Material": material, "Thickness type": "Constant",
            "Thickness [mm]": _fmt(thickness_mm), "System plane at": system_plane, "Nodes": ";".join(names),
            "Internal nodes": "", "Edges": ";".join(["Line"] * len(names)), "Area [m2]": _r(polygon_area(pts)),
            "Layer": layer or surface_type, "LCS Type": "X by vector",
            "Coordinate X [m]": _r(edge[0] / ln), "Coordinate Y [m]": _r(edge[1] / ln), "Coordinate Z [m]": _r(edge[2] / ln),
            "LCS Rotation [deg]": 0, "Structural Z Eccentricity [mm]": 0, "Analysis Z Eccentricity [mm]": 0,
            "Shape": "Flat", "Behavior in analysis": behaviour,
        })

    def add_opening(self, surface: str, corners: Sequence[NodeRef], name: Optional[str] = None) -> str:
        self._require("StructuralSurfaceMember", surface, "2D member")
        name = name or self._next("O")
        names, pts = self._polygon(corners, f"opening {name}")
        return self._add("StructuralSurfaceMemberOpening", {
            "Name": name, "2D Member": surface, "Nodes": ";".join(names),
            "Edges": ";".join(["Line"] * len(names)), "Area [m2]": _r(polygon_area(pts)),
        })

    def add_storey(self, name: str, level_m: float) -> str:
        return self._add("StructuralStorey", {"Name": name, "Height level [m]": _r(level_m)})

    # ----------------------------------------------------------------- supports
    def add_point_support(self, node: NodeRef, support_type: str = "Fixed", name: Optional[str] = None,
                          dofs: Optional[Sequence[str]] = None) -> str:
        """support_type Fixed, Hinged, Sliding, or Custom with dofs = 6 x 'Rigid'/'Free'."""
        n = self._node_name(node)
        if support_type == "Custom":
            if not dofs or len(dofs) != 6 or any(d not in ("Rigid", "Free") for d in dofs):
                raise SafError("Custom support needs dofs = 6 values of 'Rigid' or 'Free' (ux uy uz fix fiy fiz)")
            vals = tuple(dofs)
        elif support_type in SUPPORT_PRESETS:
            vals = SUPPORT_PRESETS[support_type]
        else:
            raise SafError(f"support type must be one of {list(SUPPORT_PRESETS)} or Custom")
        row = {"Name": name or self._next("Sn"), "Type": support_type, "Node": n}
        row.update(dict(zip(("ux", "uy", "uz", "fix", "fiy", "fiz"), vals)))
        return self._add("StructuralPointSupport", row)

    def add_member_hinge(self, member: str, position: str = "Both", name: Optional[str] = None) -> str:
        """Pinned member end(s): fiy and fiz released. position: Begin, End, Both."""
        self._require("StructuralCurveMember", member, "member")
        if position not in ("Begin", "End", "Both"):
            raise SafError("hinge position must be Begin, End or Both")
        return self._add("RelConnectsStructuralMember", {
            "Name": name or self._next("H"), "Member": member, "Position": position,
            "ux": "Rigid", "uy": "Rigid", "uz": "Rigid", "fix": "Rigid", "fiy": "Free", "fiz": "Free",
        })

    # -------------------------------------------------------------------- loads
    def add_load_group(self, name: str, group_type: str = "Permanent", relation: str = "Standard",
                       load_type: Optional[str] = None) -> str:
        """group_type: Permanent, Variable, Accidental, Seismic... load_type for Variable groups:
        Domestic, Offices, Shopping, Snow, Wind, ... (SCIA's EN categories)."""
        if group_type == "Variable" and not load_type:
            raise SafError("a Variable load group needs load_type, e.g. 'Domestic' or 'Snow'")
        return self._add("StructuralLoadGroup", {
            "Name": name, "Load group type": group_type, "Relation": relation, "Load type": load_type,
        })

    def add_load_case(self, name: str, group: str, action_type: str = "Permanent",
                      load_type: str = "Others", duration: Optional[str] = None,
                      description: Optional[str] = None) -> str:
        """load_type: 'Self weight' for the self-weight case, 'Others' for other permanent loads,
        'Static' for variable loads. duration (variable only): Long, Medium, Short, Instantaneous."""
        self._require("StructuralLoadGroup", group, "load group")
        if action_type == "Variable" and not duration:
            duration = "Short"
        return self._add("StructuralLoadCase", {
            "Name": name, "Description": description, "Action type": action_type, "Load group": group,
            "Load type": load_type, "Duration": duration,
        })

    def add_combination(self, name: str, factors: Sequence[Tuple[str, Optional[float]]], category: str = "ULS",
                        description: Optional[str] = None, national_standard: Optional[str] = None) -> str:
        """factors = [(load_case, factor), ...].
        category ULS / SLS / ALS: a linear combination with your own factors (1.35, 1.5 ...).
        national_standard='EN-ULS (STR/GEO) Set B' (or 'EN-SLS Characteristic', ...): category becomes
        'According national standard', the factor may be None and SCIA applies the code factors itself."""
        if national_standard:
            category = "According national standard"
        cat = COMBO_CATEGORIES.get(category, category)
        if cat != "According national standard" and any(f is None for _, f in factors):
            raise SafError(f"combination {name}: a {cat} combination needs a factor for every load case")
        row: Dict[str, object] = {"Name": name, "Description": description, "Category": cat,
                                  "National standard": national_standard}
        for i, (lc, f) in enumerate(factors, start=1):
            self._require("StructuralLoadCase", lc, "load case")
            row[f"Load Factor {i}"] = f
            row[f"Multiplier {i}"] = 1
            row[f"Load Case name {i}"] = lc
        self._combo_width = max(self._combo_width, len(factors))
        return self._add("StructuralLoadCombination", row)

    def add_surface_load(self, surface: str, load_case: str, value_kn_m2: float, direction: str = "Z",
                         name: Optional[str] = None, coordinate_system: str = "Global",
                         location: str = "Length") -> str:
        """Uniform pressure on a whole 2D member. Gravity is negative: value_kn_m2=-3.0."""
        self._require("StructuralSurfaceMember", surface, "2D member")
        self._require("StructuralLoadCase", load_case, "load case")
        return self._add("StructuralSurfaceAction", {
            "Name": name or self._next("SF"), "Direction": direction, "Type": "Standard",
            "Force action": "On 2D member", "Value [kN/m2]": value_kn_m2, "2D Member": surface,
            "Load case": load_case, "Coordinate system": coordinate_system, "Location": location,
        })

    def add_line_load(self, member: str, load_case: str, value_kn_m: float, direction: str = "Z",
                      name: Optional[str] = None, coordinate_system: str = "Global",
                      value2_kn_m: Optional[float] = None) -> str:
        """Uniform (or trapezoidal when value2 is given) load over the full member length."""
        self._require("StructuralCurveMember", member, "member")
        self._require("StructuralLoadCase", load_case, "load case")
        return self._add("StructuralCurveAction", {
            "Name": name or self._next("LF"), "Type": "Standard", "Force action": "On beam",
            "Distribution": "Uniform" if value2_kn_m is None else "Trapez", "Direction": direction,
            "Value 1 [kN/m]": value_kn_m, "Value 2 [kN/m]": value2_kn_m, "Member": member,
            "Load case": load_case, "Coordinate system": coordinate_system, "Location": "Length",
            "Coordinate definition": "Relative", "Origin": "From start", "Extent": "Full",
            "Start point [m]": 0, "End point [m]": 1, "Eccentricity ey [mm]": 0, "Eccentricity ez [mm]": 0,
        })

    def add_node_load(self, node: NodeRef, load_case: str, value_kn: float, direction: str = "Z",
                      name: Optional[str] = None) -> str:
        self._require("StructuralLoadCase", load_case, "load case")
        return self._add("StructuralPointAction", {
            "Name": name or self._next("F"), "Type": "Standard", "Direction": direction,
            "Force action": "In node", "Reference node": self._node_name(node), "Value [kN]": value_kn,
            "Load case": load_case, "Coordinate system": "Global",
        })

    # --------------------------------------------------------------------- save
    def summary(self) -> Dict[str, int]:
        return {s: len(r) for s, r in self.rows.items() if r and s not in ("Project", "Model")}

    def save(self, path: Union[str, Path]) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        wb = Workbook()
        wb.remove(wb.active)
        now = datetime.now().replace(microsecond=0)
        legacy = self.saf_version != "2.0.0"
        kv = {
            "Project": [("Name", self.name), ("Description", self.description), ("Created", now),
                        ("Last update", now), ("Id", self._id("Project", self.name))],
            "Model": [("Name", self.name), ("Description", self.description), ("Created", now),
                      ("Last update", now), ("Source type", "Software"),
                      ("Source application", self.source_application), ("SAF Version", "V" + self.saf_version if legacy else self.saf_version),
                      ("Global coordinate system", "Z vertical"), ("LCS of cross-section", "ZYX"),
                      ("System of units", "Metric"), ("National code", self.national_code),
                      ("Id", self._id("Model", self.name))],
        }
        if legacy:  # 1.0.5 has no National code, and no Id on Project/Model (added in 1.0.8)
            kv = {k: [(a, b) for a, b in v if a not in ("National code", "Id")] for k, v in kv.items()}
        for sheet in SHEET_ORDER:
            if sheet in kv:
                ws = wb.create_sheet(sheet)
                for k, v in kv[sheet]:
                    _append(ws, [k, v])
                continue
            rows = self.rows[sheet]
            if not rows:
                continue
            headers = list(self.headers[sheet])
            if sheet == "StructuralLoadCombination":
                base = [h for h in headers if not h.startswith(("Load Factor", "Multiplier", "Load Case name")) and h != "Id"]
                headers = base + [f"{p} {i}" for i in range(1, self._combo_width + 1)
                                  for p in ("Load Factor", "Multiplier", "Load Case name")] + ["Id"]
            if legacy:
                drop = _LEGACY_DROP["*"] | _LEGACY_DROP.get(sheet, set())
                headers = [h for h in headers if h not in drop]
            ws = wb.create_sheet(sheet)
            ws.append(headers)
            for r in rows:
                _append(ws, [r.get(h) for h in headers])
        wb.save(path)
        return path


def _append(ws, values: List[object]) -> None:
    """Append a row; text that starts with '=' stays text (no formula injection from names or YAML)."""
    ws.append(values)
    for cell in ws[ws.max_row]:
        if isinstance(cell.value, str) and cell.value.startswith("="):
            cell.data_type = "s"


def _r(v: float) -> float:
    return round(float(v), 6)


def _fmt(v: float) -> str:
    v = float(v)
    return str(int(v)) if v.is_integer() else f"{v:g}"


def demo(path: str) -> Path:
    """Two-bay portal frame with a slab, self weight, a live load and one ULS combination."""
    m = SafModel("Demo portal frame", "Generated by saf_writer.py --demo")
    m.add_material("C30/37", "Concrete", "C30/37")
    m.add_rect_section("COL400", "C30/37", 400, 400)
    m.add_rect_section("BM300x600", "C30/37", 600, 300)
    m.add_storey("Ground", 0.0)
    m.add_storey("Level 1", 3.6)
    xs, ys, h = (0.0, 6.0, 12.0), (0.0, 6.0), 3.6
    for x in xs:
        for y in ys:
            m.add_point_support(m.node(x, y, 0), "Fixed")
            m.add_member((x, y, 0), (x, y, h), "COL400", "Column")
    for y in ys:
        for x1, x2 in zip(xs, xs[1:]):
            m.add_member((x1, y, h), (x2, y, h), "BM300x600", "Beam")
    for x in xs:
        m.add_member((x, 0, h), (x, 6, h), "BM300x600", "Beam")
    s = m.add_surface([(0, 0, h), (12, 0, h), (12, 6, h), (0, 6, h)], "C30/37", 200)
    m.add_opening(s, [(1, 1, h), (2.5, 1, h), (2.5, 2.5, h), (1, 2.5, h)])
    m.add_load_group("LG1", "Permanent")
    m.add_load_group("LG2", "Variable", load_type="Domestic")
    m.add_load_case("LC1", "LG1", "Permanent", "Self weight", description="Self weight")
    m.add_load_case("LC2", "LG2", "Variable", "Static", "Short", description="Imposed 2.0 kN/m2")
    m.add_surface_load(s, "LC2", -2.0)
    m.add_combination("CO1", [("LC1", 1.35), ("LC2", 1.5)], "ULS", "1.35G + 1.5Q")
    return m.save(path)


def main(argv: Optional[Iterable[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--demo", metavar="OUT.xlsx", help="write a small demo model")
    a = ap.parse_args(list(argv) if argv is not None else None)
    if not a.demo:
        ap.print_help()
        return 0
    out = demo(a.demo)
    print(f"written {out}")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows consoles: never crash on non-ASCII names
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(errors="replace")
    sys.exit(main())
