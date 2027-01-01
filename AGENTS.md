# AGENTS.md

Instructions for any coding agent (Codex, Cursor, Copilot, Gemini CLI, OpenCode, Claude Code ...)
working in this repository or using its skills.

## Skills in this repo
- `skills/scia-engineer/SKILL.md`: all-round SCIA Engineer work (SAF files, import routes, loads,
  workflow in SCIA, OpenAPI, licences). Read it first for any SCIA / SAF task.
- `skills/scia-frame-model/SKILL.md`: grid-frame buildings and coursework from one params.yaml,
  single models or batches.
If your agent does not load Agent Skills automatically, open the matching SKILL.md and follow it.

## Working rules
- Windows first (SCIA is Windows only). Python 3.9+, 3.12 recommended; dependencies in requirements.txt (openpyxl, PyYAML, defusedxml, matplotlib).
- SAF 2.0.0 by default (SCIA 21.1 and later); `--saf-version 1.0.5` for SCIA 19.1 / 20 / 21.0. Never write 2.2.0.
- SAF units: coordinates m, section sizes and thickness mm, loads kN. YAML params of the frame
  builder are all mm.
- Never invent SAF column names: they come from `assets/saf-2.0.0-headers.json`.
- The SAF scripts are shared: edit them in `skills/scia-engineer/`, then run `python tools/sync_shared.py`.
- The bundled Chinese font lives once in `skills/scia-engineer/assets/fonts/` (`SourceHanSansSC-Regular.otf`, SIL OFL 1.1, `LICENSE.txt`, `README.md`); `saf_preview.py` in both skills finds it there or in the sibling `scia-engineer` skill, so do not copy it into `scia-frame-model`.
- Before committing: `python tools/validate_skills.py` and `python tests/test_skills.py` must pass.
- Keep every assumption about a building (sizes, grades, loads) visible as a TODO in the output.
