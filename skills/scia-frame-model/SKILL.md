---
name: scia-frame-model
description: Turns building drawings, hand sketches, Revit/CAD screenshots or a coursework brief of a grid-based frame (concrete or steel columns, beams, slabs, atrium voids, sloped roofs, cantilevers, walls) into a SCIA Engineer model through one YAML parameter file and a SAF xlsx, with checks, PNG previews and batch runs for many variants or many students. Use for structural coursework (课设, 课程设计, 毕业设计), commercial or office frames, "build this building in SCIA", 框架结构建模, 批量建模, 轴网建模, 学生作业建模, several similar models, structural analysis with stress/displacement contours (受力分析, 云图), or any request to model a regular grid building in SCIA, Dlubal, SOFiSTiK or another SAF-capable program.
license: LicenseRef-Non-Commercial (see LICENSE)
compatibility: Windows, Python 3.9+ (3.12 recommended) with openpyxl and PyYAML (matplotlib optional for previews). Output is SAF 2.0.0 for SCIA Engineer 21.1 and later, or SAF 1.0.5 with --saf-version 1.0.5 for SCIA 19.1 to 21.0.
metadata:
  author: "1837620622"
  version: "1.6.1"
  saf-version: "2.0.0"
---

# Grid frame -> SCIA model (one YAML, one command)

For a free-form structure or anything not on a grid, use the `scia-engineer` skill and write the
SAF with `saf_writer.py` directly. This skill is for grid buildings, alone or in batches.

## Workflow

1. **Read the drawings into numbers.** With a CAD plan (DWG/DXF), start with
   `python scripts/cad_extract.py plan.dxf --layers`, then `cad_extract.py plan.dxf` to list the plans
   in model space and `cad_extract.py plan.dxf --plan N -o params.yaml` for a draft: grid labels and
   coordinates (prefers pure TArch axis layers like `DOTE` over noisy `AXIS`, drops short unlabeled
   partition lines unless `--keep-unlabeled` is given), columns snapped to grid points, column sizes,
   off-grid columns as TODO. DWG uses the free ODA File Converter or a local Windows AutoCAD
   `accoreconsole.exe` fallback (otherwise save as DXF in CAD first). A Revit .rvt cannot be read by a script:
   ask for the plans as DWG or an IFC (import routes: the scia-engineer skill, its interop reference).
   Then, from the drawings by hand: Grid labels and spacings in both directions, storey levels,
   where columns stop, voids/atriums, roof shape, cantilevers, wall lines. Check sums: the spacings
   must add up to the overall dimensions on the drawing. When two dimensions on the drawings
   disagree, do not pick one silently: put both in `todo` and ask the user which one wins.
2. **Write `params.yaml`.** Start from `assets/params.example.yaml`
   (`python scripts/frame_builder.py --print-example > params.yaml`). Format: references/params-format.md.
   Values the user did not give (sections, concrete grade, levels, loads) go in as clear assumptions
   and each one gets a line under `todo`.
3. **Build and check.**
   `python scripts/frame_builder.py params.yaml --preview`
   writes `out/<name>_saf.xlsx`, `out/<name>_saf_preview.png` and prints the check report (errors,
   warnings, member length per section, slab area per thickness). The check loop is:
   `frame_builder.py` -> `saf_check.py` with 0 errors -> look at the preview against the drawing ->
   `saf_report.py` totals kept with the delivery. The preview uses the bundled Source Han Sans SC font
   (shared with the `scia-engineer` skill, SIL OFL 1.1), so Chinese names render even with no Chinese
   system font installed; a character the font lacks is listed on stderr. Zero errors before delivering; read each warning
   and either fix it or explain it in the delivery. `python scripts/saf_report.py out/<name>_saf.xlsx`
   gives volumes and the total load per load case; `saf_to_dxf.py --mm --offset X,Y` gives a DXF aligned
   directly over the original CAD plan coordinates.
4. **Open in SCIA** (Windows): File > Open from > SAF model, then Check structure data, Connect
   members/nodes, mesh, calculate. Steps and screenshots: references/coursework-workflow.md.
5. **Results pictures** (when the job includes analysis, 受力分析/云图): `python scripts/saf_results.py plan out/<name>_saf.xlsx`,
   take the listed pictures in SCIA, fill `results.yaml` from SCIA, `saf_results.py check`. Settings and version notes:
   references/results-contours.md. `saf_results.py check` exits 1 while any value or picture is still
   missing or fails; the job is passed only when it exits 0.
6. **Deliver** the xlsx (+ .esa if finished in SCIA), the preview, and the TODO list.

## Many models (a class, variants)

```
jobs/base.yaml                 # the shared building
jobs/student-01/params.yaml    # extends: ../base.yaml + only what differs
python scripts/batch.py jobs/ --preview
```
or generate the job folders from one list:
`python scripts/batch.py --variants base.yaml variants.yaml -o jobs/` (variants.yaml = list of
`{name: ..., <overrides>}`). `extends` merges dictionaries and replaces lists. Every job is built and
checked, failures do not stop the run, `jobs/batch_summary.md` and `.csv` list them all.
Time goes into reading each drawing correctly and opening each model in SCIA; generation itself
takes seconds, so quote and plan by drawings, not by files.

## What the builder does

- columns on every grid point of a rule (`all`, `main` excluding `extra_x`/`extra_y`, a region, or a list),
  minus excluded points/regions, split at each storey in between
- beams along grid lines between column points of a level, skipping segments inside `except`
  regions (atrium), optional `within`, `directions`, `also_at`
- extra beams anywhere (cantilevers, secondary beams, hinged ends) from grid points with offsets
- slabs from a region or a polygon with openings; existing nodes on slab edges are added to the
  outline so beams and slab share nodes
- sloped/flat roof plates and walls from 3D corner points
- fixed or hinged supports at column bases, at listed points, or omitted with `supports: none` (geometry-only models)
- self weight; area loads on chosen slabs/roofs; line loads on all, perimeter or interior beams of
  a level or along given lines (facade walls, cladding); point loads on nodes (plant, hung loads);
  EN combinations generated by SCIA (`en`) or linear 1.35G + 1.5Q (`linear`)

## Scripts

| Script | Job |
| --- | --- |
| scripts/cad_extract.py | DXF/DWG floor plan -> grid lines, columns, draft params.yaml |
| scripts/frame_builder.py | params.yaml -> SAF xlsx + report (+ PNG) |
| scripts/batch.py | many jobs, variants, summary table |
| scripts/saf_writer.py | SAF writer library (same as in scia-engineer) |
| scripts/saf_check.py | validate/summarise any SAF xlsx |
| scripts/saf_preview.py | PNG preview of any SAF xlsx (bundled Source Han Sans SC font) |
| scripts/saf_report.py | take-off and total load per load case (hand check of reactions) |
| scripts/saf_to_dxf.py | 3D DXF of the model to overlay on the drawings in CAD |
| scripts/saf_results.py | result pictures to take in SCIA (contours) and a check of the SCIA values |
| scripts/saf_diff.py | differences between two SAF files (variants, students' models) |

All scripts print `--help`. Errors name the YAML key to fix.

## Model-only jobs (只做模型)

When the client asks for "the model only" in a given SCIA version (for example 24):
- Deliverable is the `.esa` saved in exactly that version, plus the SAF xlsx and the preview. A newer
  SCIA saves files the older one cannot open, so finish it on a PC with that version installed.
  SCIA 24 (and 21.1 to 26) reads the default SAF 2.0.0; no flag needed.
- "Model" means geometry, sections, materials and supports. Loads and combinations only when the
  client says so; otherwise leave `loads` out (and set `supports: none` if supports are also excluded)
  and say so in the delivery.
- Architectural drawings (建筑图) show walls and rooms, not the structure. Take columns and grids from
  the plans, beams from the structural drawings (结构图/梁平法) when there are any; when there are
  none, every beam and section is an assumption and goes under `todo`.
- Drawings from China use GB grades (C30, HRB400, Q355). Model with the nearest EN class and list the
  mapping in `todo` (GB Cxx is a cube strength: C30 -> C25/30; Q355 -> S355).
- In SCIA after opening: Check structure data, Connect members/nodes, save as .esa. Calculation is
  not part of a model-only job unless agreed.

## Rules

- Run the commands in this file from the skill directory (the folder holding this SKILL.md).
- Lengths in the YAML are millimetres; the SAF gets metres. Loads: area kN/m2, line kN/m, point kN;
  gravity (vertical, downwards) negative.
- Do not present an assumed value as read from the drawings: anything not on the drawings is an
  explicit assumption listed in `todo` and in the delivery message; when two drawings contradict
  each other, stop and ask the user (step 1).
- Never claim a model was calculated or passed in SCIA before it was actually calculated and
  checked in SCIA (see step 3).
- Student licence output is for education only and does not open in commercial SCIA; ask which
  SCIA version and licence the model has to open in before finishing it in SCIA.
- SCIA 21.1 and later read the default SAF 2.0.0; for SCIA 19.1, 20.0 or 21.0 add `--saf-version 1.0.5`
  (frame_builder.py and batch.py) or `saf_version: 1.0.5` in params.yaml.
