---
name: scia-engineer
description: All-round SCIA Engineer assistant for structural models. Builds analysis models as SAF (Structural Analysis Format) xlsx files with Python, validates and previews SAF files without SCIA, picks the right import route (SAF, IFC, SCIA AutoConverter, Revit link, DWG, XML), sets up load cases and Eurocode combinations, explains the steps inside SCIA (check structure, mesh, calculate, results, concrete and steel checks, report), drives SCIA through the OpenAPI/ADM from Python, and covers licences, versions and system requirements. Use when the user mentions SCIA, SCIA Engineer, Nemetschek SCIA, SAF, saf.guide, .esa files, structural analysis model, FEM model of a building, result pictures, stress or displacement contours, beam/column/slab model, load combinations EN 1990, or asks in Chinese about SCIA建模, 结构建模, 有限元建模, SAF文件, 导入SCIA, 荷载组合, 内力计算, 配筋验算, 受力分析, 云图, 位移云图, 应力云图.
license: LicenseRef-Non-Commercial (see LICENSE)
compatibility: Windows, Python 3.9+ (3.12 recommended) with openpyxl and PyYAML (matplotlib optional for previews). Writes SAF 2.0.0 for SCIA Engineer 21.1 and later, SAF 1.0.5 for SCIA 19.1 to 21.0; reads SAF 1.0.5 to 2.2.0. scia_openapi_demo.py needs Windows, SCIA Engineer and pythonnet.
metadata:
  author: "1837620622"
  version: "1.6.0"
  saf-version: "2.0.0"
---

# SCIA Engineer

Work from files and scripts, not from clicking. The default path is: parameters -> SAF xlsx
-> check -> preview -> open in SCIA -> finish (mesh, calculate, check, report) in SCIA.

## 1. Pick the route first

| What the user has | Route | Read |
| --- | --- | --- |
| Hand sketch, PDF/CAD plan, grid dimensions, a coursework brief | Write a SAF with `scripts/saf_writer.py` (or the `scia-frame-model` skill for grid buildings) | references/saf-format.md |
| DWG/DXF plans (with or without a Revit model) | Use the `scia-frame-model` skill: its `cad_extract.py` -> draft params.yaml -> `frame_builder.py` | references/interop.md |
| Revit model with structural columns, beams, floors (analytical model) | Free CADS Revit-SCIA link, Revit and SCIA on one Windows PC | references/interop.md |
| IFC from any BIM tool | SCIA AutoConverter (IFC -> SAF) or File > Import IFC in SCIA | references/interop.md |
| An existing SAF / exported model to review | `scripts/saf_check.py`, `saf_preview.py`, `saf_report.py`, `saf_to_dxf.py` | this file, section 4 |
| Two versions of a model, or several students' models | `scripts/saf_diff.py` | this file, section 4 |
| Needs numbers (internal forces, deflections) from a script | SCIA OpenAPI + ADM via pythonnet, `scripts/scia_openapi_demo.py` | references/openapi.md |
| Needs stress/displacement contours (云图, 受力分析) for a report | `scripts/saf_results.py plan` -> pictures in SCIA -> `saf_results.py check` | references/results-contours.md |
| Wants to learn / do it by hand in SCIA | Step list in references/scia-workflow.md | references/scia-workflow.md |

Ask only for what changes the model: geometry (grid, levels), sections and materials, supports,
loads and code, and which SCIA version the result must open in (student files do not open in a
commercial licence). Everything else: assume, and list each assumption as a TODO in the delivery.

## 2. Write a SAF file

Run the commands in this file from the skill directory (the folder holding this SKILL.md); all paths
are relative to it.

```python
import sys; sys.path.insert(0, "<skill dir>/scripts")
from saf_writer import SafModel
m = SafModel("Office block", national_code="EC-Standard-EN")
m.add_material("C30/37", "Concrete", "C30/37")          # leave E, G, density empty: SCIA library values
m.add_rect_section("C500", "C30/37", h_mm=500, b_mm=500)
m.add_material("S355", "Steel", "S355")
m.add_manufactured_section("HEB300", "S355", "HEB300", form_code=1)
a = m.node(0, 0, 0); b = m.node(0, 0, 4.2)              # metres, nodes merge within 1 mm
m.add_member(a, b, "C500", member_type="Column")
m.add_surface([(0,0,4.2), (6,0,4.2), (6,6,4.2), (0,6,4.2)], "C30/37", thickness_mm=200)
m.add_point_support(a, "Fixed")
m.add_load_group("LG1", "Permanent"); m.add_load_case("SW", "LG1", "Permanent", "Self weight")
m.save("model_saf.xlsx")
```

Rules the writer enforces (and you must keep when editing SAF by hand):
- metres for coordinates, millimetres for section sizes and thickness, kN units, gravity is -Z
- unique names per sheet, every reference points to an existing name
- 2D members flat, at least 3 distinct corners, edges = one `Line` per corner
- headers come from `assets/saf-2.0.0-headers.json` (official SAF 2.0.0 example); never invent a column
- combinations: own factors (`category="ULS"`) or let SCIA apply the code
  (`national_standard="EN-ULS (STR/GEO) Set B"`, factors None)

`python scripts/saf_writer.py --demo demo.xlsx` writes a small frame to compare against.

## 3. Open it in SCIA

File > Open from > SAF model (SCIA help, no extra licence module needed for SAF, IFC, DWG, XML).
Then in SCIA: Check structure data, Connect members/nodes, Mesh, Linear calculation, Results.
Details, the order of steps and what to screenshot for a report: references/scia-workflow.md.
Errors on import: references/troubleshooting.md.
Use the SCIA version asked in section 1; ask once there, not again here. 21.1 and later (21.1, 22, 22.1, 24, 25, 26, 2027): the default SAF 2.0.0. 19.1, 20.0, 21.0:
`SafModel(..., saf_version="1.0.5")` or `--saf-version 1.0.5` (best effort, import a small model first).
Never write SAF 2.2.0, SCIA does not import it.

| SCIA Engineer | Reads SAF | Write with | Notes |
| --- | --- | --- | --- |
| 24 (24.0.x) | 1.0.5 to 2.1.0 | default 2.0.0 | classic UI; File > Open from > SAF model |
| 25 (25.0.x) | 1.0.5 to 2.1.0 | default 2.0.0 | same menu path |
| 26 / 2026 (26.0.x) | 1.0.5 to 2.1.0 | default 2.0.0 | new UI, same menu path (SCIA help 26.0) |

A .esa opens only in the version that saved it or a newer one (24 -> 25 -> 26, never back). When the
client runs 24, finish and save the .esa in 24; a SAF opens in all three.

## 4. Check before delivering

```
python scripts/saf_check.py model_saf.xlsx          # errors -> exit 1, warnings, quantities
python scripts/saf_preview.py model_saf.xlsx        # PNG: 3D view + one plan per storey (--labels, --4k, --view plan|elevation|iso)
python scripts/saf_report.py model_saf.xlsx         # take-off (m, m2, m3, t) + total load per load case
python scripts/saf_to_dxf.py model_saf.xlsx         # 3D DXF to overlay on the client's CAD plans
python scripts/saf_diff.py a_saf.xlsx b_saf.xlsx    # what differs between two models (variants, students)
python scripts/saf_results.py plan model_saf.xlsx   # result pictures to take in SCIA + results.yaml form
python scripts/saf_results.py check model_saf.xlsx results.yaml   # SCIA values vs hand totals, limits, gaps
```
Fix every error. Read every warning: floating nodes or members not connected to a support mean a
mechanism in SCIA. Compare the preview and the quantities (member length per section, slab area
per thickness) with the drawing. `saf_check.py` prints the 2D member area both gross (member
polygons before openings) and net (openings subtracted), and reports
`surface_area_gross_m2_by_thickness_mm`, `surface_area_net_m2_by_thickness_mm` and
`openings_area_m2_by_thickness_mm`; `saf_report.py` uses the net area for volume, mass, self weight
and surface loads and lists both columns. `saf_preview.py` registers the bundled Source Han Sans SC Regular font
(`skills/scia-engineer/assets/fonts/SourceHanSansSC-Regular.otf`, SIL OFL 1.1; the scia-frame-model
copy finds it in the sibling skill) with matplotlib and puts it first in `font.sans-serif`, followed by
the system CJK fallback chain (Windows, macOS and Linux names, including Noto Sans CJK regional files)
and DejaVu Sans, so Chinese titles and `--labels` member names render on machines with no Chinese font
installed. Before saving it checks every drawn character against the resolved font chain and lists
missing ones on stderr (`字体缺少以下字形，这些字符无法渲染: …`), keeping matplotlib's own glyph
warning; only when no Chinese-capable font (bundled or system) is available does it print the
`no Chinese-capable font found` note. `--view sheet|iso|plan|elevation` picks the
3D + plans sheet (default; `--4k` writes the 3840x2160 version), the isometric view alone, the storey
plans alone or the X-Z / Y-Z elevations. Plans and elevations are drawn at true geometry with an equal
scale on both axes and share one fixed metres-per-inch, so switching view does not change the scale;
the 3D view is orthographic with the X:Y:Z box proportions of the model. The palette is Okabe-Ito
colour-blind safe and fixed per member type, with solid/dashed lines and /// and xxx hatches so
columns, beams, slabs and openings still differ in black and white, and the same model gives identical
PNGs every time. `--labels` writes member names (3D and elevation) and leaves out a name that would
overlap an earlier one or leave the canvas (the count is printed); on the 4K sheet the label size
scales with the canvas (27 px, 8.1 pt at 3840 px). On macOS/Linux this is the only check before the file reaches a
Windows PC with SCIA; the free online SAF viewer of SCIA AutoConverter is a second check.
After calculating in SCIA, the sum of vertical reactions per load case must equal minus the totals
`saf_report.py` prints; a big difference means a load on the wrong element or a missing one.

## 5. Results pictures (contours, 云图)

Coursework nearly always wants a 3D displacement and a 3D stress picture, slab deflection isobands and
internal force diagrams with the extreme values. `saf_results.py plan` lists each picture with its SCIA
tree path, result case and settings, and writes `results.yaml` with the expected reaction sums. Take
the pictures in SCIA (SCIA's own drawings, Save image to file at width 3840 for 4K, never redrawn), copy the values from SCIA into the form, run `check`. Never write a number SCIA
did not give, never call a failed deflection acceptable. Details and version notes:
references/results-contours.md.

## 6. Loads and code

Self weight is its own load case (`Self weight` load type, SCIA computes it). Area loads go on 2D
members, line loads on members. Typical EN values, psi factors and the combination rules are in
references/loads-eurocode.md. State the code, the categories and the values in the delivery.

## 7. Scripting SCIA itself (Windows)

`scripts/scia_openapi_demo.py --scia-version 24` (or 25, 26; default the newest installed, `--list-versions` to see them) builds a beam in the ADM, runs SCIA, calculates
and writes internal forces to CSV (adapted from SCIA's MIT-licensed scia-garage example).
Read references/openapi.md before extending it.

## 8. Licences and setup

Windows only (2027: Windows 11 64-bit or Server 2025; 2026 also Windows 10). Minimum 16 GB RAM,
32 GB recommended for large models. Student licence: free, one year, renewable, non-commercial,
results carry a Student version mark and student projects do not open in a commercial licence.
More: references/setup-and-licences.md.

## Deliver

- the SAF xlsx (and the .esa when the work was finished in SCIA), the preview PNG, the check report
- for analysis jobs: `results_plan.md`, `results.yaml`, the SCIA pictures and the passing `saf_results.py check` output
- a short list of assumptions and TODOs (sections, grades, loads, levels the user did not give)
- never claim the model was calculated or checked in SCIA unless it was
