# Changelog

## 1.1.0 - 2026-12-09
- new: `saf_report.py` (take-off, mass, total vertical load per load case for the reaction check),
  `saf_to_dxf.py` (3D DXF R12, no dependencies), `saf_diff.py` (object-by-object comparison)
- frame builder: line loads on all / perimeter / interior beams of a level or along given lines,
  point loads on nodes
- fix: an area load's `on:` target was ignored because YAML 1.1 reads the bare key `on` as True,
  so every area load went on all slabs; `on`, `True` and `target` are now all accepted
- fix: extra beams are split at existing nodes on their line, hinges only on the outer ends
- Windows: console output never fails on non-ASCII names; batch works across drives;
  CSV written as UTF-8; CI on Windows with Python 3.9, 3.10, 3.13

## 1.0.0 - 2026-12-08
- `scia-engineer` skill: SAF 2.0.0 writer (headers from the official example), checker, PNG preview,
  OpenAPI/ADM demo, references (SAF columns and annexes, import routes, workflow in SCIA, Eurocode
  loads, troubleshooting, setup and licences)
- `scia-frame-model` skill: params.yaml -> SAF frame builder (grids, storeys, columns, beams with
  excluded regions, extra/cantilever beams with auto split and hinges, slabs with openings, sloped
  roofs, walls, supports, loads, EN or linear combinations), batch runs and variants
- install.sh / install.ps1 for Claude Code, Codex, Cursor, Copilot, Gemini CLI, OpenCode;
  Claude Code plugin marketplace; CI on Linux, Windows, macOS
