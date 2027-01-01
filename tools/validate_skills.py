#!/usr/bin/env python3
"""Validate every skills/*/SKILL.md against the Agent Skills specification (agentskills.io/specification)
and the repository rules. Exit code 1 on any error.

Checks: YAML front matter present; name 1-64 chars, lowercase letters/digits/hyphens, no leading,
trailing or double hyphen, equal to the folder name; description 1-1024 chars; compatibility <= 500
chars; metadata is a string->string map; only known top-level keys; body under 500 lines; every
relative file path mentioned in SKILL.md exists; every Python script compiles; shared scripts are
identical copies across skills.
"""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SHARED = ["scripts/saf_writer.py", "scripts/saf_check.py", "scripts/saf_preview.py", "scripts/saf_report.py",
          "scripts/saf_diff.py", "scripts/saf_to_dxf.py", "scripts/saf_results.py", "assets/saf-2.0.0-headers.json",
          "references/results-contours.md"]


def front_matter(text: str):
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---", 4)
    if end < 0:
        return None, text
    return yaml.safe_load(text[4:end]), text[end + 4:]


def main() -> int:
    errors = []
    skills = sorted(p for p in (ROOT / "skills").iterdir() if (p / "SKILL.md").is_file())
    if not skills:
        errors.append("no skills found")
    for d in skills:
        f = d / "SKILL.md"
        fm, body = front_matter(f.read_text(encoding="utf-8"))
        tag = f.relative_to(ROOT)
        if not isinstance(fm, dict):
            errors.append(f"{tag}: missing or invalid YAML front matter")
            continue
        for k in fm:
            if k not in ALLOWED:
                errors.append(f"{tag}: unknown front matter key '{k}'")
        name = fm.get("name")
        if not isinstance(name, str) or not (1 <= len(name) <= 64) or not NAME_RE.match(name):
            errors.append(f"{tag}: invalid name {name!r}")
        elif name != d.name:
            errors.append(f"{tag}: name '{name}' must equal folder '{d.name}'")
        desc = fm.get("description")
        if not isinstance(desc, str) or not (1 <= len(desc) <= 1024):
            errors.append(f"{tag}: description must be 1-1024 chars (got {len(desc) if isinstance(desc, str) else desc!r})")
        comp = fm.get("compatibility")
        if comp is not None and (not isinstance(comp, str) or not (1 <= len(comp) <= 500)):
            errors.append(f"{tag}: compatibility must be 1-500 chars")
        meta = fm.get("metadata")
        if meta is not None and (not isinstance(meta, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in meta.items())):
            errors.append(f"{tag}: metadata must map strings to strings (quote numbers)")
        if body.count("\n") > 500:
            errors.append(f"{tag}: body longer than 500 lines")
        for ref in sorted(set(re.findall(r"(?<![\w/.-])((?:scripts|references|assets)/[\w.\-/]+\.\w+)", body))):
            if not (d / ref).exists():
                errors.append(f"{tag}: referenced file '{ref}' does not exist")
        for py in d.rglob("*.py"):
            try:
                compile(py.read_text(encoding="utf-8"), str(py), "exec")
            except SyntaxError as e:
                errors.append(f"{py.relative_to(ROOT)}: syntax error line {e.lineno}: {e.msg}")
        print(f"checked {tag}: name={name}, description {len(desc or '')} chars")
    base = ROOT / "skills" / "scia-engineer"
    for other in skills:
        if other == base:
            continue
        for rel in SHARED:
            a, b = base / rel, other / rel
            if b.exists() and a.read_bytes() != b.read_bytes():
                errors.append(f"{b.relative_to(ROOT)} differs from {a.relative_to(ROOT)}; run tools/sync_shared.py")
    for e in errors:
        print(f"ERROR {e}")
    print(f"{len(skills)} skills, {len(errors)} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows consoles: never crash on non-ASCII names
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(errors="replace")
    sys.exit(main())
