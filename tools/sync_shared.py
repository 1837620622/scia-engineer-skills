#!/usr/bin/env python3
"""Copy the shared SAF scripts and headers from skills/scia-engineer to every other skill that uses them,
so each skill folder stays self-contained (the Agent Skills spec has no cross-skill imports).

    python tools/sync_shared.py           # copy
    python tools/sync_shared.py --check   # only report copies that differ (exit 1), used by CI
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "skills" / "scia-engineer"
SHARED = ["scripts/saf_writer.py", "scripts/saf_check.py", "scripts/saf_preview.py", "scripts/saf_report.py",
          "scripts/saf_diff.py", "scripts/saf_to_dxf.py", "scripts/saf_results.py", "assets/saf-2.0.0-headers.json",
          "references/results-contours.md"]


def _same(a: Path, b: Path) -> bool:
    # compare text without caring about CRLF/LF (git on Windows may convert line endings)
    return b.is_file() and a.read_bytes().replace(b"\r\n", b"\n") == b.read_bytes().replace(b"\r\n", b"\n")


def main(argv) -> int:
    check = "--check" in argv
    stale = []
    for d in sorted((ROOT / "skills").iterdir()):
        if d == SRC or not (d / "SKILL.md").is_file():
            continue
        for rel in SHARED:
            dst = d / rel
            if _same(SRC / rel, dst):
                continue
            if check:
                stale.append(dst.relative_to(ROOT).as_posix())
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SRC / rel, dst)
            print(f"synced {dst.relative_to(ROOT).as_posix()}")
    if stale:
        print("out of sync with skills/scia-engineer (run python tools/sync_shared.py):")
        print("\n".join("  " + s for s in stale))
        return 1
    if check:
        print("shared scripts in sync")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
