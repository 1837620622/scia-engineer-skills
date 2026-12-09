#!/usr/bin/env python3
"""batch.py - build many SAF models in one run (a class of students, design variants, ...).

Layout
    jobs/
      base.yaml                 # optional shared parameters
      alice/params.yaml         # 'extends: ../base.yaml' plus what differs
      bob/params.yaml
Each job gets jobs/<job>/out/<name>_saf.xlsx, a _preview.png (with --preview) and a
report; batch_summary.csv and batch_summary.md list every job. A failing job is
reported and the run goes on.

Usage
    python batch.py jobs/                     # every */params.yaml under jobs/
    python batch.py jobs/ --preview --pattern "*/params*.yaml"
    python batch.py --variants base.yaml variants.yaml -o jobs/   # write one job per variant first
variants.yaml is a list of {name: ..., <keys to override>}; each entry becomes
jobs/<name>/params.yaml extending the base file.
Exit code 1 when any job failed or has SAF errors.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path
from typing import List, Optional

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from frame_builder import ParamError, build_file  # noqa: E402
from saf_writer import SafError, safe_filename  # noqa: E402


def write_variants(base: Path, variants: Path, out_dir: Path) -> List[Path]:
    items = yaml.safe_load(variants.read_text(encoding="utf-8")) or []
    if not isinstance(items, list):
        raise ParamError("variants file must be a YAML list of mappings with a name")
    written = []
    used = set()
    for i, v in enumerate(items, start=1):
        if not isinstance(v, dict) or not v.get("name"):
            raise ParamError(f"variant {i} needs a name")
        slug = safe_filename(v["name"], f"variant_{i}")
        if slug.lower() in used:  # Windows folders are case-insensitive
            raise ParamError(f"variant {i}: name '{v['name']}' gives the same folder as an earlier variant; rename it")
        used.add(slug.lower())
        d = out_dir / slug
        d.mkdir(parents=True, exist_ok=True)
        try:
            rel = os.path.relpath(base.resolve(), d.resolve()).replace(os.sep, "/")
        except ValueError:  # Windows: base and jobs on different drives
            rel = base.resolve().as_posix()
        data = {"extends": rel}
        data.update(v)
        p = d / "params.yaml"
        p.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
        written.append(p)
    return written


def run(jobs: Path, pattern: str, preview: bool, saf_version: Optional[str] = None) -> int:
    files = sorted(jobs.glob(pattern))
    if not files:
        print(f"no files match {jobs}/{pattern}")
        return 1
    rows, bad = [], 0
    for f in files:
        job = f.parent.name
        print(f"\n### {job} ({f})")
        try:
            out, rep = build_file(f, preview=preview, quiet=True, saf_version=saf_version)
            c = rep["counts"]
            status = "ok" if not rep["errors"] else "saf errors"
            bad += bool(rep["errors"])
            for e in rep["errors"]:
                print(f"  ERROR {e}")
            for w in rep["warnings"]:
                print(f"  WARNING {w}")
            print(f"  {status}: {out}")
            rows.append([job, status, out.name, c.get("StructuralPointConnection", 0), c.get("StructuralCurveMember", 0),
                         c.get("StructuralSurfaceMember", 0), c.get("StructuralPointSupport", 0),
                         len(rep["errors"]), len(rep["warnings"]), "; ".join(rep.get("notes", []))])
        except (ParamError, SafError, KeyError, yaml.YAMLError) as e:
            bad += 1
            print(f"  FAILED {type(e).__name__}: {e}")
            rows.append([job, f"failed: {e}", "", 0, 0, 0, 0, 1, 0, ""])
    head = ["job", "status", "file", "nodes", "members", "2D members", "supports", "errors", "warnings", "todo"]
    with (jobs / "batch_summary.csv").open("w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([head] + rows)
    md = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    md += ["| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in rows]
    (jobs / "batch_summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\n{len(rows) - bad}/{len(rows)} jobs ok. Summary: {jobs / 'batch_summary.md'}")
    return 1 if bad else 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Build every params.yaml under a jobs folder.")
    ap.add_argument("jobs", nargs="?", type=Path, help="jobs folder")
    ap.add_argument("--pattern", default="*/params.yaml")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--variants", nargs=2, metavar=("BASE.yaml", "VARIANTS.yaml"), type=Path,
                    help="first write one job per variant")
    ap.add_argument("-o", "--out", type=Path, help="jobs folder for --variants (default ./jobs)")
    ap.add_argument("--saf-version", choices=["2.0.0", "1.0.5"],
                    help="2.0.0 (default) for SCIA Engineer 21.1 and later; 1.0.5 for SCIA 19.1 / 20 / 21.0")
    a = ap.parse_args(argv)
    jobs = a.jobs or a.out or Path("jobs")
    try:
        if a.variants:
            for p in write_variants(a.variants[0], a.variants[1], a.out or jobs):
                print(f"job written {p}")
            jobs = a.out or jobs
    except (ParamError, yaml.YAMLError) as e:
        print(f"ERROR {e}")
        return 1
    return run(jobs, a.pattern, a.preview, a.saf_version)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows consoles: never crash on non-ASCII names
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(errors="replace")
    sys.exit(main())
