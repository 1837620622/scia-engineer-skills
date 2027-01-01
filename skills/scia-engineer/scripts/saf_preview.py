#!/usr/bin/env python3
"""saf_preview.py - draw a SAF xlsx model to PNG so it can be checked without SCIA Engineer.

Draws an isometric 3D view of all 1D members (columns, beams) and 2D members (slabs,
walls, roofs, openings) plus one plan view per storey level. Useful on macOS/Linux
where SCIA Engineer (Windows only) is not available, and for a quick visual diff
after a batch run.

Usage
    python saf_preview.py model.xlsx                 # writes model_preview.png next to it
    python saf_preview.py model.xlsx -o view.png --labels
    python saf_preview.py model.xlsx --4k            # 3840x2160 (16:9 4K UHD) delivery sheet
Dependencies: openpyxl, matplotlib.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import font_manager
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
except ImportError:  # pragma: no cover
    sys.exit("matplotlib is required: pip install matplotlib")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from saf_check import read_sheets, split, to_float  # noqa: E402

# Sans fonts with Chinese glyphs, most preferred first: Windows, macOS, Linux (Noto CJK, Source Han, WenQuanYi).
# A Linux install often registers only one regional Noto file (e.g. "Noto Sans CJK KR" from fonts-noto-cjk), so every
# region name is listed and each is resolved with matplotlib's font manager before it joins the fallback list.
CJK_FONT_CANDIDATES = (
    "Microsoft YaHei", "SimHei", "DengXian", "PingFang SC", "Hiragino Sans GB", "Heiti SC", "STHeiti",
    "Microsoft JhengHei", "Songti SC", "Arial Unicode MS",
    "Noto Sans CJK SC", "Noto Sans CJK TC", "Noto Sans CJK JP", "Noto Sans CJK KR",
    "Noto Sans SC", "Noto Sans TC", "Noto Sans JP", "Noto Sans KR",
    "Source Han Sans SC", "Source Han Sans CN", "Source Han Sans TC", "Source Han Sans",
    "Noto Serif CJK SC", "Noto Serif CJK TC", "Noto Serif CJK JP", "Noto Serif CJK KR",
    "Source Han Serif SC", "Source Han Serif CN", "Source Han Serif", "WenQuanYi Zen Hei", "WenQuanYi Micro Hei",
)


def detect_cjk_fonts(candidates: Tuple[str, ...] = CJK_FONT_CANDIDATES) -> List[str]:
    """Names from candidates that matplotlib can actually resolve, in the same order."""
    import logging
    logger = logging.getLogger("matplotlib.font_manager")
    level = logger.level
    logger.setLevel(logging.ERROR)  # a missing family raises ValueError; the log line is only noise
    try:
        found = []
        for name in candidates:
            try:
                font_manager.findfont(font_manager.FontProperties(family=name), fallback_to_default=False)
            except ValueError:
                continue
            found.append(name)
        return found
    finally:
        logger.setLevel(level)


def _configure_fonts() -> List[str]:
    fonts = detect_cjk_fonts()
    matplotlib.rcParams["font.sans-serif"] = fonts + ["DejaVu Sans"]
    matplotlib.rcParams["axes.unicode_minus"] = False
    return fonts


CJK_FONTS = _configure_fonts()

COLORS = {"Column": "#c0392b", "Beam": "#2c3e50"}


def _num(v) -> float:
    x = to_float(v)
    if x is None:
        raise ValueError(f"not a number: {v!r}")
    return x


def load(path: Path):
    S = read_sheets(path)
    xyz: Dict[str, Tuple[float, float, float]] = {
        r["Name"]: (_num(r["Coordinate X [m]"]), _num(r["Coordinate Y [m]"]), _num(r["Coordinate Z [m]"]))
        for r in S.get("StructuralPointConnection", [])
    }
    members = []
    for r in S.get("StructuralCurveMember", []):
        ns = [n for n in split(r.get("Nodes")) if n in xyz]
        if len(ns) >= 2:
            members.append((str(r.get("Type") or "General"), [xyz[n] for n in ns], r.get("Name")))
    surfaces = [([xyz[n] for n in split(r.get("Nodes")) if n in xyz], r.get("Name"))
                for r in S.get("StructuralSurfaceMember", [])]
    openings = [[xyz[n] for n in split(r.get("Nodes")) if n in xyz] for r in S.get("StructuralSurfaceMemberOpening", [])]
    supports = [xyz[r["Node"]] for r in S.get("StructuralPointSupport", []) if r.get("Node") in xyz]
    levels = sorted({round(float(to_float(r.get("Height level [m]")) or 0), 3) for r in S.get("StructuralStorey", [])})
    if not levels:
        levels = sorted({round(p[2], 3) for p in xyz.values()})
    return members, surfaces, openings, supports, levels


def _draw_3d(ax, path: Path, members, surfaces, openings, supports, labels: bool, uhd: bool) -> None:
    polys = [s for s, _ in surfaces if len(s) >= 3]
    if polys:
        ax.add_collection3d(Poly3DCollection(polys, facecolor="#3498db", alpha=0.18, edgecolor="#2980b9",
                                             linewidth=0.7 if uhd else 0.5))
    if openings:
        ax.add_collection3d(Poly3DCollection([o for o in openings if len(o) >= 3], facecolor="white", alpha=0.9,
                                             edgecolor="#e67e22", linewidth=1.0 if uhd else 0.8))
    for t, pts, name in members:
        xs, ys, zs = zip(*pts)
        ax.plot(xs, ys, zs, color=COLORS.get(t, "#7f8c8d"), linewidth=1.5 if uhd else 1.2)
        if labels:
            ax.text(sum(xs) / len(xs), sum(ys) / len(ys), sum(zs) / len(zs), str(name), fontsize=6 if uhd else 5)
    if supports:
        sx, sy, sz = zip(*supports)
        ax.scatter(sx, sy, sz, marker="^", color="#27ae60", s=20 if uhd else 12)
    allp = [p for _, pts, _ in members for p in pts] + [p for s in polys for p in s]
    if allp:
        xs, ys, zs = zip(*allp)
        span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs), 1.0)
        cx, cy, cz = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, (max(zs) + min(zs)) / 2
        ax.set_xlim(cx - span / 2, cx + span / 2)
        ax.set_ylim(cy - span / 2, cy + span / 2)
        ax.set_zlim(max(0.0, cz - span / 2) if min(zs) >= 0 else cz - span / 2, cz + span / 2)
    if not uhd:
        ax.set_title(f"{path.name}\n{len(members)} members, {len(polys)} 2D members, {len(supports)} supports", fontsize=9)
    else:
        ax.set_title("3D Isometric View", fontsize=11, pad=8)
    ax.set_xlabel("X [m]", fontsize=9 if uhd else 8)
    ax.set_ylabel("Y [m]", fontsize=9 if uhd else 8)
    ax.set_zlabel("Z [m]", fontsize=9 if uhd else 8)


def _draw_plan(a, z: float, members, surfaces, openings, uhd: bool) -> None:
    for s, _ in surfaces:
        if s and all(abs(p[2] - z) < 0.01 for p in s):
            xs, ys = zip(*[(p[0], p[1]) for p in s + [s[0]]])
            a.fill(xs, ys, color="#3498db", alpha=0.16)
            a.plot(xs, ys, color="#2980b9", linewidth=0.9 if uhd else 0.6)
    for o in openings:
        if o and all(abs(p[2] - z) < 0.01 for p in o):
            xs, ys = zip(*[(p[0], p[1]) for p in o + [o[0]]])
            a.fill(xs, ys, color="white")
            a.plot(xs, ys, color="#e67e22", linewidth=1.1 if uhd else 0.8)
    for t, pts, _ in members:
        if all(abs(p[2] - z) < 0.01 for p in pts):
            xs, ys = zip(*[(p[0], p[1]) for p in pts])
            a.plot(xs, ys, color=COLORS.get(t, "#7f8c8d"), linewidth=1.3 if uhd else 1.0)
        elif t == "Column" or abs(pts[0][0] - pts[-1][0]) + abs(pts[0][1] - pts[-1][1]) < 1e-6:
            top = max(pts, key=lambda p: p[2])
            bot = min(pts, key=lambda p: p[2])
            if bot[2] - 0.01 <= z <= top[2] + 0.01:
                a.plot([top[0]], [top[1]], "s", color=COLORS["Column"], markersize=4.2 if uhd else 3)
    a.set_aspect("equal", adjustable="datalim")
    a.set_title(f"Plan at z = {z:g} m", fontsize=10 if uhd else 9)
    a.grid(True, linewidth=0.35)
    a.set_xlabel("X [m]", fontsize=8.5 if uhd else 8)
    a.set_ylabel("Y [m]", fontsize=8.5 if uhd else 8)


def draw(path: Path, out: Path, labels: bool = False, dpi: int = 130, uhd: bool = False) -> Path:
    import math
    members, surfaces, openings, supports, levels = load(path)
    plan_levels = [z for z in levels if z > min(levels)] if len(levels) > 1 else levels
    show_levels = plan_levels or [0.0]
    if uhd:
        # 16:9 true 4K UHD (3840x2160 at 240 dpi): 3D view on the left, storey plans grid on the right
        fig = plt.figure(figsize=(16, 9), facecolor="white")
        n_plans = len(show_levels)
        pcols = 1 if n_plans <= 2 else 2
        prows = math.ceil(n_plans / pcols)
        gs = fig.add_gridspec(prows, 1 + pcols, width_ratios=[1.35] + [1.0] * pcols,
                              left=0.03, right=0.97, bottom=0.06, top=0.90, wspace=0.22, hspace=0.30)
        ax = fig.add_subplot(gs[:, 0], projection="3d")
        _draw_3d(ax, path, members, surfaces, openings, supports, labels, True)
        for idx, z in enumerate(show_levels):
            r, c = divmod(idx, pcols)
            a = fig.add_subplot(gs[r, 1 + c])
            _draw_plan(a, z, members, surfaces, openings, True)
        polys = [s for s, _ in surfaces if len(s) >= 3]
        fig.suptitle(
            f"{path.stem}   |   {len(members)} 1D members, {len(polys)} 2D members, {len(supports)} supports",
            fontsize=13, fontweight="bold", y=0.965,
        )
        fig.savefig(out, dpi=240)  # 16 x 9 in at 240 dpi is exactly 3840 x 2160
    else:
        ncols = 1 + max(1, len(show_levels))
        fig = plt.figure(figsize=(6 * ncols, 6))
        ax = fig.add_subplot(1, ncols, 1, projection="3d")
        _draw_3d(ax, path, members, surfaces, openings, supports, labels, False)
        for i, z in enumerate(show_levels, start=2):
            a = fig.add_subplot(1, ncols, i)
            _draw_plan(a, z, members, surfaces, openings, False)
        # tight_layout ignores 3D axis labels, so the Z label used to sit on top of the first plan
        fig.subplots_adjust(left=0.02, right=0.98, bottom=0.08, top=0.9, wspace=0.3)
        fig.savefig(out, dpi=dpi)
    plt.close(fig)
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Draw a SAF xlsx model to PNG.")
    ap.add_argument("file", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--labels", action="store_true", help="write member names")
    ap.add_argument("--dpi", type=int, default=130, help="output resolution in DPI (default 130)")
    ap.add_argument("--4k", dest="uhd", action="store_true", help="write a 3840x2160 (16:9 4K UHD) overview sheet")
    a = ap.parse_args(argv)
    if not a.file.is_file():
        print(f"file not found: {a.file}")
        return 1
    if a.dpi <= 0:
        print(f"ERROR --dpi must be positive, got {a.dpi}")
        return 2
    if a.uhd and a.dpi != 130:
        print("note: --4k always writes 3840x2160, --dpi is ignored")
    if a.labels and not CJK_FONTS:
        print("note: no Chinese-capable font found; labels with Chinese characters may render as boxes", file=sys.stderr)
    out = a.out or a.file.with_name(a.file.stem + "_preview.png")
    print(f"written {draw(a.file, out, a.labels, dpi=a.dpi, uhd=a.uhd)}")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows consoles: never crash on non-ASCII names
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(errors="replace")
    sys.exit(main())
