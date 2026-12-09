#!/usr/bin/env python3
"""Read a CAD floor plan (DXF, or DWG through the free ODA File Converter) and pull out what a
frame model needs: grid lines with their labels and spacings, and column positions and sizes.
Writes a draft params.yaml for frame_builder.py with every guess listed under `todo`.

    python cad_extract.py plan.dxf --layers                 # list layers and entity counts first
    python cad_extract.py plan.dxf                          # list the plans found in model space
    python cad_extract.py plan.dxf --plan 2 -o params.yaml  # extract plan 2 into a draft params.yaml
    python cad_extract.py plan.dwg ...                      # needs ODA File Converter installed (Windows)

Layer names are matched with common Chinese (GB/T 50001, 天正, PKPM, YJK) and English (AIA) names:
grid AXIS / 轴线 / DOTE / ZX / A-GRID / S-GRID; grid labels AXIS_TEXT / 轴号 / A-GRID-IDEN;
columns COLU / 柱 / S-COLS / A-COLS / 砼柱 / 钢柱. Override with --axis-layer, --label-layer,
--column-layer (regular expressions, case-insensitive).

Nothing here is a final model: storeys, beams, slabs and sections still come from the drawings.
"""
import argparse
import math
import re
import sys
from pathlib import Path

try:
    import ezdxf
except ImportError:  # pragma: no cover
    sys.exit("cad_extract.py needs ezdxf: pip install ezdxf")

AXIS_RE = r"(^|[-_ ])(axis|axes|grid|dote|zx)([-_ ]|$)|轴线|轴网|定位轴"
LABEL_RE = r"axis[-_ ]?(text|num|label)|grid[-_ ]?(iden|text|label)|dote[-_ ]?text|轴号|轴线编号|轴线文字"
COLUMN_RE = r"(^|[-_ ])(colu|column|cols?)([-_ ]|$)|柱"
UNIT_TO_MM = {0: 1.0, 1: 25.4, 2: 304.8, 4: 1.0, 5: 10.0, 6: 1000.0}


def load(path: Path):
    if path.suffix.lower() == ".dwg":
        try:
            from ezdxf.addons import odafc
        except ImportError:  # pragma: no cover
            sys.exit("DWG needs ezdxf's odafc add-on and the ODA File Converter")
        if not odafc.is_installed():
            sys.exit("DWG input needs the free ODA File Converter (opendesign.com/guestfiles/oda_file_converter). "
                     "Install it, or save the drawing as DXF in CAD (AutoCAD/天正/中望: 另存为 DXF) and pass the DXF.")
        return odafc.readfile(str(path))
    return ezdxf.readfile(str(path))


def segments(e):
    t = e.dxftype()
    if t == "LINE":
        yield (e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)
    elif t in ("LWPOLYLINE", "POLYLINE"):
        pts = [(p[0], p[1]) for p in (e.get_points("xy") if t == "LWPOLYLINE" else
                                      [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices])]
        for a, b in zip(pts, pts[1:]):
            yield a, b


def text_of(e):
    if e.dxftype() == "TEXT":
        return e.dxf.text.strip(), (e.dxf.insert.x, e.dxf.insert.y)
    if e.dxftype() == "MTEXT":
        return e.plain_text().strip(), (e.dxf.insert.x, e.dxf.insert.y)
    if e.dxftype() == "ATTRIB":  # grid bubbles drawn as blocks with an attribute for the label
        return e.dxf.text.strip(), (e.dxf.insert.x, e.dxf.insert.y)
    return None


SKIPPED = []  # blocks that could not be exploded


def flat_entities(msp, depth=0):
    """Model-space entities with block references exploded (grid bubbles and columns are often blocks)."""
    for e in msp:
        if e.dxftype() == "INSERT" and depth < 3:
            for att in getattr(e, "attribs", []):
                if att.dxf.layer == "0":
                    att.dxf.layer = e.dxf.layer
                yield att
            try:
                for v in e.virtual_entities():
                    if v.dxftype() == "INSERT":
                        yield from flat_entities([v], depth + 1)
                    else:
                        if v.dxf.layer == "0":
                            v.dxf.layer = e.dxf.layer  # entities on layer 0 take the block's layer
                        yield v
            except Exception as exc:  # a broken block must not stop the whole plan
                SKIPPED.append(f"{e.dxf.name}: {exc.__class__.__name__}")
        else:
            yield e


def cluster(values, tol):
    out = []
    for v in sorted(values):
        if out and v - out[-1][-1] <= tol:
            out[-1].append(v)
        else:
            out.append([v])
    return out


def find_plans(axis_segs, gap):
    """Group axis segments into separate plans (Chinese sheets often hold several plans side by side)."""
    boxes = []
    for (a, b) in axis_segs:
        boxes.append([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]), [(a, b)]])
    merged = True
    while merged:
        merged = False
        out = []
        for bx in boxes:
            for o in out:
                if bx[0] <= o[2] + gap and o[0] <= bx[2] + gap and bx[1] <= o[3] + gap and o[1] <= bx[3] + gap:
                    o[0], o[1] = min(o[0], bx[0]), min(o[1], bx[1])
                    o[2], o[3] = max(o[2], bx[2]), max(o[3], bx[3])
                    o[4] += bx[4]
                    merged = True
                    break
            else:
                out.append(bx)
        boxes = out
    boxes.sort(key=lambda b: (-len(b[4]), b[0]))
    return boxes


def grid_lines(segs, tol, min_frac):
    xs, ys = [], []  # vertical lines -> x positions, horizontal -> y positions
    for (a, b) in segs:
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        if length < 1e-6:
            continue
        ang = abs(math.degrees(math.atan2(dy, dx))) % 180
        if ang < 1 or ang > 179:
            ys.append(((a[1] + b[1]) / 2, length, min(a[0], b[0]), max(a[0], b[0])))
        elif abs(ang - 90) < 1:
            xs.append(((a[0] + b[0]) / 2, length, min(a[1], b[1]), max(a[1], b[1])))

    def reduce(items):
        if not items:
            return []
        longest = max(i[1] for i in items)
        keep = [i for i in items if i[1] >= min_frac * longest]
        res = []
        for grp in cluster([i[0] for i in keep], tol):
            members = [i for i in keep if grp[0] - 1e-9 <= i[0] <= grp[-1] + 1e-9]
            res.append({"pos": sum(grp) / len(grp), "lo": min(m[2] for m in members), "hi": max(m[3] for m in members)})
        return res
    return reduce(xs), reduce(ys)


def label_lines(lines, texts, horizontal_axis, reach):
    """Give each grid line the label text nearest one of its ends (beyond the end, in the bubble)."""
    used = set()
    for ln in lines:
        best = None
        for i, (txt, (tx, ty)) in enumerate(texts):
            if i in used:
                continue
            along, across = (tx, ty) if horizontal_axis else (ty, tx)
            off = abs(along - ln["pos"])
            beyond = min(abs(across - ln["lo"]), abs(across - ln["hi"]))
            if off <= reach and beyond <= reach * 4:
                d = off + beyond * 0.25
                if best is None or d < best[0]:
                    best = (d, i, txt)
        if best:
            used.add(best[1])
            ln["label"] = best[2]


def columns_from(ents, box):
    cols = []
    for e in ents:
        pts = None
        if e.dxftype() == "LWPOLYLINE" and (e.closed or len(e) >= 4):
            pts = [(p[0], p[1]) for p in e.get_points("xy")]
        elif e.dxftype() == "HATCH":
            try:
                path = e.paths[0]
                pts = [(v[0], v[1]) for v in getattr(path, "vertices", [])] or None
            except Exception:
                pts = None
        elif e.dxftype() == "SOLID":
            pts = [(v.x, v.y) for v in (e.dxf.vtx0, e.dxf.vtx1, e.dxf.vtx2, e.dxf.vtx3)]
        elif e.dxftype() == "CIRCLE":
            c, r = e.dxf.center, e.dxf.radius
            if box[0] <= c.x <= box[2] and box[1] <= c.y <= box[3]:
                cols.append({"x": c.x, "y": c.y, "b": 2 * r, "h": 2 * r, "round": True})
            continue
        if not pts or len(pts) < 3:
            continue
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        if box[0] <= cx <= box[2] and box[1] <= cy <= box[3]:
            cols.append({"x": cx, "y": cy, "b": max(xs) - min(xs), "h": max(ys) - min(ys), "round": False})
    # drop duplicates (hatch + outline of the same column)
    out = []
    for c in cols:
        if not any(abs(c["x"] - o["x"]) < 20 and abs(c["y"] - o["y"]) < 20 for o in out):
            out.append(c)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("drawing")
    ap.add_argument("--layers", action="store_true", help="list layers with entity counts and stop")
    ap.add_argument("--plan", type=int, help="which plan to extract (numbers from the plan list)")
    ap.add_argument("--axis-layer", default=AXIS_RE)
    ap.add_argument("--label-layer", default=LABEL_RE)
    ap.add_argument("--column-layer", default=COLUMN_RE)
    ap.add_argument("--tol", type=float, default=50, help="mm: grid lines closer than this are one line")
    ap.add_argument("--snap", type=float, default=600, help="mm: column centre to grid point snap distance")
    ap.add_argument("--scale", type=float, help="drawing units -> mm (default from $INSUNITS, else 1)")
    ap.add_argument("-o", "--out", help="write a draft params.yaml")
    ap.add_argument("--name", default="Model from CAD")
    a = ap.parse_args(argv)

    doc = load(Path(a.drawing))
    msp = doc.modelspace()
    ents = list(flat_entities(msp))
    if a.layers:
        counts = {}
        for e in ents:
            counts.setdefault(e.dxf.layer, {}).setdefault(e.dxftype(), 0)
            counts[e.dxf.layer][e.dxftype()] += 1
        for lay in sorted(counts):
            tag = (" [grid]" if re.search(a.axis_layer, lay, re.I) else "") + \
                  (" [labels]" if re.search(a.label_layer, lay, re.I) else "") + \
                  (" [columns]" if re.search(a.column_layer, lay, re.I) else "")
            print(f"{lay}{tag}: " + ", ".join(f"{k} {v}" for k, v in sorted(counts[lay].items())))
        return 0

    if SKIPPED:
        print(f"WARNING: {len(SKIPPED)} block references could not be exploded: {', '.join(sorted(set(SKIPPED))[:5])}")
    proxies = sum(1 for e in msp if e.dxftype() in ("ACAD_PROXY_ENTITY",) or e.dxftype().startswith("TCH_"))
    if proxies:
        print(f"WARNING: {proxies} proxy/TArch objects (天正自定义对象) cannot be read. In 天正 use 文件布图 > "
              "图形导出 (T3 format) or explode them, then save as DXF again; grid lines and columns may be missing.")
    scale = a.scale or UNIT_TO_MM.get(doc.header.get("$INSUNITS", 0), 1.0)
    is_axis = lambda e: re.search(a.axis_layer, e.dxf.layer, re.I) and not re.search(a.label_layer, e.dxf.layer, re.I)
    axis_segs = [(tuple(c * scale for c in p), tuple(c * scale for c in q))
                 for e in ents if is_axis(e) for p, q in segments(e)]
    if not axis_segs:
        sys.exit("No grid lines found. Run with --layers and pass the grid layer with --axis-layer.")
    plans = find_plans(axis_segs, gap=3000)
    if a.plan is None and len(plans) > 1:
        print(f"{len(plans)} plans in model space (largest first). Pick one with --plan N:")
        for i, p in enumerate(plans, 1):
            print(f"  {i}: x {p[0]:.0f}..{p[2]:.0f}  y {p[1]:.0f}..{p[3]:.0f} mm, {len(p[4])} grid segments")
        print("Tip: the plan title text (一层平面图, 二层结构平面 ...) sits under each plan; open the DXF to match them.")
        return 0
    plan = plans[(a.plan or 1) - 1]
    box = (plan[0] - 2000, plan[1] - 2000, plan[2] + 2000, plan[3] + 2000)
    xl, yl = grid_lines(plan[4], a.tol, 0.3)

    texts = []
    for e in ents:
        t = text_of(e)
        if t and t[0] and len(t[0]) <= 6 and (re.search(a.label_layer, e.dxf.layer, re.I) or is_axis(e)):
            x, y = t[1][0] * scale, t[1][1] * scale
            if box[0] - 3000 <= x <= box[2] + 3000 and box[1] - 3000 <= y <= box[3] + 3000:
                texts.append((t[0], (x, y)))
    reach = 1500
    label_lines(xl, texts, True, reach)
    label_lines(yl, texts, False, reach)

    todo = []
    for i, ln in enumerate(xl, 1):
        if "label" not in ln:
            ln["label"] = str(i)
            todo.append(f"x grid line at {ln['pos']:.0f} has no label found, named {i}")
    for i, ln in enumerate(yl):
        if "label" not in ln:
            ln["label"] = chr(ord("A") + i) if i < 26 else f"Y{i + 1}"
            todo.append(f"y grid line at {ln['pos']:.0f} has no label found, named {ln['label']}")
    x0 = xl[0]["pos"] if xl else 0
    y0 = yl[0]["pos"] if yl else 0
    if len(xl) < 2 or len(yl) < 2:
        sys.exit("Fewer than 2 grid lines in one direction; check --axis-layer or --plan.")

    col_ents = [e for e in ents if re.search(a.column_layer, e.dxf.layer, re.I)]
    cols = columns_from(col_ents, tuple(v / scale for v in box))
    on_grid, off_grid, sizes = [], [], {}
    for c in cols:
        cx, cy = c["x"] * scale, c["y"] * scale
        bx = min(xl, key=lambda l: abs(l["pos"] - cx))
        by = min(yl, key=lambda l: abs(l["pos"] - cy)) if yl else None
        b, h = round(c["b"] * scale / 50) * 50, round(c["h"] * scale / 50) * 50
        sec = f"D{b}" if c["round"] else f"C{b}x{h}"
        sizes[sec] = sizes.get(sec, 0) + 1
        if by and abs(bx["pos"] - cx) <= a.snap and abs(by["pos"] - cy) <= a.snap:
            on_grid.append((f"{bx['label']}/{by['label']}", sec, cx - bx["pos"], cy - by["pos"]))
        else:
            off_grid.append((cx - x0, cy - y0, sec))

    print(f"Plan {a.plan or 1}: {len(xl)} x grid lines, {len(yl)} y grid lines, {len(cols)} columns "
          f"({len(on_grid)} on grid points, {len(off_grid)} off grid). Units: x{scale:g} -> mm")
    print("x:", ", ".join(f"{l['label']}@{l['pos'] - x0:.0f}" for l in xl))
    print("y:", ", ".join(f"{l['label']}@{l['pos'] - y0:.0f}" for l in yl))
    bays = [b["pos"] - a_["pos"] for ls in (xl, yl) for a_, b in zip(ls, ls[1:])]
    if bays and not (500 <= sorted(bays)[len(bays) // 2] <= 30000):
        todo.append(f"median bay {sorted(bays)[len(bays) // 2]:.0f} mm looks wrong: the drawing is probably not in mm, rerun with --scale")
        print("WARNING: bay sizes look wrong for mm; pass --scale (1000 for a drawing in metres)")
    print("column sizes:", ", ".join(f"{k} x{v}" for k, v in sorted(sizes.items())) or "none found (check --column-layer)")
    for ref, sec, dx, dy in on_grid:
        if abs(dx) > 25 or abs(dy) > 25:
            todo.append(f"column {ref} is offset dx {dx:.0f} dy {dy:.0f} mm from the grid point; modelled on the grid point")
    for x, y, sec in off_grid:
        todo.append(f"column {sec} at x {x:.0f}, y {y:.0f} is not on a grid point; add it as a point or ignore it")
    if not cols:
        todo.append("no columns found on the column layers; columns placed on every grid point")

    if a.out:
        import yaml
        main_sec = max(sizes, key=sizes.get) if sizes else "C500x500"
        secs = []
        for s in sizes or {main_sec: 1}:
            if s.startswith("D"):
                secs.append({"name": s, "shape": "circle", "d": int(s[1:]), "material": "C30/37"})
            else:
                b, h = s[1:].split("x")
                secs.append({"name": s, "shape": "rect", "h": int(h), "b": int(b), "material": "C30/37"})
        secs.append({"name": "B300x600", "shape": "rect", "h": 600, "b": 300, "material": "C30/37"})
        col_rules = []
        if on_grid:
            by_sec = {}
            for ref, sec, _, _ in on_grid:
                by_sec.setdefault(sec, []).append(ref)
            for sec, refs in by_sec.items():
                col_rules.append({"at": refs, "from": "Base", "to": "Roof", "section": sec})
        else:
            col_rules.append({"at": "all", "from": "Base", "to": "Roof"})
        params = {
            "name": a.name,
            "description": f"Draft from {Path(a.drawing).name}, plan {a.plan or 1} (cad_extract.py)",
            "national_code": "EC-Standard-EN",
            "grids": {"x": {"labels": [l["label"] for l in xl], "coords": [round(l["pos"] - x0) for l in xl]},
                      "y": {"labels": [l["label"] for l in yl], "coords": [round(l["pos"] - y0) for l in yl]}},
            "storeys": [{"name": "Base", "level": 0}, {"name": "L1", "level": 3600}, {"name": "Roof", "level": 7200}],
            "materials": [{"name": "C30/37", "type": "Concrete"}],
            "sections": secs,
            "defaults": {"column_section": main_sec, "beam_section": "B300x600", "slab_thickness": 120,
                         "slab_material": "C30/37", "support": "Fixed"},
            "columns": col_rules,
            "beams": [{"level": "L1"}, {"level": "Roof"}],
            "slabs": [{"name": "L1 slab", "level": "L1", "outline": "all"},
                      {"name": "Roof slab", "level": "Roof", "outline": "all"}],
            "todo": todo + [
                "storey levels 3600/7200 are placeholders: take them from the sections/elevations (标高)",
                "beams on every grid line and B300x600 are placeholders: check the beam layout drawing (梁平法)",
                "slab thickness 120 and full slabs are placeholders: check openings, stairs, voids",
                "concrete C30/37 is a placeholder: a GB grade Cxx is a cube strength, pick the EN class with that cube value (GB C30 ~ EN C25/30)",
            ],
        }
        Path(a.out).write_text(yaml.safe_dump(params, allow_unicode=True, sort_keys=False), encoding="utf-8")
        print(f"wrote {a.out}; run: python frame_builder.py {a.out} --preview")
    if todo:
        print("TODO:")
        for t in todo:
            print("  -", t)
    return 0


if __name__ == "__main__":
    sys.exit(main())
