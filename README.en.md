<div align="center">

# SCIA Engineer Skills

**Let your AI coding agent build structural models for SCIA Engineer**

English | [简体中文](README.md)

[![CI](https://github.com/1837620622/scia-engineer-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/1837620622/scia-engineer-skills/actions/workflows/ci.yml)
[![Version](https://img.shields.io/badge/version-1.6.0-informational)](CHANGELOG.md)
[![License: Non-Commercial](https://img.shields.io/badge/License-Non--Commercial-red.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-spec%20compliant-blue)](https://agentskills.io/specification)
[![SAF](https://img.shields.io/badge/SAF-2.0.0-orange)](https://www.saf.guide)
![Python](https://img.shields.io/badge/python-3.12%20recommended%20%7C%203.9%2B-blue)
![Windows](https://img.shields.io/badge/platform-Windows-0078D6)

</div>

Skills that follow the open [Agent Skills specification](https://agentskills.io/specification), so they work in Claude Code, Codex, Cursor, GitHub Copilot, Gemini CLI, OpenCode and any other agent that reads `SKILL.md`.

The idea: **don't click through SCIA**. Turn drawings into parameters, generate a [SAF](https://www.saf.guide) file (Structural Analysis Format, the open Excel-based exchange format managed by SCIA) with Python, open it in SCIA Engineer with `File > Open from > SAF model`, then mesh, calculate and check. The same SAF also opens in Dlubal, SOFiSTiK, AxisVM, FEM-Design, RISA and other SAF-capable programs.

<div align="center">
<img src="docs/example-frame-preview.png" alt="Example frame preview" width="95%">
<br><sub>Two-storey frame from <code>skills/scia-frame-model/assets/params.example.yaml</code>: atrium void, sloped roof, cantilever balcony. Preview drawn without opening SCIA</sub>

<img src="docs/steel-hall-preview.png" alt="Steel portal hall preview" width="80%">
<br><sub>Steel portal hall preview from <code>examples/steel-portal-hall.yaml</code></sub>
</div>

## What problem it solves

Building a frame in SCIA means drawing grids, placing columns, beams and slabs, deleting members and slabs at the atrium, adding sloped roofs, cantilevers, walls, supports and load combinations — a few hundred clicks per building. In a class project eight students get the same building with only storey heights and spans changed, and it gets built eight times. Manual modelling also drifts from the drawings: node, member and slab counts, missing sections or materials, all checked by counting backwards.

This repository writes the whole building as one `params.yaml` and lets scripts produce and self-check the SAF: grids, storeys, columns, beams (with atrium exclusions), cantilever and secondary beams, slab openings, sloped roofs, walls, supports, loads and EN combinations all live in the parameters. The builder emits a check report and a PNG preview; after opening in SCIA, running Check and calculating, `results.yaml` closes the loop.

Read this before starting:

- SCIA Engineer is Windows only. Generating and checking SAF is plain Python and usually runs on macOS or Linux, without guarantee; opening the model, calculating and producing result pictures still happen in SCIA on Windows.
- The live import check was done in **SCIA Engineer 24.0** (SAF 2.0.0, 0 errors, node / member / surface / parametric section counts identical). Other versions have not been tested live, so always run Check structure data and Connect members/nodes in the target version before delivering.
- The scripts produce analysis-model geometry and input data, **not a structural design**. Sections, materials and loads must be confirmed by a qualified engineer and results checked by hand.
- Stress and displacement contour pictures are exported natively by SCIA. The scripts only plan and check them; they neither calculate in place of SCIA nor redraw a contour.

## Workflow

```mermaid
flowchart TB
    D["Drawings / sketch / coursework brief<br/>DWG · DXF · spoken dimensions"] --> C["cad_extract.py (optional)<br/>grids and columns from a floor plan → draft params.yaml"]
    D --> P["params.yaml: one file describes the building<br/>grids · storeys · columns · beams · slab openings · sloped roof · walls · supports · loads · EN combos"]
    C --> P
    P --> B["frame_builder.py / batch.py<br/>generate SAF .xlsx (2.0.0 by default, legacy --saf-version 1.0.5)<br/>+ check report + PNG preview"]
    B --> V["Local wrap-up<br/>saf_check.py validation · saf_preview.py 4K overview<br/>saf_report.py take-off and loads · saf_to_dxf.py · saf_diff.py"]
    B --> Q["SCIA Engineer on Windows<br/>File > Open from > SAF model<br/>Check structure data → Connect members/nodes → mesh → calculate"]
    Q --> R["saf_results.py<br/>plan gives the pictures to take → take them in SCIA → check against results.yaml<br/>verifies screenshot width (4K)"]
```

The scripts do not calculate in place of SCIA: `saf_results.py plan` only lists the contour pictures to take (tree path, combination, value, settings). After SCIA calculates, fill `results.yaml` from its output and `check` compares item by item.

## Skills

| Skill | For | Highlights |
| --- | --- | --- |
| [`scia-engineer`](skills/scia-engineer/SKILL.md) | Everything SCIA | SAF writer library, SAF validator, PNG preview, take-off and load totals per load case (reaction check), 3D DXF export, model-to-model diff, stress/displacement contour plan and result check (3D displacement, 3D stress, slab deflection, beam/column forces, reactions), import route choice (SAF / IFC / AutoConverter / Revit link / DWG / XML), Eurocode loads and combinations, the workflow inside SCIA, OpenAPI + ADM from Python, licences and system requirements |
| [`scia-frame-model`](skills/scia-frame-model/SKILL.md) | Grid buildings, CAD extraction, coursework, batches | `cad_extract.py` reads DWG/DXF plans (including TArch layers, ODA or local Windows AutoCAD fallback) into draft `params.yaml`; one YAML per building: main/auxiliary grids (`at: main`, fractional labels), storeys, columns, beams (with atrium exclusions), cantilever/secondary beams (auto split, hinges), slabs with openings or concave outlines, sloped roofs, walls, supports (or `supports: none` for geometry-only models), area/line/point loads, EN combinations; many variants in one run |

## Quick start

```bash
git clone https://github.com/1837620622/scia-engineer-skills.git
cd scia-engineer-skills
python -m pip install -r requirements.txt

# 1. build the example frame, with a check report and a preview
python skills/scia-frame-model/scripts/frame_builder.py skills/scia-frame-model/assets/params.example.yaml --preview

# 2. check any SAF file (your own, or exported from SCIA / Revit / AutoConverter)
python skills/scia-engineer/scripts/saf_check.py skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx
# 4K delivery overview (3840x2160, 3D on the left, storey plans on the right; --labels scales with the canvas)
python skills/scia-engineer/scripts/saf_preview.py skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx --4k
# other views: --view plan (storey plans) | elevation (X-Z and Y-Z elevations) | iso (isometric); true geometry at one fixed scale

# 3. take-off and total load per load case, DXF for CAD overlay (use --mm --offset X,Y to align with drawing), diff of two models
python skills/scia-engineer/scripts/saf_report.py skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx
python skills/scia-engineer/scripts/saf_to_dxf.py skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx --mm
python skills/scia-engineer/scripts/saf_diff.py a_saf.xlsx b_saf.xlsx

# 4. stress/displacement contours: the pictures to take in SCIA (tree path, combination, value, settings),
#    then fill results.yaml from SCIA and check it against the hand totals
python skills/scia-engineer/scripts/saf_results.py plan skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx --scia-version 24
python skills/scia-engineer/scripts/saf_results.py check skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx skills/scia-frame-model/assets/out/results.yaml

# 5. extract grids and columns from a DWG/DXF floor plan into a draft params.yaml (optional: ezdxf)
python skills/scia-frame-model/scripts/cad_extract.py plan.dxf --plan 1 -o params.yaml

# 6. batch: one base building plus variants
python skills/scia-frame-model/scripts/batch.py --variants examples/variants/base.yaml examples/variants/variants.yaml -o jobs --preview
```

Copy the `*_saf.xlsx` to a Windows PC with SCIA Engineer, `File > Open from > SAF model`, then Check structure data, Connect members/nodes, mesh and calculate.

## Install for your agent

| Agent | User folder | Project folder |
| --- | --- | --- |
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| Codex | `~/.agents/skills/` | `.agents/skills/` |
| Cursor | `~/.agents/skills/` or `~/.cursor/skills/` | `.agents/skills/` or `.cursor/skills/` |
| GitHub Copilot | `~/.copilot/skills/` or `~/.agents/skills/` | `.github/skills/`, `.claude/skills/`, `.agents/skills/` |
| Gemini CLI | `~/.gemini/skills/` or `~/.agents/skills/` | `.gemini/skills/` or `.agents/skills/` |
| OpenCode | `~/.config/opencode/skills/`, also reads `~/.claude/skills/` and `~/.agents/skills/` | `.opencode/skills/` |

**One command** (default: `~/.claude/skills` and `~/.agents/skills`, which covers every agent above):

```powershell
.\install.ps1                                  # Windows (PowerShell 5.1 / 7)
.\install.ps1 -Targets claude,agents,gemini
.\install.ps1 -Project C:\work\my-proj
powershell -ExecutionPolicy Bypass -File .\install.ps1   # if Windows says running scripts is disabled; applies to this run only
```

```bash
./install.sh                       # Git Bash / WSL (macOS, Linux untested)
./install.sh claude gemini cursor  # only these
./install.sh --project ~/my-proj   # into one project
./install.sh --link                # symlinks, updated by git pull
```

**Claude Code plugin marketplace**:

```text
/plugin marketplace add 1837620622/scia-engineer-skills
/plugin install scia-engineer-skills@scia-engineer-skills
```

**skills CLI** (vercel-labs/skills, most agents): `npx skills add 1837620622/scia-engineer-skills`

**Manual**: copy the two folders under `skills/` into a folder from the table and restart the agent.

Then just ask, for example:

> Model this sketch in SCIA: 8 bays of 6 m one way, 4 bays of 7.2 m the other, three storeys of 3.9 m, an atrium between grids 4-6 and B-C with no slabs above ground
>
> Eight students have the same building with different storey heights and spans, make the eight SAF files

## SCIA versions

| SCIA Engineer | SAF to write | How |
| --- | --- | --- |
| 21.1, 22, 23, 24, 25, 26 and later | 2.0.0 (default) | nothing to add |
| 19.1, 20.0, 21.0 | 1.0.5 (legacy) | add `--saf-version 1.0.5`, or `saf_version: 1.0.5` in params.yaml |

- why 2.0.0: SCIA supports all of SAF 2.0.0 since 21.1 and lists 1.0.5 to 2.1.0 as its import range, so 2.0.0 sits in the middle and also opens in Dlubal, SOFiSTiK, AxisVM and FEM-Design
- no 2.2.0: SCIA does not import 2.2.0 yet; `saf_check.py` warns about such files
- the 1.0.5 mode drops the columns added after 1.0.5 according to the saf.guide release notes (eccentricities, areas, load vectors, National code); best effort, not tried on a real 19.x/20.x install, so import a small model first
- reading is wider: `saf_check`, `saf_report`, `saf_diff` and `saf_to_dxf` read SAF 1.0.5 to 2.2.0 from SCIA, Revit, AutoConverter or any other exporter, convert imperial units (ft, in, kip, psf) to metric, match headers regardless of case and spacing, and read members that only have Begin node / End node
- student and commercial licences read and write SAF the same way; only the licence terms and watermark differ
- result pictures (`saf_results.py`) work with every SCIA version: 19.1 to 25 classic interface (Main tree > Results), 26/2026 and 2027 new interface (Results workstation), same command names (3D displacement, 3D stress, Reactions, 1D internal forces, 2D displacement); `--scia-version` only changes where the menu note points. The script plans and checks; SCIA does the calculation and draws every picture (never redrawn, so they match the official output)
- 4K pictures: right-click > Save image to file, width 3840, anti-aliasing Super, graphic window at 16:9 for 3840x2160; `check` reads every picture's pixel size and fails below width 3840 (`--exact-4k` for exactly 3840x2160)

## What a params.yaml looks like

```yaml
name: Example frame 2 storeys
grids:
  x: {labels: "1-7", spacing: [6000]}
  y: {labels: {range: A-F, skip: [I, O]}, spacing: [6000, 6000, 4500, 6000, 6000]}
storeys:
  - {name: Base, level: 0}
  - {name: L1, level: 4500}
  - {name: Roof, level: 8700}
sections:
  - {name: COL500, shape: rect, h: 500, b: 500, material: C30/37}
  - {name: B300x650, shape: rect, h: 650, b: 300, material: C30/37}
defaults: {column_section: COL500, beam_section: B300x650, slab_thickness: 200}
columns: [{at: all, from: Base, to: Roof}]
beams:
  - {level: L1, except: [{x: [3, 5], y: [B, D]}]}    # no beams inside the atrium
  - {level: Roof}
slabs:
  - {level: L1, outline: all, openings: [{x: [3, 5], y: [B, D]}]}
loads:
  combinations: en                                   # SCIA applies EN 1990 factors
  cases:
    - {name: Q1, type: variable, load_type: Offices, value: -3.0, on: {level: L1}}
todo:
  - sections and concrete grade are assumptions
```

Full format: [params-format.md](skills/scia-frame-model/references/params-format.md). Steel hall example: [examples/steel-portal-hall.yaml](examples/steel-portal-hall.yaml).

## Use it as a Python library

```python
import sys; sys.path.insert(0, "skills/scia-engineer/scripts")
from saf_writer import SafModel

m = SafModel("Portal")
m.add_material("C30/37", "Concrete", "C30/37")
m.add_rect_section("C400", "C30/37", h_mm=400, b_mm=400)
a, b = m.node(0, 0, 0), m.node(0, 0, 3.6)       # metres, nodes merge within 1 mm
m.add_member(a, b, "C400", member_type="Column")
m.add_point_support(a, "Fixed")
m.save("portal_saf.xlsx")
```

## Chinese fonts and previews

- **Bundled font**: both skills share one copy of **Source Han Sans SC Regular** (Simplified Chinese sans-serif with Latin glyphs, SIL Open Font License 1.1) at `skills/scia-engineer/assets/fonts/SourceHanSansSC-Regular.otf` (16,529,832 bytes ≈ 15.8 MB, SHA-256 `f1d8611151880c6c336aabeac4640ef434fa13cbfbf1ffe82d0a71b2a5637256`), with the full `LICENSE.txt` (4,463 bytes) and a `README.md` covering provenance, hashes and coverage in the same folder. It comes from Adobe's official release `2.005R` (2025-06-18), asset `09_SourceHanSansSC.zip` (official SHA-256 `ef7364f7ac2564be1ae9c1d74276de2653fe38b73449070398c4fc0b7e032ff1`). The plugin source is `./` and the install scripts put both skills side by side, so the same `saf_preview.py` in `scia-frame-model` finds the font in the sibling `scia-engineer/assets/fonts/`.
- **Default font**: at import `saf_preview.py` registers the bundled font with `matplotlib.font_manager.fontManager.addfont()` and puts `Source Han Sans SC` first in `font.sans-serif`, followed by the existing system CJK fallback chain (Windows / macOS / Linux names) and `DejaVu Sans`. Source Han includes Latin glyphs, so Chinese and Latin share one font and baseline and previews render correctly on machines with no Chinese fonts installed. Only the Regular weight is bundled; the 4K overview title also uses Regular instead of requesting bold.
- **Measured coverage**: all **6763 / 6763** GB2312 hanzi (level 1: 3755, level 2: 3008), ASCII 95 / 95 and the symbols `− – — ± × ÷ ≥ ≤ ° ％ ‰ · … “ ” ‘ ’ （ ） 【 】 《 》 、 。 ， ： ？！ ｜ η Ω μ`; all text built into the two skills (125 distinct CJK characters, counting hanzi, CJK punctuation U+3000–303F and fullwidth forms U+FF00–FFEF together; 241 distinct characters overall) has 0 missing glyphs.
- **Per-character missing-glyph warning**: before saving, every character matplotlib will draw (titles, axis labels, tick labels, legend entries and member labels) is checked against the resolved font charmaps (matplotlib `FT2Font`); a character the bundled font also lacks (for example CJK Extension B `𠀀`) is listed on stderr (`字体缺少以下字形，这些字符无法渲染: …`) and matplotlib's own glyph warning is kept. The original `no Chinese-capable font found` note is printed only when neither the bundled font nor a system font can render Chinese and the title or `--labels` names contain CJK text.
- **Sample images**: the two README previews above were regenerated with the bundled font active by `frame_builder.py --preview` (real matplotlib output, 2340×780 and 1560×780 at 130 dpi) and checked visually: no missing glyphs, no overlaps, no clipping.

## Layout

```text
scia-engineer-skills/
├── skills/
│   ├── scia-engineer/            all-round skill: SKILL.md, scripts/, references/, assets/
│   └── scia-frame-model/         frame and batch skill: SKILL.md, scripts/, references/, assets/
├── examples/                     steel hall, batch variants
├── tools/                        validate_skills.py (spec check), sync_shared.py
├── tests/                        end-to-end tests
├── .claude-plugin/               Claude Code marketplace manifest
├── install.sh / install.ps1      installers for every agent
├── CHANGELOG.md                  release notes
└── AGENTS.md / CLAUDE.md         repository notes for agents
```

Every skill folder is self-contained and works when copied alone; `tools/sync_shared.py` keeps the shared scripts identical and CI checks it. The bundled Chinese font exists once, in `scia-engineer`; copying `scia-frame-model` alone to a machine without Chinese system fonts makes the preview fall back to the system font candidates (the official install scripts and the plugin marketplace install both skills together).

## Quality

- `tools/validate_skills.py` checks the Agent Skills rules (name format equals folder, description up to 1024 chars, referenced files exist, scripts compile); the official `skills-ref validate` passes too
- every SAF header comes from the official SAF 2.0.0 example file, none is typed from memory; see the table above for which SAF to write for your SCIA version
- `tests/test_skills.py` covers writing, reading back, bad input, the examples and batch variants; CI runs on Windows only, like SCIA: every Python from 3.9 to 3.14; 3.12 is the main tested and recommended version, the others pass CI but are not guaranteed; install scripts under PowerShell 7, Windows PowerShell 5.1 and Git Bash
- `saf_check.py` reads the official HOUSE (2.0.0 / 2.1.0 / 2.2.0) and STEEL_HALL (1.0.5) examples with 0 errors
- security: GitHub Actions pinned to commit SHAs, read-only token, no persisted credentials (zizmor: no findings), Dependabot checks Actions and dependencies monthly (requirements are minimum versions so Python 3.9 still installs; a floor is raised only for a security advisory), bandit and pip-audit in CI; xlsx is read with defusedxml against malicious files, names starting with `=` are written as text, never as formulas; batch folder names drop `..` and Windows reserved names such as CON or NUL and keep Chinese names. See [SECURITY.md](SECURITY.md) to report a vulnerability
- real-world import check: generated SAF 2.0.0 multi-storey RC frame models have been imported on Windows in SCIA Engineer 24.0 (`File > Open from > SAF model`, 0 errors, exact node/member/surface/section counts); other SCIA versions have not all been tested live, so always run Check structure data and Connect members/nodes in the target SCIA version before delivering, and please open an issue if an import fails

## FAQ

**macOS?** SCIA Engineer is Windows only and this repository is tested on Windows only. The scripts are plain Python and usually run on macOS or Linux too, without guarantee; opening the model still needs Windows.

**Student licence?** It opens SAF files. The student licence is free, renewed yearly, non-commercial only; output carries a Student version mark and student projects do not open in a commercial licence.

**The client sent a Revit file?** With structural columns, beams and floors (an analytical model) use SCIA's free CADS Revit link. With an architectural model only, export IFC and try SCIA AutoConverter, else write a params.yaml from the drawings.

**Internal forces by script?** `scia_openapi_demo.py` starts SCIA from Python through the OpenAPI + ADM, calculates and exports internal forces (Windows, local SCIA, pythonnet).

## Credits

- [SAF documentation and official example](https://github.com/StructuralAnalysisFormat/StructuralAnalysisFormat-Doc), source of the headers and field rules
- [scia-garage/open-api-adm-jupyter](https://github.com/scia-garage/open-api-adm-jupyter) (MIT, SCIA nv), the OpenAPI demo is adapted from it
- [Agent Skills specification](https://agentskills.io/specification) and [skills-ref](https://github.com/agentskills/agentskills)
- ideas from [LLSM](https://github.com/Quincy987/LLSM) (no code copied)

## Disclaimer

The scripts produce analysis-model geometry and input data, not a structural design. Sections, materials and loads must be confirmed by a qualified engineer and results checked by hand. SCIA Engineer is a product of SCIA nv, Nemetschek Group; this project is not affiliated with it.

## License

Copyright (c) 2026 [1837620622](https://github.com/1837620622). All rights reserved.

[Non-Commercial Learning License](LICENSE): free for personal study, teaching and academic research only. No commercial use, no selling or reselling (including paid coursework or modelling services and listings on Xianyu, Taobao or any marketplace), no redistribution or re-upload. Commercial licence or copyright purchase: chuankangkk1@gmail.com. Third-party parts keep their own licences, see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Versions up to v1.4.1 were published under MIT; copies obtained before 2026-12-11 keep those terms.
