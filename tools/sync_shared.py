#!/usr/bin/env python3
"""Copy the shared SAF scripts and headers from skills/scia-engineer to every other skill that uses them,
so each skill folder stays self-contained (the Agent Skills spec has no cross-skill imports)."""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "skills" / "scia-engineer"
SHARED = ["scripts/saf_writer.py", "scripts/saf_check.py", "scripts/saf_preview.py", "scripts/saf_report.py",
          "scripts/saf_diff.py", "scripts/saf_to_dxf.py", "assets/saf-2.0.0-headers.json"]

for d in sorted((ROOT / "skills").iterdir()):
    if d == SRC or not (d / "SKILL.md").is_file():
        continue
    for rel in SHARED:
        dst = d / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SRC / rel, dst)
        print(f"synced {dst.relative_to(ROOT)}")
