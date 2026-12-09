#!/usr/bin/env python3
"""Export the geometry of a SAF xlsx to a 3D DXF (AutoCAD R12 ASCII) for checking in any CAD program.

    python saf_to_dxf.py model_saf.xlsx                 # -> model_saf.dxf next to it
    python saf_to_dxf.py model_saf.xlsx -o check.dxf --mm

1D members become LINEs on a layer per cross-section, 2D members and openings closed 3D POLYLINEs on
layers PLATE_<thickness> / OPENING, supports POINTs on layer SUPPORTS, and member names TEXT on
layer LABELS (skip with --no-labels). Units are metres unless --mm. No dependencies beyond openpyxl.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from saf_check import read_sheets, split, to_float  # noqa: E402

Point = Tuple[float, float, float]


def _num(v) -> float:
    x = to_float(v)
    if x is None:
        raise ValueError(f"not a number: {v!r}")
    return x


def _layer(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_\-]", "_", str(s))[:31] or "0"


class Dxf:
    def __init__(self, scale: float, offset: Tuple[float, float] = (0.0, 0.0)):
        self.k = scale
        self.ox, self.oy = offset
        self.e: List[str] = []

    def _xyz(self, p: Point, base: int = 10) -> List[str]:
        return [str(base), f"{p[0] * self.k + self.ox:.6f}", str(base + 10), f"{p[1] * self.k + self.oy:.6f}", str(base + 20), f"{p[2] * self.k:.6f}"]

    def line(self, a: Point, b: Point, layer: str):
        self.e += ["0", "LINE", "8", _layer(layer)] + self._xyz(a, 10) + self._xyz(b, 11)

    def poly(self, pts: List[Point], layer: str):
        self.e += ["0", "POLYLINE", "8", _layer(layer), "66", "1", "10", "0", "20", "0", "30", "0", "70", "9"]
        for p in pts:
            self.e += ["0", "VERTEX", "8", _layer(layer)] + self._xyz(p) + ["70", "32"]
        self.e += ["0", "SEQEND", "8", _layer(layer)]

    def point(self, p: Point, layer: str):
        self.e += ["0", "POINT", "8", _layer(layer)] + self._xyz(p)

    def text(self, p: Point, s: str, h: float, layer: str):
        self.e += ["0", "TEXT", "8", _layer(layer)] + self._xyz(p) + ["40", f"{h * self.k:.4f}", "1", str(s)]

    def save(self, path: Path):
        body = ["0", "SECTION", "2", "ENTITIES"] + self.e + ["0", "ENDSEC", "0", "EOF"]
        path.write_text("\n".join(body) + "\n", encoding="ascii", errors="replace")


def export(saf: Path, out: Path, mm: bool = False, labels: bool = True, offset: Tuple[float, float] = (0.0, 0.0)) -> Path:
    S = read_sheets(saf)
    nodes = {str(r["Name"]): (_num(r["Coordinate X [m]"]), _num(r["Coordinate Y [m]"]), _num(r["Coordinate Z [m]"]))
             for r in S.get("StructuralPointConnection", [])}
    d = Dxf(1000.0 if mm else 1.0, offset=offset)
    for r in S.get("StructuralCurveMember", []):
        p = [nodes[n] for n in split(r.get("Nodes")) if n in nodes]
        for a, b in zip(p, p[1:]):
            d.line(a, b, f"SEC_{r.get('Cross section')}")
        if labels and len(p) >= 2:
            mid = tuple((p[0][i] + p[-1][i]) / 2 for i in range(3))
            d.text(mid, r["Name"], 0.15, "LABELS")
    for r in S.get("StructuralSurfaceMember", []):
        p = [nodes[n] for n in split(r.get("Nodes")) if n in nodes]
        if len(p) >= 3:
            d.poly(p, f"PLATE_{r.get('Thickness [mm]')}")
    for r in S.get("StructuralSurfaceMemberOpening", []):
        p = [nodes[n] for n in split(r.get("Nodes")) if n in nodes]
        if len(p) >= 3:
            d.poly(p, "OPENING")
    for r in S.get("StructuralPointSupport", []):
        if str(r.get("Node")) in nodes:
            d.point(nodes[str(r["Node"])], "SUPPORTS")
    d.save(out)
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Export SAF geometry to a 3D DXF.")
    ap.add_argument("saf", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--mm", action="store_true", help="write millimetres instead of metres")
    ap.add_argument("--offset", default="0,0", help="X,Y offset added after scaling (in output units) to align with a CAD plan")
    ap.add_argument("--no-labels", action="store_true")
    a = ap.parse_args(argv)
    if not a.saf.is_file():
        print(f"ERROR file not found: {a.saf}")
        return 1
    try:
        ox, oy = (float(v.strip()) for v in a.offset.split(",", 1))
    except ValueError:
        print(f"ERROR invalid --offset {a.offset!r} (expected X,Y)")
        return 2
    out = export(a.saf, a.out or a.saf.with_suffix(".dxf"), a.mm, not a.no_labels, offset=(ox, oy))
    print(f"written {out}")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows consoles: never crash on non-ASCII names
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(errors="replace")
    sys.exit(main())
