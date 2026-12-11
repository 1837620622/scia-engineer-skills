# Changelog

## 1.5.0 - 2026-12-11
- Licence changed from MIT to the Non-Commercial Learning License (all rights reserved): personal study,
  teaching and academic research only; no commercial use, selling, reselling or redistribution; commercial
  licence or copyright purchase by email (chuankangkk1@gmail.com). English text authoritative, Chinese translation
  included; governing law PRC, protected under the Berne Convention and TRIPS. Copies of v1.4.1 and earlier
  obtained before 2026-12-11 keep the MIT terms
- `THIRD_PARTY_NOTICES.md`: SCIA's MIT notice for the OpenAPI example the demo is adapted from, SAF format rights
- SKILL.md `license` fields, README badges and licence sections updated

## 1.4.1 - 2026-12-11
- 4K result pictures: `saf_results.py check` reads the pixel size of every PNG/JPEG/BMP picture and fails below
  width 3840 (`--min-width`, 0 to skip), `--exact-4k` requires exactly 3840x2160, other aspect ratios are flagged;
  `results_plan.md` gives SCIA's high-resolution export settings (Save image to file, width 3840, anti-aliasing
  Super, legend on, 16:9 graphic window)
- `results-contours.md`: pictures are always SCIA's own drawings, never redrawn, so they match the official output;
  new 4K export section (from SCIA FAQ "Create high resolution pictures"), Picture gallery size
- OpenAPI checked call by call against SCIA's official notebook (scia-garage/open-api-adm-jupyter):
  `scia_openapi_demo.py` adds the ULS load combination the official example builds, waits 5 s after killing a
  stray SCIA process like the example, and states the SI units of the CSV values; `openapi.md` notes pythonnet
  3.0.5 / psutil 7.0 as pinned by SCIA and that API numbers are not SCIA pictures

## 1.4.0 - 2026-12-11
- New `saf_results.py` (scia-engineer, synced to scia-frame-model): result pictures (stress and displacement
  contours, 云图) for coursework and analysis jobs. `plan` reads a SAF model and writes `results_plan.md` (every
  picture with its SCIA tree path, ULS/SLS combination, value and display settings: 3D displacement, 3D stress,
  slab uz isobands, beam My, column N, reactions) and `results.yaml`, a form with the expected sum of reactions
  per load case already filled in; `check` compares the values copied from SCIA with the hand totals (2 %,
  self weight 6 %), the deflection limit (longest beam span between columns / 250, `--ratio`) and the picture
  files, and exits 1 while anything is missing or fails. `--uls` / `--sls` pick other combinations,
  `--scia-version` (19 to 26, 2027) adapts the menu note to the classic or the new interface
- New reference `results-contours.md`: which picture for which brief, settings that make contours readable
  (isobands, legend, deformed shape), sigma_x vs sigma_E for concrete, saving pictures (Save image to file,
  Picture gallery, Results picture generator), hand checks, SCIA 19.1 to 2027 notes
- SKILL.md of both skills, `coursework-workflow.md` (results step and delivery checklist) and the READMEs
  point to the new step; tests cover plan and check

## 1.3.0 - 2026-12-09
- Review fixes: `cad_extract.py` quotes the DXFOUT file name in the AutoCAD Core Console script, so an ASCII
  temp path with spaces (`C:\Users\John Smith\...`) no longer cuts the file name; `frame_builder.py`
  `supports: {at: ...}` without `type` now uses `defaults.support` like the implicit default instead of always
  Fixed; `saf_preview.py --4k` is always exactly 3840x2160 (a larger `--dpi` no longer changes the size) and
  `--dpi` must be positive
- tests: support type from defaults; cad_extract prefers DOTE over noisy AXIS, skips elevation clusters and
  never repeats an existing grid label
- `frame_builder.py`: `supports: none` (or `false` / `[]` / `{at: none}`) now skips supports instead of falling
  back to fixed column bases; `columns: {at: main}` (or `{x, y, main_only: true}`) and `slabs: {outline: main}`
  use only the main `grids.x` / `grids.y` lines and skip `extra_x` / `extra_y` auxiliary lines; grid references
  split cleanly on fractional axis labels such as `1/2/C`
- `cad_extract.py`: prefer pure axis-line layers (e.g. TArch `DOTE` / `轴线`) over noisy `AXIS` layers when
  both exist, drop non-plan elevation/section single-line clusters, show detected plan titles and sizes in the
  plan list, never generate duplicate fallback grid labels, skip short unlabeled partition lines by default
  (`--keep-unlabeled` to keep), fix `--layers` tagging for `AXIS_TEXT`, print plan origin for CAD overlay, and
  fall back to local AutoCAD `accoreconsole.exe` on Windows when ODA File Converter is not installed (with
  ASCII temp directory fallback for non-ASCII Windows usernames)
- `saf_preview.py`: configure CJK fallback fonts so Chinese model names render cleanly instead of boxes;
  add `--dpi` and `--4k` (3840x2160 16:9 delivery overview sheet)
- `saf_to_dxf.py`: add `--offset X,Y` to align exported DXF geometry directly over an original CAD plan
- SCIA 24 real-world import verification (`scia-workflow.md`, `troubleshooting.md`, READMEs): verified SAF 2.0.0
  import in SCIA Engineer 24.0 (`File > Open from > SAF model`, 0 errors); documented why `Parametric` concrete
  sections appear under `Ignored` with `NotMapped (0)` in the SAF exchange dialog and recommended concave slab
  outlines for boundary-touching stair voids
- `saf_check.py` (and preview, report, DXF, diff that read through it): node, member and load case names
  stored as numbers (1, 2.0) by other exporters now match the '1;2' text in Nodes; before, every member
  was reported as "nodes not found"
- `saf_writer.py`: automatic names skip names given by hand (node N2 given, next automatic is N3, not a
  duplicate error)
- `cad_extract.py`: a block that cannot be exploded is reported instead of silently dropped (bandit B112)
- SCIA 24, 25, 26: version table (SAF read range, menu path, .esa only opens in the same or newer version),
  latest builds and registry keys in setup-and-licences.md, troubleshooting rows for a too-new .esa
- `scia_openapi_demo.py`: `--scia-version` accepts 24, 24.0, 26 ...; without it the newest installed SCIA is
  used; `--list-versions`; DLLs missing in some versions are skipped with a note instead of failing
- `saf_preview.py`: the Z label of the 3D view no longer covers the first plan; plans get X/Y labels
- `cad_extract.py`: grid labels stored as block attributes, labels and bubbles on layer 0 inside blocks,
  warning for 天正 proxy objects, warning when bay sizes do not look like mm
- new: `scia-frame-model/scripts/cad_extract.py` reads a DXF/DWG floor plan (Chinese and AIA layer names,
  blocks exploded, several plans per sheet) into grid lines, columns snapped to grid points and a draft
  params.yaml with every guess under `todo`; DWG through the ODA File Converter; ezdxf is optional
- frame-model skill: "model-only jobs" section (deliver .esa in the client's version, architectural vs
  structural drawings, GB to EN material mapping, no loads unless agreed)
- interop: an architectural .rvt needs Revit itself, export plans to DWG or the model to IFC; DWG route
  points to cad_extract.py; SCIA 24 listed with the versions that read SAF 2.0.0
- CI: actions/checkout 7.0.1 and actions/setup-python 7.1.0, still pinned to commit SHAs
- Dependabot keeps requirement floors (`increase-if-necessary`) so Python 3.9 keeps installing
- README (both languages): 3.12 is the main tested version, other Pythons pass CI without guarantee

## 1.2.0 - 2026-12-09
- SCIA versions: `--saf-version 1.0.5` (and `saf_version:` in params.yaml) writes the legacy format for
  SCIA Engineer 19.1, 20.0 and 21.0; SAF 2.0.0 stays the default for 21.1 and later; 2.2.0 is refused because
  SCIA does not import it. `saf_check.py` warns about legacy and too-new files
- reading files from other exporters: headers matched regardless of case and spacing, imperial units converted
  to metric, members with only Begin node / End node, `V1.0.5` style versions, comma decimals
- security: Actions pinned to SHAs without persisted credentials (zizmor clean), Dependabot, bandit and
  pip-audit in CI, SECURITY.md; defusedxml against malicious xlsx; text starting with `=` is never written as
  a formula; batch folder names are safe on Windows (no `..`, CON, NUL), keep Chinese names and refuse
  duplicates instead of overwriting
- Windows only CI (SCIA is Windows only): Python 3.9 to 3.14, install scripts under PowerShell 7,
  Windows PowerShell 5.1 and Git Bash. macOS and Ubuntu jobs removed
- requirements: openpyxl 3.1.2+, PyYAML 6.0.1+ (older ones have no wheels for Python 3.12), defusedxml

## 1.1.0 - 2026-12-09
- new: `saf_report.py` (take-off, mass, total vertical load per load case for the reaction check),
  `saf_to_dxf.py` (3D DXF R12, no dependencies), `saf_diff.py` (object-by-object comparison)
- frame builder: line loads on all / perimeter / interior beams of a level or along given lines,
  point loads on nodes
- fix: an area load's `on:` target was ignored because YAML 1.1 reads the bare key `on` as True,
  so every area load went on all slabs; `on`, `True` and `target` are now all accepted
- fix: extra beams are split at existing nodes on their line, hinges only on the outer ends
- Windows: console output never fails on non-ASCII names; batch works across drives;
  CSV written as UTF-8; `install.ps1` returns exit code 0 on success under PowerShell 7 and
  Windows PowerShell 5.1; `.gitattributes` keeps LF in scripts and CRLF in `install.ps1`
- CI: Windows (Python 3.9, 3.10, 3.13), Ubuntu (3.10, 3.13), macOS (3.13); install scripts tested on
  all three systems; shared-script sync and version consistency checked. Python 3.9 is no longer
  tested on Ubuntu because GitHub's Ubuntu 26.04 image does not provide it

## 1.0.0 - 2026-12-08
- `scia-engineer` skill: SAF 2.0.0 writer (headers from the official example), checker, PNG preview,
  OpenAPI/ADM demo, references (SAF columns and annexes, import routes, workflow in SCIA, Eurocode
  loads, troubleshooting, setup and licences)
- `scia-frame-model` skill: params.yaml -> SAF frame builder (grids, storeys, columns, beams with
  excluded regions, extra/cantilever beams with auto split and hinges, slabs with openings, sloped
  roofs, walls, supports, loads, EN or linear combinations), batch runs and variants
- install.sh / install.ps1 for Claude Code, Codex, Cursor, Copilot, Gemini CLI, OpenCode;
  Claude Code plugin marketplace; CI on Linux, Windows, macOS
