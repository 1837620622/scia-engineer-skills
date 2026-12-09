#!/usr/bin/env python3
"""frame_builder.py - build a SAF model of a grid-based building frame from one YAML file.

Covers the usual coursework / office / commercial frame: an orthogonal grid, storeys,
columns, beams along grid lines (with regions left out, e.g. an atrium), extra or
cantilever beams, slabs with openings, sloped roof plates, walls, supports, area loads
and load combinations. The output is a SAF 2.0.0 xlsx that SCIA Engineer opens with
File > Open from > SAF model (also Dlubal, SOFiSTiK, AxisVM, FEM-Design ...).

Usage
    python frame_builder.py params.yaml                  # -> <dir>/out/<name>_saf.xlsx
    python frame_builder.py params.yaml -o model.xlsx --preview
    python frame_builder.py --print-example > params.yaml
The full YAML format is in ../references/params-format.md, a commented example in
../assets/params.example.yaml.

Dependencies: openpyxl, PyYAML (matplotlib only for --preview).
"""
from __future__ import annotations

import argparse
import copy
import re
import string
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.exit("PyYAML is required: pip install pyyaml")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from saf_writer import SafError, SafModel, safe_filename  # noqa: E402
from saf_check import check, print_report  # noqa: E402

EXAMPLE = HERE.parent / "assets" / "params.example.yaml"


class ParamError(ValueError):
    """Invalid params.yaml content; the message names the key to fix."""


# ---------------------------------------------------------------- yaml loading
def deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_params(path: Path, _seen: Optional[set] = None) -> dict:
    """Load YAML; 'extends: ../base.yaml' merges this file over a base file (dicts merge, lists replace)."""
    path = path.resolve()
    _seen = _seen or set()
    if path in _seen:
        raise ParamError(f"circular extends at {path}")
    _seen.add(path)
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise ParamError(f"{path}: top level must be a mapping")
    parent = data.pop("extends", None)
    if parent:
        data = deep_merge(load_params((path.parent / parent), _seen), data)
    return data


# ----------------------------------------------------------------------- grid
def expand_labels(spec) -> List[str]:
    """['1','2'] | '1-9' | 'A-K' | {range: 'A-K', skip: ['I']}"""
    skip: List[str] = []
    if isinstance(spec, dict):
        skip = [str(s) for s in spec.get("skip", [])]
        spec = spec.get("range")
    if isinstance(spec, list):
        labels = [str(s) for s in spec]
    elif isinstance(spec, str) and re.fullmatch(r"\d+\s*-\s*\d+", spec):
        a, b = (int(x) for x in spec.split("-"))
        labels = [str(i) for i in range(a, b + 1)]
    elif isinstance(spec, str) and re.fullmatch(r"[A-Za-z]\s*-\s*[A-Za-z]", spec):
        a, b = (x.strip() for x in spec.split("-"))
        letters = string.ascii_uppercase if a.isupper() else string.ascii_lowercase
        labels = list(letters[letters.index(a): letters.index(b) + 1])
    else:
        raise ParamError(f"grid labels: cannot read {spec!r}; use a list, '1-9' or 'A-K'")
    return [l for l in labels if l not in skip]


class Grid:
    def __init__(self, g: dict):
        if not g or "x" not in g or "y" not in g:
            raise ParamError("grids needs both x and y")
        self.x = self._axis(g["x"], "x")
        self.y = self._axis(g["y"], "y")
        self.main_x = dict(self.x)
        self.main_y = dict(self.y)
        self.sep = str(g.get("separator", "/"))
        for name, off in (g.get("extra_x") or {}).items():
            self.x[str(name)] = float(off)
        for name, off in (g.get("extra_y") or {}).items():
            self.y[str(name)] = float(off)

    @staticmethod
    def _axis(a: dict, which: str) -> Dict[str, float]:
        labels = expand_labels(a.get("labels"))
        if "coords" in a:
            coords = [float(c) for c in a["coords"]]
            if len(coords) != len(labels):
                raise ParamError(f"grids.{which}: {len(labels)} labels but {len(coords)} coords")
        else:
            sp = [float(s) for s in (a.get("spacing") or [])]
            if not sp:
                raise ParamError(f"grids.{which}: give spacing or coords")
            n = len(labels) - 1
            if len(sp) == 1:
                sp = sp * n
            if len(sp) != n:
                raise ParamError(f"grids.{which}: {len(labels)} labels need {n} spacings (or one), got {len(sp)}")
            coords = [float(a.get("origin", 0))]
            for s in sp:
                coords.append(coords[-1] + s)
        return dict(zip(labels, coords))

    def coord(self, label, axis: str) -> float:
        table = self.x if axis == "x" else self.y
        key = str(label)
        if key in table:
            return table[key]
        try:
            return float(label)  # a plain number is a coordinate in mm
        except (TypeError, ValueError):
            raise ParamError(f"unknown {axis} grid line '{label}'") from None

    def point(self, spec) -> Tuple[float, float]:
        """'3/E' | [3, 'E'] | [12600, 9000] (mm) | {at: '3/E', dx: -2000, dy: 0}"""
        dx = dy = 0.0
        if isinstance(spec, dict):
            dx, dy = float(spec.get("dx", 0)), float(spec.get("dy", 0))
            spec = spec.get("at")
        if isinstance(spec, str) and self.sep in spec:
            # Prefer a split matching known axis labels so fractional labels like '1/2' work with separator '/'
            parts = spec.split(self.sep)
            matched = None
            for i in range(1, len(parts)):
                cand_a = self.sep.join(parts[:i])
                cand_b = self.sep.join(parts[i:])
                if cand_a in self.x and cand_b in self.y:
                    matched = (cand_a, cand_b)
                    break
            a, b = matched if matched else spec.split(self.sep, 1)
        elif isinstance(spec, (list, tuple)) and len(spec) >= 2:
            a, b = spec[0], spec[1]
        else:
            raise ParamError(f"cannot read point {spec!r}; use '3/E', [3, 'E'] or {{at: '3/E', dx: 1000}}")
        return self.coord(a, "x") + dx, self.coord(b, "y") + dy

    def region(self, r) -> Tuple[float, float, float, float]:
        """{x: [3, 5], y: [B, D]} -> xmin, xmax, ymin, ymax in mm (inclusive)."""
        if not isinstance(r, dict) or "x" not in r or "y" not in r:
            raise ParamError(f"region needs x: [from, to] and y: [from, to], got {r!r}")
        xs = [self.coord(v, "x") for v in r["x"]]
        ys = [self.coord(v, "y") for v in r["y"]]
        return min(xs), max(xs), min(ys), max(ys)


def inside(p: Tuple[float, float], reg, strict: bool = False, eps: float = 1.0) -> bool:
    x0, x1, y0, y1 = reg
    if strict:
        return x0 + eps < p[0] < x1 - eps and y0 + eps < p[1] < y1 - eps
    return x0 - eps <= p[0] <= x1 + eps and y0 - eps <= p[1] <= y1 + eps


# --------------------------------------------------------------------- builder
class FrameBuilder:
    def __init__(self, P: dict):
        self.P = P
        self.notes: List[str] = [str(t) for t in (P.get("todo") or [])]
        self.grid = Grid(P.get("grids"))
        self.levels: Dict[str, float] = {}
        for s in P.get("storeys") or []:
            self.levels[str(s["name"])] = float(s["level"])
        if len(self.levels) < 2:
            raise ParamError("storeys needs at least two entries (base and one level)")
        self.base = min(self.levels.values())
        d = P.get("defaults") or {}
        self.d = d
        self.m = SafModel(str(P.get("name", "model")), str(P.get("description", "")),
                          national_code=str(P.get("national_code", "EC-Standard-EN")),
                          saf_version=str(P.get("saf_version", "2.0.0")))
        self.col_points: Dict[float, set] = {}  # level -> {(x, y)} where a column starts or ends

    # unit helpers: params are in mm, SAF wants m
    def lvl(self, v) -> float:
        if isinstance(v, str):
            if v not in self.levels:
                raise ParamError(f"unknown storey '{v}' (known: {list(self.levels)})")
            return self.levels[v]
        return float(v)

    def P3(self, xy, z_mm) -> Tuple[float, float, float]:
        return (xy[0] / 1000.0, xy[1] / 1000.0, z_mm / 1000.0)

    def pt3(self, spec, default_level=None) -> Tuple[float, float, float]:
        """grid point plus a level: '3/E@L1', ['3', 'E', 'L1'], {at: '3/E', z: 'L1', dz: 500}."""
        z = default_level
        dz = 0.0
        if isinstance(spec, str) and "@" in spec:
            spec, z = spec.split("@", 1)
        elif isinstance(spec, (list, tuple)) and len(spec) == 3:
            z, spec = spec[2], [spec[0], spec[1]]
        elif isinstance(spec, dict) and ("z" in spec or "level" in spec):
            z = spec.get("z", spec.get("level"))
            dz = float(spec.get("dz", 0))
        if z is None:
            raise ParamError(f"point {spec!r} needs a level (use '3/E@L1')")
        return self.P3(self.grid.point(spec), self.lvl(z) + dz)

    def build(self) -> SafModel:
        P, m = self.P, self.m
        for mat in P.get("materials") or [{"name": "C30/37", "type": "Concrete"}]:
            m.add_material(str(mat["name"]), mat.get("type", "Concrete"), mat.get("quality"),
                           mat.get("unit_mass"), mat.get("E"), mat.get("G"), mat.get("poisson"), mat.get("thermal"))
        mats = list(m._names["StructuralMaterial"])
        for s in P.get("sections") or []:
            mat = str(s.get("material", mats[0]))
            if "profile" in s:
                m.add_manufactured_section(str(s["name"]), mat, str(s["profile"]), int(s.get("form_code", 1)),
                                           s.get("description_id"))
            elif s.get("shape", "rect") in ("rect", "Rectangle"):
                m.add_rect_section(str(s["name"]), mat, float(s["h"]), float(s["b"]))
            elif s.get("shape") in ("circle", "Circle"):
                m.add_circle_section(str(s["name"]), mat, float(s["d"]))
            else:
                m.add_parametric_section(str(s["name"]), mat, str(s["shape"]), [float(v) for v in s["params"]])
        for name, z in sorted(self.levels.items(), key=lambda kv: kv[1]):
            m.add_storey(name, z / 1000.0)
        self._columns()
        self._beams()
        self._extra_beams()
        self._slabs()
        self._plates("roofs", "Plate", "Roof")
        self._plates("walls", "Wall", "Wall")
        self._supports()
        self._loads()
        return m

    # ------------------------------------------------------------- members
    def _section(self, item: dict, key: str) -> str:
        s = item.get("section", self.d.get(key))
        if not s:
            raise ParamError(f"no section given and defaults.{key} is empty")
        return str(s)

    def _columns(self):
        for i, c in enumerate(self.P.get("columns") or [], start=1):
            sec = self._section(c, "column_section")
            z0, z1 = self.lvl(c.get("from", min(self.levels, key=self.levels.get))), self.lvl(c["to"])
            if z1 <= z0:
                raise ParamError(f"columns[{i}]: 'to' must be above 'from'")
            at = c.get("at", "all")
            if at == "all":
                pts = [(x, y) for x in self.grid.x.values() for y in self.grid.y.values()]
            elif at == "main":
                pts = [(x, y) for x in self.grid.main_x.values() for y in self.grid.main_y.values()]
            elif isinstance(at, dict) and "x" in at:
                reg = self.grid.region(at)
                xs = self.grid.main_x.values() if at.get("main_only") else self.grid.x.values()
                ys = self.grid.main_y.values() if at.get("main_only") else self.grid.y.values()
                pts = [(x, y) for x in xs for y in ys if inside((x, y), reg)]
            else:
                pts = [self.grid.point(p) for p in at]
            for ex in c.get("except") or []:
                if isinstance(ex, dict) and "x" in ex:
                    reg = self.grid.region(ex)
                    pts = [p for p in pts if not inside(p, reg)]
                else:
                    drop = self.grid.point(ex)
                    pts = [p for p in pts if abs(p[0] - drop[0]) > 1 or abs(p[1] - drop[1]) > 1]
            # split at every storey level in between so beams can connect
            stops = sorted({z0, z1} | {z for z in self.levels.values() if z0 < z < z1})
            for p in sorted(set(pts)):
                for za, zb in zip(stops, stops[1:]):
                    self.m.add_member(self.P3(p, za), self.P3(p, zb), sec, "Column", layer=c.get("layer", "Columns"))
                for z in stops:
                    self.col_points.setdefault(z, set()).add(p)

    def _beams(self):
        for i, b in enumerate(self.P.get("beams") or [], start=1):
            if b.get("rule", "grid") != "grid":
                raise ParamError(f"beams[{i}]: only rule: grid is built in; put single beams under extra_beams")
            z = self.lvl(b["level"])
            sec = self._section(b, "beam_section")
            nodes = set(self.col_points.get(z, set()))
            for p in b.get("also_at") or []:
                nodes.add(self.grid.point(p))
            within = self.grid.region(b["within"]) if b.get("within") else None
            excl = [self.grid.region(r) for r in (b.get("except") or [])]
            dirs = b.get("directions", ["x", "y"])
            segs = set()
            for axis in dirs:
                lines: Dict[float, List[float]] = {}
                for (x, y) in nodes:
                    if axis == "x":
                        lines.setdefault(y, []).append(x)
                    else:
                        lines.setdefault(x, []).append(y)
                for fixed, vals in lines.items():
                    vals = sorted(set(vals))
                    for a, c in zip(vals, vals[1:]):
                        p1, p2 = ((a, fixed), (c, fixed)) if axis == "x" else ((fixed, a), (fixed, c))
                        mid = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
                        if within and not (inside(p1, within) and inside(p2, within)):
                            continue
                        if any(inside(mid, r, strict=True) for r in excl):
                            continue
                        segs.add((p1, p2))
            for p1, p2 in sorted(segs):
                self.m.add_member(self.P3(p1, z), self.P3(p2, z), sec, "Beam", layer=b.get("layer", f"Beams {b['level']}"))

    def _extra_beams(self):
        for i, b in enumerate(self.P.get("extra_beams") or [], start=1):
            sec = self._section(b, "beam_section")
            lvl = b.get("level")
            p1, p2 = self.pt3(b["from"], lvl), self.pt3(b["to"], lvl)
            pts = [p1] + self._nodes_on_segment(p1, p2) + [p2] if b.get("split", True) else [p1, p2]
            hinge = b.get("hinged")
            if hinge not in (None, False, "Begin", "End", "Both", True):
                raise ParamError(f"extra_beams[{i}]: hinged must be Begin, End or Both")
            want_begin = hinge in ("Begin", "Both", True)
            want_end = hinge in ("End", "Both", True)
            last = len(pts) - 2
            for k, (a, c) in enumerate(zip(pts, pts[1:])):
                nm = b.get("name") if last == 0 else (f"{b['name']}_{k + 1}" if b.get("name") else None)
                name = self.m.add_member(a, c, sec, b.get("type", "Beam"), name=nm, layer=b.get("layer", "Extra beams"))
                hb, he = want_begin and k == 0, want_end and k == last
                if hb or he:
                    self.m.add_member_hinge(name, "Both" if hb and he else ("Begin" if hb else "End"))

    def _nodes_on_segment(self, a, b) -> List[Tuple[float, float, float]]:
        """Existing nodes strictly between a and b on the line a-b, ordered from a."""
        ab = tuple(b[k] - a[k] for k in range(3))
        L2 = sum(c * c for c in ab)
        found = []
        for q in self.m._node_xyz.values():
            aq = tuple(q[k] - a[k] for k in range(3))
            t = sum(aq[k] * ab[k] for k in range(3)) / L2 if L2 else 0
            if 1e-6 < t < 1 - 1e-6 and sum((aq[k] - t * ab[k]) ** 2 for k in range(3)) < 1e-6:
                found.append((t, q))
        return [q for _, q in sorted(found)]

    # ----------------------------------------------------------- 2D members
    def _outline(self, spec, z_mm=None) -> List[Tuple[float, float, float]]:
        if isinstance(spec, dict) and "x" in spec and "y" in spec and z_mm is not None:
            x0, x1, y0, y1 = self.grid.region(spec)
            return [self.P3(p, z_mm) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        if isinstance(spec, list):
            return [self.pt3(p, z_mm) for p in spec]
        raise ParamError(f"outline must be a region {{x: [..], y: [..]}} or a list of points, got {spec!r}")

    def _with_edge_nodes(self, poly: List[Tuple[float, float, float]]) -> List[Tuple[float, float, float]]:
        """Insert existing nodes that lie on the polygon edges, so slab edges share nodes with beams."""
        known = list(self.m._node_xyz.values())
        out = []
        for a, b in zip(poly, poly[1:] + poly[:1]):
            out.append(a)
            ab = tuple(b[k] - a[k] for k in range(3))
            L2 = sum(c * c for c in ab)
            on = []
            for q in known:
                aq = tuple(q[k] - a[k] for k in range(3))
                t = sum(aq[k] * ab[k] for k in range(3)) / L2 if L2 else 0
                if 1e-6 < t < 1 - 1e-6:
                    d2 = sum((aq[k] - t * ab[k]) ** 2 for k in range(3))
                    if d2 < 1e-6:
                        on.append((t, q))
            out.extend(q for _, q in sorted(on))
        return out

    def _slabs(self):
        mat_default = self.d.get("slab_material") or next(iter(self.m._names["StructuralMaterial"]))
        for i, s in enumerate(self.P.get("slabs") or [], start=1):
            z = self.lvl(s["level"])
            t = float(s.get("thickness", self.d.get("slab_thickness", 0)) or 0)
            if t <= 0:
                raise ParamError(f"slabs[{i}]: thickness missing (or defaults.slab_thickness)")
            outline = s.get("outline", "all")
            if outline == "all":
                outline = {"x": [min(self.grid.x, key=self.grid.x.get), max(self.grid.x, key=self.grid.x.get)],
                           "y": [min(self.grid.y, key=self.grid.y.get), max(self.grid.y, key=self.grid.y.get)]}
            elif outline == "main":
                outline = {"x": [min(self.grid.main_x, key=self.grid.main_x.get), max(self.grid.main_x, key=self.grid.main_x.get)],
                           "y": [min(self.grid.main_y, key=self.grid.main_y.get), max(self.grid.main_y, key=self.grid.main_y.get)]}
            poly = self._with_edge_nodes(self._outline(outline, z))
            name = self.m.add_surface(poly, str(s.get("material", mat_default)), t, "Plate", name=s.get("name"),
                                      layer=s.get("layer", f"Slabs {s['level']}"))
            s["_saf_name"] = name
            for o in s.get("openings") or []:
                self.m.add_opening(name, self._outline(o, z))

    def _plates(self, key: str, kind: str, layer: str):
        mat_default = self.d.get("slab_material") or next(iter(self.m._names["StructuralMaterial"]))
        for i, s in enumerate(self.P.get(key) or [], start=1):
            t = float(s.get("thickness", self.d.get("slab_thickness", 0)) or 0)
            if t <= 0:
                raise ParamError(f"{key}[{i}]: thickness missing")
            pts = self._outline(s["outline"], s.get("level"))
            name = self.m.add_surface(self._with_edge_nodes(pts), str(s.get("material", mat_default)), t, kind,
                                      name=s.get("name"), layer=s.get("layer", layer))
            s["_saf_name"] = name
            for o in s.get("openings") or []:
                self.m.add_opening(name, self._outline(o, s.get("level")))

    # --------------------------------------------------------------- supports
    def _supports(self):
        if "supports" in self.P:
            sp = self.P["supports"]
            if sp is None or sp is False or sp == [] or (isinstance(sp, str) and sp.strip().lower() in ("none", "off", "false", "")):
                return
            if not isinstance(sp, dict):
                raise ParamError(f"supports must be a mapping, 'none' or []; got {sp!r}")
            at = sp.get("at", "column_bases")
            if at is None or at is False or at == [] or (isinstance(at, str) and at.strip().lower() in ("none", "off", "false", "")):
                return
        else:
            sp = {"at": "column_bases", "type": self.d.get("support", "Fixed")}
        typ = sp.get("type") or self.d.get("support", "Fixed")
        if sp.get("at", "column_bases") == "column_bases":
            lowest = min(self.col_points) if self.col_points else self.base
            pts = [self.P3(p, lowest) for p in sorted(self.col_points.get(lowest, set()))]
        else:
            pts = [self.pt3(p, sp.get("level", self.base)) for p in sp["at"]]
        for p in pts:
            self.m.add_point_support(p, typ, dofs=sp.get("dofs"))
        for p in sp.get("extra", []) or []:
            self.m.add_point_support(self.pt3(p, self.base), typ, dofs=sp.get("dofs"))

    # ------------------------------------------------------------------ loads
    def _targets(self, on) -> List[str]:
        groups = {"slabs": self.P.get("slabs") or [], "roofs": self.P.get("roofs") or [], "walls": self.P.get("walls") or []}
        if on in ("all_slabs", "slabs"):
            return [s["_saf_name"] for s in groups["slabs"]]
        if on in ("roofs",):
            return [s["_saf_name"] for s in groups["roofs"]]
        if isinstance(on, dict) and "level" in on:
            return [s["_saf_name"] for s in groups["slabs"] if str(s["level"]) == str(on["level"])]
        if isinstance(on, list):
            names = {str(s.get("name")): s["_saf_name"] for g in groups.values() for s in g}
            miss = [n for n in on if str(n) not in names]
            if miss:
                raise ParamError(f"loads: unknown slab/roof names {miss} (give slabs a name: to target them)")
            return [names[str(n)] for n in on]
        raise ParamError(f"loads 'on' must be slabs, roofs, {{level: L1}} or a list of names, got {on!r}")

    @staticmethod
    def _as_list(v) -> list:
        if v is None:
            return []
        return list(v) if isinstance(v, list) else [v]

    def _beam_rows(self):
        for r in self.m.rows["StructuralCurveMember"]:
            if str(r["Type"]) == "Beam":
                yield r["Name"], self.m._node_xyz[r["Begin node"]], self.m._node_xyz[r["End node"]]

    def _beams_for(self, spec: dict, where: str) -> List[str]:
        """Beams for a line load: {value, level, beams: all|perimeter|interior} or {value, along: [[p1, p2], ...]}."""
        if not isinstance(spec, dict) or "value" not in spec:
            raise ParamError(f"{where} needs a value (kN/m)")
        if "along" in spec:
            segs = spec["along"]
            if segs and not isinstance(segs[0], (list, tuple)):
                segs = [segs]
            out = []
            for seg in segs:
                a, b = self.pt3(seg[0], spec.get("level")), self.pt3(seg[1], spec.get("level"))
                ab = [b[k] - a[k] for k in range(3)]
                L2 = sum(v * v for v in ab) or 1.0
                for name, p, q in self._beam_rows():
                    ok = True
                    for r in (p, q):
                        ar = [r[k] - a[k] for k in range(3)]
                        t = sum(ar[k] * ab[k] for k in range(3)) / L2
                        if not (-1e-6 <= t <= 1 + 1e-6) or sum((ar[k] - t * ab[k]) ** 2 for k in range(3)) > 1e-6:
                            ok = False
                            break
                    if ok:
                        out.append(name)
            if not out:
                raise ParamError(f"{where}: no beam lies on {segs!r}")
            return out
        if "level" not in spec:
            raise ParamError(f"{where} needs level (with beams: all|perimeter|interior) or along")
        z = self.lvl(spec["level"]) / 1000.0
        rows = [(n, p, q) for n, p, q in self._beam_rows() if abs(p[2] - z) < 1e-6 and abs(q[2] - z) < 1e-6]
        if not rows:
            raise ParamError(f"{where}: no beams at level {spec['level']}")
        mode = str(spec.get("beams", "all")).lower()
        if mode == "all":
            return [n for n, _, _ in rows]
        # the perimeter is the outline of the column grid at that level (cantilevers do not move it)
        cols = self.col_points.get(self.lvl(spec["level"])) or {(c * 1000, d * 1000) for _, p, q in rows for c, d in (p[:2], q[:2])}
        x0, x1 = min(c[0] for c in cols) / 1000.0, max(c[0] for c in cols) / 1000.0
        y0, y1 = min(c[1] for c in cols) / 1000.0, max(c[1] for c in cols) / 1000.0

        def on_edge(p, q):
            inside_box = all(x0 - 1e-6 <= r[0] <= x1 + 1e-6 and y0 - 1e-6 <= r[1] <= y1 + 1e-6 for r in (p, q))
            return inside_box and any(abs(p[k] - v) < 1e-6 and abs(q[k] - v) < 1e-6 for k, v in ((0, x0), (0, x1), (1, y0), (1, y1)))
        if mode == "perimeter":
            return [n for n, p, q in rows if on_edge(p, q)]
        if mode == "interior":
            return [n for n, p, q in rows if not on_edge(p, q)]
        raise ParamError(f"{where}: beams must be all, perimeter or interior")

    def _loads(self):
        L = self.P.get("loads")
        if not L:
            return
        m = self.m
        m.add_load_group("LG_G", "Permanent")
        perm, var = [], []
        if L.get("self_weight", True):
            m.add_load_case("SW", "LG_G", "Permanent", "Self weight", description="Self weight")
            perm.append("SW")
        vgroups: Dict[str, str] = {}
        for i, c in enumerate(L.get("cases") or [], start=1):
            name = str(c["name"])
            kind = str(c.get("type", "permanent")).lower()
            if kind == "permanent":
                m.add_load_case(name, "LG_G", "Permanent", "Others", description=c.get("description"))
                perm.append(name)
            elif kind == "variable":
                lt = str(c.get("load_type", "Domestic"))
                g = vgroups.get(lt) or m.add_load_group(f"LG_{len(vgroups) + 1}_{re.sub(r'[^A-Za-z0-9]', '', lt)}", "Variable",
                                                        c.get("relation", "Standard"), lt)
                vgroups[lt] = g
                m.add_load_case(name, g, "Variable", "Static", c.get("duration", "Short"), c.get("description"))
                var.append(name)
            else:
                raise ParamError(f"loads.cases[{i}].type must be permanent or variable")
            # YAML 1.1 reads a bare `on:` key as the boolean True; accept both spellings and `target`.
            on = c.get("on", c.get(True, c.get("target", "slabs")))
            if c.get("value") is not None:
                for s in self._targets(on):
                    m.add_surface_load(s, name, float(c["value"]))
            for ll in self._as_list(c.get("line")):
                for b in self._beams_for(ll, f"loads.cases[{i}].line"):
                    m.add_line_load(b, name, float(ll["value"]))
            for pl in self._as_list(c.get("point")):
                if "value" not in pl or "at" not in pl:
                    raise ParamError(f"loads.cases[{i}].point needs value and at")
                for p in self._as_list(pl["at"]):
                    m.add_node_load(self.pt3(p, pl.get("level")), name, float(pl["value"]))
            if c.get("value") is None and not c.get("line") and not c.get("point"):
                raise ParamError(f"loads.cases[{i}] ({name}) has no value, line or point load")
        mode = str(L.get("combinations", "en")).lower()
        cases = perm + var
        if mode == "en":
            m.add_combination("ULS", [(c, None) for c in cases], national_standard="EN-ULS (STR/GEO) Set B",
                              description="EN 1990 ULS, factors applied by SCIA")
            m.add_combination("SLS_char", [(c, None) for c in cases], national_standard="EN-SLS Characteristic",
                              description="EN 1990 SLS characteristic")
        elif mode == "linear":
            gG, gQ = float(L.get("gamma_G", 1.35)), float(L.get("gamma_Q", 1.5))
            m.add_combination("ULS", [(c, gG) for c in perm] + [(c, gQ) for c in var], "ULS", f"{gG}G + {gQ}Q")
            m.add_combination("SLS", [(c, 1.0) for c in cases], "SLS", "1.0G + 1.0Q")
        elif mode != "none":
            raise ParamError("loads.combinations must be en, linear or none")


def build_file(params_path: Path, out: Optional[Path] = None, preview: bool = False, quiet: bool = False,
               saf_version: Optional[str] = None) -> Tuple[Path, dict]:
    P = load_params(params_path)
    if saf_version:
        P["saf_version"] = saf_version
    fb = FrameBuilder(P)
    model = fb.build()
    if out is None:
        out = params_path.parent / "out" / f"{safe_filename(model.name)}_saf.xlsx"
    model.save(out)
    rep = check(out)
    rep["notes"] = fb.notes
    if not quiet:
        print_report(rep)
        for n in fb.notes:
            print(f"  TODO    {n}")
    if preview:
        try:
            from saf_preview import draw
            draw(out, out.with_name(out.stem + "_preview.png"))
        except SystemExit as e:  # matplotlib missing
            print(f"  preview skipped: {e}")
    return out, rep


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Build a SAF xlsx frame model from params.yaml.")
    ap.add_argument("params", nargs="?", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--preview", action="store_true", help="also write a PNG preview (needs matplotlib)")
    ap.add_argument("--print-example", action="store_true", help="print the example params.yaml")
    ap.add_argument("--saf-version", choices=["2.0.0", "1.0.5"],
                    help="2.0.0 (default) for SCIA Engineer 21.1 and later; 1.0.5 for SCIA 19.1 / 20 / 21.0")
    a = ap.parse_args(argv)
    if a.print_example:
        sys.stdout.write(EXAMPLE.read_text(encoding="utf-8"))
        return 0
    if not a.params:
        ap.print_help()
        return 2
    try:
        out, rep = build_file(a.params, a.out, a.preview, saf_version=a.saf_version)
    except (ParamError, SafError, KeyError) as e:
        print(f"ERROR {type(e).__name__}: {e}")
        return 1
    print(f"written {out}")
    return 1 if rep["errors"] else 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows consoles: never crash on non-ASCII names
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(errors="replace")
    sys.exit(main())
