---
name: scia-frame-model
description: Turns building drawings, hand sketches, Revit/CAD screenshots or a coursework brief of a grid-based frame (concrete or steel columns, beams, slabs, atrium voids, sloped roofs, cantilevers, walls) into a SCIA Engineer model through one YAML parameter file and a SAF xlsx, with checks, PNG previews and batch runs for many variants or many students. Use for structural coursework (课设, 课程设计, 毕业设计), commercial or office frames, "build this building in SCIA", 框架结构建模, 批量建模, 轴网建模, 学生作业建模, several similar models, or any request to model a regular grid building in SCIA, Dlubal, SOFiSTiK or another SAF-capable program.
license: MIT
compatibility: Python 3.9+ with openpyxl and PyYAML (matplotlib optional for previews). Output opens in SCIA Engineer (Windows) and other SAF-capable software; generation runs on any OS.
metadata:
  author: "1837620622"
  version: "1.0.0"
  saf-version: "2.0.0"
---

# Grid frame -> SCIA model (one YAML, one command)

For a free-form structure or anything not on a grid, use the `scia-engineer` skill and write the
SAF with `saf_writer.py` directly. This skill is for grid buildings, alone or in batches.

## Workflow

1. **Read the drawings into numbers.** Grid labels and spacings in both directions, storey levels,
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
   warnings, member length per section, slab area per thickness). Zero errors before delivering;
   look at the preview against the drawing; read each warning.
4. **Open in SCIA** (Windows): File > Open from > SAF model, then Check structure data, Connect
   members/nodes, mesh, calculate. Steps and screenshots: references/coursework-workflow.md.
5. **Deliver** the xlsx (+ .esa if finished in SCIA), the preview, and the TODO list.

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

- columns on every grid point of a rule (all, a region, a list), minus excluded points/regions,
  split at each storey in between
- beams along grid lines between column points of a level, skipping segments inside `except`
  regions (atrium), optional `within`, `directions`, `also_at`
- extra beams anywhere (cantilevers, secondary beams, hinged ends) from grid points with offsets
- slabs from a region or a polygon with openings; existing nodes on slab edges are added to the
  outline so beams and slab share nodes
- sloped/flat roof plates and walls from 3D corner points
- fixed or hinged supports at column bases, or at listed points
- self weight, permanent and variable area loads on chosen slabs/roofs, EN combinations generated
  by SCIA (`en`) or linear 1.35G + 1.5Q (`linear`)

## Scripts

| Script | Job |
| --- | --- |
| scripts/frame_builder.py | params.yaml -> SAF xlsx + report (+ PNG) |
| scripts/batch.py | many jobs, variants, summary table |
| scripts/saf_writer.py | SAF writer library (same as in scia-engineer) |
| scripts/saf_check.py | validate/summarise any SAF xlsx |
| scripts/saf_preview.py | PNG preview of any SAF xlsx |

All scripts print `--help`. Errors name the YAML key to fix.

## Rules

- Lengths in the YAML are millimetres; the SAF gets metres. Loads in kN/m2, gravity negative.
- Never invent dimensions: every assumed value is in `todo` and in the delivery message.
- Student licence output is for education only and does not open in commercial SCIA; ask which
  SCIA version and licence the model has to open in before finishing it in SCIA.
