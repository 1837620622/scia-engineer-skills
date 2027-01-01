#!/usr/bin/env python3
"""Compare two SAF xlsx files object by object (by Name), e.g. two students' models or two variants.

    python saf_diff.py a_saf.xlsx b_saf.xlsx            # readable list of differences
    python saf_diff.py a_saf.xlsx b_saf.xlsx --json     # machine-readable
    python saf_diff.py a.xlsx b.xlsx --ignore Id Layer  # ignore more columns (Id is always ignored)

Exit code 0 when the models are the same, 1 when they differ, 2 on bad input. Needs openpyxl only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from saf_check import read_sheets  # noqa: E402


def _norm(v):
    if v is None or v == "":
        return None
    if isinstance(v, float):
        return round(v, 6)
    try:
        return round(float(str(v)), 6)
    except ValueError:
        return str(v).strip()


def _by_name(rows: List[dict], skip: set) -> Dict[str, dict]:
    """Rows keyed by Name (or key on the Model sheet); rows with neither (e.g. result tables
    without a Name column) are skipped instead of becoming a 'None' key."""
    out: Dict[str, dict] = {}
    for r in rows:
        if str(r.get("key")) in skip:
            continue
        k = r.get("Name") if r.get("Name") not in (None, "") else r.get("key")
        if k in (None, ""):
            continue
        out[str(k)] = r
    return out


def diff(a: Path, b: Path, ignore: Optional[List[str]] = None) -> Dict[str, Dict[str, object]]:
    ign = {"Id", "Parent ID"} | set(ignore or [])
    A, B = read_sheets(a), read_sheets(b)
    out: Dict[str, Dict[str, object]] = {}
    for sheet in sorted(set(A) | set(B)):
        if sheet in ("Project",):
            continue
        skip = {"Created", "Last update", "Id", "Source application", "Source company"} if sheet == "Model" else set()
        ra = _by_name(A.get(sheet, []), skip)
        rb = _by_name(B.get(sheet, []), skip)
        only_a = sorted(set(ra) - set(rb))
        only_b = sorted(set(rb) - set(ra))
        changed = {}
        for n in sorted(set(ra) & set(rb)):
            cols = (set(ra[n]) | set(rb[n])) - ign
            d = {c: [ra[n].get(c), rb[n].get(c)] for c in sorted(cols) if _norm(ra[n].get(c)) != _norm(rb[n].get(c))}
            if d:
                changed[n] = d
        if only_a or only_b or changed:
            out[sheet] = {"only_in_a": only_a, "only_in_b": only_b, "changed": changed}
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Compare two SAF xlsx files.")
    ap.add_argument("a", type=Path)
    ap.add_argument("b", type=Path)
    ap.add_argument("--ignore", nargs="*", default=[], help="column names to ignore")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max", type=int, default=20, help="max objects listed per sheet and kind")
    a = ap.parse_args(argv)
    for p in (a.a, a.b):
        if not p.is_file():
            print(f"ERROR file not found: {p}")
            return 2
    D = diff(a.a, a.b, a.ignore)
    if a.json:
        print(json.dumps(D, indent=1, default=str, ensure_ascii=False))
        return 1 if D else 0
    if not D:
        print("same model (ignoring Id columns)")
        return 0
    for sheet, d in D.items():
        print(f"\n[{sheet}]  only in A: {len(d['only_in_a'])}  only in B: {len(d['only_in_b'])}  changed: {len(d['changed'])}")
        for k in ("only_in_a", "only_in_b"):
            if d[k]:
                more = f" ... +{len(d[k]) - a.max}" if len(d[k]) > a.max else ""
                print(f"  {k}: {', '.join(d[k][:a.max])}{more}")
        for i, (n, cols) in enumerate(d["changed"].items()):
            if i >= a.max:
                print(f"  ... +{len(d['changed']) - a.max} more changed")
                break
            print(f"  {n}: " + "; ".join(f"{c}: {v[0]!r} -> {v[1]!r}" for c, v in cols.items()))
    return 1


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows consoles: never crash on non-ASCII names
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(errors="replace")
    sys.exit(main())
