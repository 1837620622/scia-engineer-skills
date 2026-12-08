# CLAUDE.md (same as AGENTS.md)

Instructions for any coding agent (Codex, Cursor, Copilot, Gemini CLI, OpenCode, Claude Code ...)
working in this repository or using its skills.

## Skills in this repo
- `skills/scia-engineer/SKILL.md`: all-round SCIA Engineer work (SAF files, import routes, loads,
  workflow in SCIA, OpenAPI, licences). Read it first for any SCIA / SAF task.
- `skills/scia-frame-model/SKILL.md`: grid-frame buildings and coursework from one params.yaml,
  single models or batches.
If your agent does not load Agent Skills automatically, open the matching SKILL.md and follow it.

## Working rules
- Python 3.9+, dependencies in requirements.txt (openpyxl, PyYAML, matplotlib).
- SAF units: coordinates m, section sizes and thickness mm, loads kN. YAML params of the frame
  builder are all mm.
- Never invent SAF column names: they come from `assets/saf-2.0.0-headers.json`.
- The SAF scripts are shared: edit them in `skills/scia-engineer/`, then run `python tools/sync_shared.py`.
- Before committing: `python tools/validate_skills.py` and `python tests/test_skills.py` must pass.
- Keep every assumption about a building (sizes, grades, loads) visible as a TODO in the output.
