#!/usr/bin/env python3
"""saf_preview.py - draw a SAF xlsx model to PNG so it can be checked without SCIA Engineer.

Draws an isometric 3D view of all 1D members (columns, beams) and 2D members (slabs, walls, roofs,
openings) plus one plan view per storey level. Plans and elevations are drawn to true geometry at an
equal scale in both axes, and every view of a model uses the same colour per member type (colour-blind
safe palette, line style and hatch so they also tell apart in black and white).

Usage
    python saf_preview.py model.xlsx                 # writes model_preview.png next to it
    python saf_preview.py model.xlsx -o view.png --labels
    python saf_preview.py model.xlsx --4k            # 3840x2160 (16:9 4K UHD) delivery sheet
    python saf_preview.py model.xlsx --view plan     # storey plans only, fixed scale
    python saf_preview.py model.xlsx --view elevation   # X-Z and Y-Z elevations, same fixed scale
    python saf_preview.py model.xlsx --view iso      # isometric 3D view only
Dependencies: openpyxl, matplotlib.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import font_manager
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d import proj3d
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

# Bundled font shipped with the skills (one copy in skills/scia-engineer/assets/fonts; the scia-frame-model copy
# looks in the sibling skill). It has Latin glyphs too, so Chinese and Latin share one font and baseline on every
# machine, including ones with no Chinese system font.
BUNDLED_FONT_RELATIVE = Path("assets") / "fonts" / "SourceHanSansSC-Regular.otf"
BUNDLED_FONT_SHA256 = "f1d8611151880c6c336aabeac4640ef434fa13cbfbf1ffe82d0a71b2a5637256"
BUNDLED_FONT_FAMILY = "Source Han Sans SC"


def bundled_font_path() -> Optional[Path]:
    """Path of the bundled Source Han Sans SC font, or None when it is not present."""
    here = Path(__file__).resolve().parents[1]
    for candidate in (here / BUNDLED_FONT_RELATIVE, here.parent / "scia-engineer" / BUNDLED_FONT_RELATIVE):
        if candidate.is_file():
            return candidate
    return None


def register_bundled_font() -> Optional[str]:
    """Register the bundled font with matplotlib's font manager once; return its family name or None."""
    path = bundled_font_path()
    if path is None:
        return None
    try:
        resolved = path.resolve()
        known = {Path(entry.fname).resolve() for entry in font_manager.fontManager.ttflist}
        if resolved not in known:
            font_manager.fontManager.addfont(str(path))
        for entry in font_manager.fontManager.ttflist:
            try:
                if Path(entry.fname).resolve() == resolved:
                    return entry.name
            except OSError:
                continue
    except (OSError, RuntimeError, ValueError):
        return None
    return BUNDLED_FONT_FAMILY


BUNDLED_FONT = bundled_font_path()
BUNDLED_FAMILY = register_bundled_font()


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
    detected = detect_cjk_fonts()
    if BUNDLED_FAMILY:
        fonts = [BUNDLED_FAMILY] + [name for name in detected if name != BUNDLED_FAMILY]
    else:
        fonts = detected
    matplotlib.rcParams["font.sans-serif"] = fonts + ["DejaVu Sans"]
    matplotlib.rcParams["axes.unicode_minus"] = False
    return fonts


CJK_FONTS = _configure_fonts()

_CHARMAP_CACHE: Dict[str, frozenset] = {}


def _resolved_font_charmaps():
    """Character sets of the fonts matplotlib resolves for the current font.sans-serif chain."""
    import logging

    from matplotlib.ft2font import FT2Font

    logger = logging.getLogger("matplotlib.font_manager")
    level = logger.level
    logger.setLevel(logging.ERROR)  # an unresolved family only means it is skipped here
    charmaps = []
    try:
        families = matplotlib.rcParams.get("font.sans-serif") or []
        if isinstance(families, str):
            families = [families]
        for family in families:
            name = str(family)
            if name in _CHARMAP_CACHE:
                charmaps.append((name, _CHARMAP_CACHE[name]))
                continue
            try:
                path = font_manager.findfont(font_manager.FontProperties(family=name), fallback_to_default=False)
                charmap = frozenset(FT2Font(path).get_charmap())
            except (ValueError, OSError, RuntimeError):
                continue
            _CHARMAP_CACHE[name] = charmap
            charmaps.append((name, charmap))
    finally:
        logger.setLevel(level)
    return charmaps


def drawn_text(fig) -> List[str]:
    """Every visible text matplotlib draws on fig: titles, axis labels, tick labels, legend entries and labels."""
    from matplotlib.text import Text

    fig.canvas.draw()
    values = []
    for artist in fig.findobj(Text):
        if not artist.get_visible():
            continue
        value = artist.get_text()
        if value:
            values.append(str(value))
    return values


def warn_missing_glyphs(fig, where: str = "预览") -> List[str]:
    """Check every drawn character against the resolved font chain; list missing ones on stderr."""
    charmaps = _resolved_font_charmaps()
    missing_set = set()
    for text in drawn_text(fig):
        for char in text:
            if char.isspace() or ord(char) < 0x20 or ord(char) == 0x7F:
                continue
            if not any(ord(char) in charmap for _, charmap in charmaps):
                missing_set.add(char)
    missing = sorted(missing_set)
    if not missing:
        return []
    shown = "".join(missing[:30])
    tail = f"…（共 {len(missing)} 个）" if len(missing) > 30 else ""
    prefix = f"{where}: " if where else ""
    print(
        f"{prefix}字体缺少以下字形，这些字符无法渲染: {shown}{tail}；请检查文本，或安装覆盖这些字符的中文字体",
        file=sys.stderr,
    )
    return missing

# Fixed colour-blind safe palette (Okabe-Ito), one colour per member type, so the same model always gets the same
# colours. In black and white the types still tell apart: columns are solid, beams dashed, slabs hatched ///, openings
# hatched xxx, supports black triangles.
COLORS = {"Column": "#D55E00", "Beam": "#0072B2"}
LINESTYLES = {"Column": "-", "Beam": "--"}
OTHER_COLOR = "#7f8c8d"
SURFACE_FILL = "#56B4E9"
SURFACE_EDGE = "#0072B2"
SURFACE_HATCH = "///"
OPENING_FILL = "#FFFFFF"
OPENING_EDGE = "#E69F00"
OPENING_HATCH = "xxx"
SUPPORT_COLOR = "#000000"
SUPPORT_MARKER = "^"

UHD_DPI = 240  # 16 x 9 in at 240 dpi is exactly 3840 x 2160
UHD_LABEL_PX = 27  # member label height in pixels on the 3840 px wide 4K sheet
VIEWS = ("sheet", "iso", "plan", "elevation")
SINGLE_VIEW_SPAN_IN = 9.0  # longest model dimension maps to this many inches in the single 2D views (same scale
# for plan and elevation)
PLAN_MARGIN = 0.06  # data margin around geometry, as a fraction of the model's longest side


def uhd_label_fontsize(dpi: float = UHD_DPI, width_px: int = 3840) -> float:
    """Member label size (pt) that scales with the canvas: UHD_LABEL_PX pixels on a 3840 px wide sheet, converted to
    points at its raster dpi. At 3840 x 2160 @ 240 dpi this is 8.1 pt (27 px) instead of the fixed 6 pt (20 px), which
    was hard to read on the 4K delivery sheet in a rendered sample; the default preview keeps 5 pt."""
    return round(max(1.0, UHD_LABEL_PX * width_px / 3840.0) * 72.0 / dpi, 1)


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


def _extent(members, surfaces, openings, supports):
    """(x0, x1, y0, y1, z0, z1) over every drawn point, or None for an empty model."""
    pts = [p for _, pts, _ in members for p in pts] + [p for s, _ in surfaces for p in s]
    pts += [p for o in openings for p in o] + list(supports)
    if not pts:
        return None
    xs, ys, zs = zip(*pts)
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


def _padded(a0: float, a1: float, b0: float, b1: float, frac: float = PLAN_MARGIN):
    """Tight bounds around two axes with the same absolute margin, so nothing is clipped and scale stays equal."""
    span = max(a1 - a0, b1 - b0, 1.0)
    m = frac * span
    return a0 - m, a1 + m, b0 - m, b1 + m


def _label_box(text, renderer):
    """Display bounding box of a label; 3D text is projected the way Text3D draws it (its own get_window_extent
    restores the data position after drawing and is not usable)."""
    if not hasattr(text, "get_position_3d"):
        box = text.get_window_extent(renderer)
        return box.x0, box.y0, box.x1, box.y1
    x, y, z = text.get_position_3d()
    px, py, _ = proj3d.proj_transform(x, y, z, text.axes.get_proj())
    dx, dy = text.get_transform().transform((px, py))
    width, height, descent = renderer.get_text_width_height_descent(text.get_text(), text.get_fontproperties(), False)
    return (dx, dy - descent, dx + width, dy - descent + height)


def _declutter_labels(fig, texts, pad_px: float = 2.0) -> List[str]:
    """Hide member labels that would overlap an earlier label or leave the canvas; returns the hidden names.

    Order follows the model file, so repeated exports keep the same labels and the same colours.
    """
    if not texts:
        return []
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    canvas = fig.bbox
    placed, dropped = [], []
    for text in texts:
        x0, y0, x1, y1 = _label_box(text, renderer)
        inside = x0 >= canvas.x0 + 1 and y0 >= canvas.y0 + 1 and x1 <= canvas.x1 - 1 and y1 <= canvas.y1 - 1
        clash = any(not (x1 + pad_px < a0 or x0 - pad_px > a1 or y1 + pad_px < b0 or y0 - pad_px > b1)
                    for a0, b0, a1, b1 in placed)
        if not inside or clash:
            text.set_visible(False)
            dropped.append(text.get_text())
        else:
            placed.append((x0, y0, x1, y1))
    return dropped


def _surface_style(a, xs, ys, uhd: bool, opening: bool = False) -> None:
    if opening:
        a.fill(xs, ys, facecolor=OPENING_FILL, hatch=OPENING_HATCH, edgecolor=OPENING_EDGE,
               linewidth=1.1 if uhd else 0.8, zorder=3)
        a.plot(xs, ys, color=OPENING_EDGE, linewidth=1.1 if uhd else 0.8, zorder=4)
    else:
        a.fill(xs, ys, facecolor=SURFACE_FILL, alpha=0.22, hatch=SURFACE_HATCH, edgecolor=SURFACE_EDGE,
               linewidth=0.9 if uhd else 0.6, zorder=1)
        a.plot(xs, ys, color=SURFACE_EDGE, linewidth=0.9 if uhd else 0.6, zorder=2)


def _draw_3d(ax, path: Path, members, surfaces, openings, supports, labels: bool, uhd: bool,
             label_size: Optional[float] = None, extent=None, texts: Optional[list] = None) -> None:
    polys = [s for s, _ in surfaces if len(s) >= 3]
    if polys:
        ax.add_collection3d(Poly3DCollection(polys, facecolor=SURFACE_FILL, alpha=0.22, edgecolor=SURFACE_EDGE,
                                             linewidth=0.7 if uhd else 0.5, hatch=SURFACE_HATCH))
    if openings:
        ax.add_collection3d(Poly3DCollection([o for o in openings if len(o) >= 3], facecolor=OPENING_FILL, alpha=0.95,
                                             edgecolor=OPENING_EDGE, linewidth=1.0 if uhd else 0.8,
                                             hatch=OPENING_HATCH))
    for t, pts, name in members:
        xs, ys, zs = zip(*pts)
        ax.plot(xs, ys, zs, color=COLORS.get(t, OTHER_COLOR), linestyle=LINESTYLES.get(t, "-"),
                linewidth=1.5 if uhd else 1.2)
        if labels:
            size = label_size if label_size is not None else (6 if uhd else 5)
            artist = ax.text(sum(xs) / len(xs), sum(ys) / len(ys), sum(zs) / len(zs), str(name), fontsize=size,
                             clip_on=False)
            if texts is not None:
                texts.append(artist)
    if supports:
        sx, sy, sz = zip(*supports)
        ax.scatter(sx, sy, sz, marker=SUPPORT_MARKER, color=SUPPORT_COLOR, s=20 if uhd else 12)
    if extent:
        x0, x1, y0, y1, z0, z1 = extent
        span = max(x1 - x0, y1 - y0, z1 - z0, 1.0)
        m = 0.05 * span
        ax.set_xlim(x0 - m, x1 + m)
        ax.set_ylim(y0 - m, y1 + m)
        ax.set_zlim(z0 - m, z1 + m)
        # orthographic projection with a box proportional to the model extents: true proportions, not stretched
        ax.set_proj_type("ortho")
        ax.set_box_aspect((max(x1 - x0 + 2 * m, 1e-6), max(y1 - y0 + 2 * m, 1e-6),
                           max(z1 - z0 + 2 * m, 0.04 * span)))
    ax.view_init(elev=30, azim=-60)
    if not uhd:
        ax.set_title(f"{path.name}\n{len(members)} members, {len(polys)} 2D members, {len(supports)} supports", fontsize=9)
    else:
        ax.set_title("3D Isometric View", fontsize=11, pad=8)
    ax.set_xlabel("X [m]", fontsize=9 if uhd else 8)
    ax.set_ylabel("Y [m]", fontsize=9 if uhd else 8)
    ax.set_zlabel("Z [m]", fontsize=9 if uhd else 8)


def _draw_plan(a, z: float, members, surfaces, openings, uhd: bool, extent2d=None) -> None:
    for s, _ in surfaces:
        if s and all(abs(p[2] - z) < 0.01 for p in s):
            xs, ys = zip(*[(p[0], p[1]) for p in s + [s[0]]])
            _surface_style(a, xs, ys, uhd)
    for o in openings:
        if o and all(abs(p[2] - z) < 0.01 for p in o):
            xs, ys = zip(*[(p[0], p[1]) for p in o + [o[0]]])
            _surface_style(a, xs, ys, uhd, opening=True)
    for t, pts, _ in members:
        if all(abs(p[2] - z) < 0.01 for p in pts):
            xs, ys = zip(*[(p[0], p[1]) for p in pts])
            a.plot(xs, ys, color=COLORS.get(t, OTHER_COLOR), linestyle=LINESTYLES.get(t, "-"),
                   linewidth=1.3 if uhd else 1.0, zorder=5)
        elif t == "Column" or abs(pts[0][0] - pts[-1][0]) + abs(pts[0][1] - pts[-1][1]) < 1e-6:
            top = max(pts, key=lambda p: p[2])
            bot = min(pts, key=lambda p: p[2])
            if bot[2] - 0.01 <= z <= top[2] + 0.01:
                a.plot([top[0]], [top[1]], "s", color=COLORS["Column"], markersize=4.2 if uhd else 3, zorder=6)
    if extent2d:
        a.set_xlim(extent2d[0], extent2d[1])
        a.set_ylim(extent2d[2], extent2d[3])
    # equal scale on both axes; "box" shrinks the axes to the data aspect instead of padding the limits with blank space
    a.set_aspect("equal", adjustable="box")
    a.set_title(f"Plan at z = {z:g} m", fontsize=10 if uhd else 9, pad=4)
    a.grid(True, linewidth=0.35)
    a.set_xlabel("X [m]", fontsize=8.5 if uhd else 8)
    a.set_ylabel("Y [m]", fontsize=8.5 if uhd else 8)


def _draw_elevation(a, proj: str, members, surfaces, openings, supports, labels: bool, uhd: bool,
                    extent2d=None, label_size: Optional[float] = None, texts: Optional[list] = None) -> None:
    """Orthographic elevation: proj "xz" looks along Y (horizontal = X), "yz" looks along X (horizontal = Y)."""
    def uv(p):
        return (p[0], p[2]) if proj == "xz" else (p[1], p[2])

    for s, _ in surfaces:
        if len(s) >= 3:
            q = [uv(p) for p in s]
            xs, ys = zip(*(q + [q[0]]))
            _surface_style(a, xs, ys, uhd)
    for o in openings:
        if len(o) >= 3:
            q = [uv(p) for p in o]
            xs, ys = zip(*(q + [q[0]]))
            _surface_style(a, xs, ys, uhd, opening=True)
    for t, pts, name in members:
        q = [uv(p) for p in pts]
        xs, ys = zip(*q)
        a.plot(xs, ys, color=COLORS.get(t, OTHER_COLOR), linestyle=LINESTYLES.get(t, "-"),
               linewidth=1.3 if uhd else 1.0, zorder=5)
        if labels:
            size = label_size if label_size is not None else (6 if uhd else 5)
            artist = a.text(sum(xs) / len(xs), sum(ys) / len(ys), str(name), fontsize=size, ha="center", va="bottom",
                            clip_on=False, zorder=7)
            if texts is not None:
                texts.append(artist)
    if supports:
        sx, sy = zip(*[uv(p) for p in supports])
        a.scatter(sx, sy, marker=SUPPORT_MARKER, color=SUPPORT_COLOR, s=20 if uhd else 12, zorder=6)
    if extent2d:
        a.set_xlim(extent2d[0], extent2d[1])
        a.set_ylim(extent2d[2], extent2d[3])
    a.set_aspect("equal", adjustable="box")
    a.grid(True, linewidth=0.35)
    horiz = "X" if proj == "xz" else "Y"
    a.set_title(f"Elevation {horiz}-Z (looking along {'Y' if proj == 'xz' else 'X'})", fontsize=10 if uhd else 9, pad=4)
    a.set_xlabel(f"{horiz} [m]", fontsize=8.5 if uhd else 8)
    a.set_ylabel("Z [m]", fontsize=8.5 if uhd else 8)


def _add_inches_axes(fig, fig_w: float, fig_h: float, left: float, bottom: float, width: float, height: float,
                     projection: Optional[str] = None):
    """Axes whose box on the page is exactly left/bottom/width/height inches, so 1 m maps to the same length."""
    return fig.add_axes([left / fig_w, bottom / fig_h, width / fig_w, height / fig_h], projection=projection)


def _place_plan_grid(fig, fig_w: float, fig_h: float, region, show_levels, members, surfaces, openings, uhd: bool,
                     bounds2d, cell_inches: Optional[Tuple[float, float]] = None, valign: str = "center",
                     pcols: Optional[int] = None) -> None:
    """Place storey plans inside region (left, bottom, width, height in inches).

    With cell_inches the axes are exactly that size (fixed scale per view); otherwise the largest cells with the
    plan's data aspect that fit the region are used and the grid is laid out from the left, leaving no oversized
    blank cells. pcols columns by default: all plans in one row on the default sheet, at most 2 on the 4K sheet.
    """
    left, bottom, width, height = region
    gap_x, gap_y = (0.6, 0.85) if uhd else (0.5, 0.8)
    bu0, bu1, bv0, bv1 = bounds2d
    aspect = (bu1 - bu0) / max(bv1 - bv0, 1e-9)
    n = len(show_levels)
    if pcols is None:
        if cell_inches is not None:
            pcols = 1 if n == 1 else 2
        elif uhd:
            pcols = 1 if n <= 2 else 2
        else:
            pcols = n
    prows = math.ceil(n / pcols)
    if cell_inches is not None:
        cell_w, cell_h = cell_inches
    else:
        cell_w = min((width - (pcols - 1) * gap_x) / pcols, ((height - (prows - 1) * gap_y) / prows) * aspect)
        cell_h = cell_w / aspect
    total_w = pcols * cell_w + (pcols - 1) * gap_x
    total_h = prows * cell_h + (prows - 1) * gap_y
    x0 = left + max(0.0, (width - total_w) / 2)
    if valign == "top":
        y0 = bottom + height - total_h
    else:
        y0 = bottom + max(0.0, (height - total_h) / 2)
    for idx, z in enumerate(show_levels):
        r, c = divmod(idx, pcols)
        a = _add_inches_axes(fig, fig_w, fig_h, x0 + c * (cell_w + gap_x), y0 + (prows - 1 - r) * (cell_h + gap_y),
                             cell_w, cell_h)
        _draw_plan(a, z, members, surfaces, openings, uhd, extent2d=bounds2d)


def _build_sheet(path: Path, members, surfaces, openings, supports, show_levels, labels: bool, uhd: bool,
                 texts: Optional[list] = None):
    polys = [s for s, _ in surfaces if len(s) >= 3]
    ext = _extent(members, surfaces, openings, supports)
    if ext:
        bu0, bu1, bv0, bv1 = _padded(ext[0], ext[1], ext[2], ext[3])
    else:
        bu0, bu1, bv0, bv1 = 0.0, 1.0, 0.0, 1.0
    if uhd:
        # 16:9 true 4K UHD (3840x2160 at 240 dpi): 3D view on the left, storey plans on the right
        fig_w, fig_h = 16.0, 9.0
        fig = plt.figure(figsize=(fig_w, fig_h), facecolor="white")
        ax = _add_inches_axes(fig, fig_w, fig_h, 0.15, 0.1, 6.95, 8.15, projection="3d")
        _draw_3d(ax, path, members, surfaces, openings, supports, labels, True,
                 label_size=uhd_label_fontsize(UHD_DPI, 16 * UHD_DPI), extent=ext, texts=texts)
        _place_plan_grid(fig, fig_w, fig_h, (8.45, 0.5, 7.3, 7.75), show_levels, members, surfaces, openings, True,
                         (bu0, bu1, bv0, bv1))
        fig.suptitle(
            f"{path.stem}   |   {len(members)} 1D members, {len(polys)} 2D members, {len(supports)} supports",
            fontsize=13, y=0.965,
        )
        return fig
    ncols = 1 + max(1, len(show_levels))
    fig_w, fig_h = 6.0 * ncols, 6.0
    fig = plt.figure(figsize=(fig_w, fig_h), facecolor="white")
    three_w = min(0.40 * fig_w, 6.0)
    ax = _add_inches_axes(fig, fig_w, fig_h, 0.05, 0.3, three_w, 5.3, projection="3d")
    _draw_3d(ax, path, members, surfaces, openings, supports, labels, False, extent=ext, texts=texts)
    _place_plan_grid(fig, fig_w, fig_h, (three_w + 0.65, 0.55, fig_w - three_w - 0.85, 4.95), show_levels, members,
                     surfaces, openings, False, (bu0, bu1, bv0, bv1))
    return fig


def _build_plan(path: Path, members, surfaces, openings, supports, show_levels):
    ext = _extent(members, surfaces, openings, supports)
    x0, x1, y0, y1, z0, z1 = ext or (0.0, 1.0, 0.0, 1.0, 0.0, 1.0)
    bounds = _padded(x0, x1, y0, y1)
    scale = SINGLE_VIEW_SPAN_IN / max(x1 - x0, y1 - y0, z1 - z0, 1.0)  # inches per metre, shared by the 2D views
    cell_w, cell_h = scale * (bounds[1] - bounds[0]), scale * (bounds[3] - bounds[2])
    n = len(show_levels)
    pcols = 1 if n == 1 else 2
    prows = math.ceil(n / pcols)
    gap_x, gap_y = 0.55, 0.5
    left, bottom, right, top = 0.55, 0.5, 0.2, 0.35
    fig_w = left + right + pcols * cell_w + (pcols - 1) * gap_x
    fig_h = bottom + top + prows * cell_h + (prows - 1) * gap_y
    fig = plt.figure(figsize=(fig_w, fig_h), facecolor="white")
    _place_plan_grid(fig, fig_w, fig_h, (left, bottom, pcols * cell_w + (pcols - 1) * gap_x,
                                         prows * cell_h + (prows - 1) * gap_y), show_levels, members, surfaces,
                     openings, False, bounds, cell_inches=(cell_w, cell_h))
    return fig


def _build_elevation(path: Path, members, surfaces, openings, supports, labels: bool,
                     texts: Optional[list] = None):
    ext = _extent(members, surfaces, openings, supports)
    x0, x1, y0, y1, z0, z1 = ext or (0.0, 1.0, 0.0, 1.0, 0.0, 1.0)
    scale = SINGLE_VIEW_SPAN_IN / max(x1 - x0, y1 - y0, z1 - z0, 1.0)  # same inches per metre as the plan view
    panels = []
    for proj, a0, a1 in (("xz", x0, x1), ("yz", y0, y1)):
        bounds = _padded(a0, a1, z0, z1)
        panels.append((proj, bounds, scale * (bounds[1] - bounds[0]), scale * (bounds[3] - bounds[2])))
    gap, left, bottom, right, top = 0.7, 0.55, 0.5, 0.2, 0.35
    fig_w = left + right + sum(p[2] for p in panels) + gap
    fig_h = bottom + top + max(p[3] for p in panels)
    fig = plt.figure(figsize=(fig_w, fig_h), facecolor="white")
    x_in = left
    for proj, bounds, w_in, h_in in panels:
        a = _add_inches_axes(fig, fig_w, fig_h, x_in, bottom, w_in, h_in)
        _draw_elevation(a, proj, members, surfaces, openings, supports, labels, False, extent2d=bounds, texts=texts)
        x_in += w_in + gap
    return fig


def build_figure(path: Path, labels: bool = False, dpi: int = 130, uhd: bool = False, view: str = "sheet"):
    """Build the matplotlib figure for a SAF model; draw() saves it. view: sheet (3D + plans), iso, plan, elevation."""
    if view not in VIEWS:
        raise ValueError(f"view must be one of {', '.join(VIEWS)}")
    if uhd and view != "sheet":
        raise ValueError("--4k writes the 16:9 overview sheet; it cannot be combined with another --view")
    members, surfaces, openings, supports, levels = load(path)
    plan_levels = [z for z in levels if z > min(levels)] if len(levels) > 1 else levels
    show_levels = plan_levels or [0.0]
    texts: List = []
    if view == "sheet":
        fig = _build_sheet(path, members, surfaces, openings, supports, show_levels, labels, uhd, texts=texts)
    elif view == "iso":
        fig = plt.figure(figsize=(8, 6), facecolor="white")
        ax = _add_inches_axes(fig, 8.0, 6.0, 0.05, 0.1, 7.6, 5.3, projection="3d")
        _draw_3d(ax, path, members, surfaces, openings, supports, labels, False,
                 extent=_extent(members, surfaces, openings, supports), texts=texts)
    elif view == "plan":
        fig = _build_plan(path, members, surfaces, openings, supports, show_levels)
    else:
        fig = _build_elevation(path, members, surfaces, openings, supports, labels, texts=texts)
    fig._saf_dropped_labels = _declutter_labels(fig, texts)
    return fig


def draw(path: Path, out: Path, labels: bool = False, dpi: int = 130, uhd: bool = False, view: str = "sheet") -> Path:
    fig = build_figure(path, labels=labels, dpi=dpi, uhd=uhd, view=view)
    try:
        if fig._saf_dropped_labels:
            print(f"note: {len(fig._saf_dropped_labels)} member labels left out to avoid overlap or clipping")
        warn_missing_glyphs(fig, "预览")
        fig.savefig(out, dpi=UHD_DPI if uhd else dpi)
    finally:
        plt.close(fig)
    return out


# CJK ideographs, kana, Hangul and CJK / fullwidth punctuation: text that contains any of these needs a
# Chinese-capable font to render in the preview.
CJK_RANGES = (
    (0x2E80, 0x2EFF),    # CJK Radicals Supplement
    (0x3000, 0x303F),    # CJK Symbols and Punctuation
    (0x3040, 0x30FF),    # Hiragana and Katakana
    (0x3400, 0x4DBF),    # CJK Unified Ideographs Extension A
    (0x4E00, 0x9FFF),    # CJK Unified Ideographs
    (0xAC00, 0xD7AF),    # Hangul Syllables
    (0xF900, 0xFAFF),    # CJK Compatibility Ideographs
    (0xFF00, 0xFFEF),    # Halfwidth and Fullwidth Forms
    (0x20000, 0x2FA1F),  # CJK Unified Ideographs Extensions B-F and Compatibility Supplement
)


def _has_cjk(text: str) -> bool:
    """True when text contains CJK ideographs, kana, Hangul or CJK / fullwidth punctuation."""
    return any(any(lo <= ord(ch) <= hi for lo, hi in CJK_RANGES) for ch in str(text))


def _drawn_text_has_cjk(path: Path, labels: bool = False, uhd: bool = False, view: str = "sheet") -> bool:
    """True when the preview's title or drawn member labels contain CJK characters.

    The title is the file name in the 3D view (sheet without --4k, iso) and the file stem on the 4K sheet;
    the plan and elevation views only have fixed English titles. Labels are member names when `labels` is set.
    """
    texts = []
    if view in ("sheet", "iso"):
        texts.append(path.stem if (uhd and view == "sheet") else path.name)
    if labels:
        members, _, _, _, _ = load(path)
        texts.extend(str(name) for _, _, name in members if name is not None)
    return any(_has_cjk(text) for text in texts)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Draw a SAF xlsx model to PNG.")
    ap.add_argument("file", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--labels", action="store_true", help="write member names")
    ap.add_argument("--dpi", type=int, default=130, help="output resolution in DPI (default 130)")
    ap.add_argument("--4k", dest="uhd", action="store_true", help="write a 3840x2160 (16:9 4K UHD) overview sheet")
    ap.add_argument("--view", choices=VIEWS, default="sheet",
                    help="sheet: 3D isometric plus storey plans (default); iso: 3D only; plan: storey plans only; "
                         "elevation: X-Z and Y-Z elevations. plan and elevation share one fixed scale")
    a = ap.parse_args(argv)
    if not a.file.is_file():
        print(f"file not found: {a.file}")
        return 1
    if a.dpi <= 0:
        print(f"ERROR --dpi must be positive, got {a.dpi}")
        return 2
    if a.uhd and a.view != "sheet":
        print("ERROR --4k only applies to the default sheet view")
        return 2
    if a.uhd and a.dpi != 130:
        print("note: --4k always writes 3840x2160, --dpi is ignored")
    if not CJK_FONTS and _drawn_text_has_cjk(a.file, a.labels, a.uhd, a.view):
        print("note: no Chinese-capable font found (bundled Source Han Sans SC not available); "
              "Chinese text in titles or labels may render as boxes", file=sys.stderr)
    out = a.out or a.file.with_name(a.file.stem + "_preview.png")
    print(f"written {draw(a.file, out, a.labels, dpi=a.dpi, uhd=a.uhd, view=a.view)}")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows consoles: never crash on non-ASCII names
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(errors="replace")
    sys.exit(main())
