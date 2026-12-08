<div align="center">

# SCIA Engineer Skills

**Let your AI coding agent build structural models for SCIA Engineer**

English | [简体中文](README.md)

[![CI](https://github.com/1837620622/scia-engineer-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/1837620622/scia-engineer-skills/actions/workflows/ci.yml)
[![Version](https://img.shields.io/badge/version-1.1.0-informational)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-spec%20compliant-blue)](https://agentskills.io/specification)
[![SAF](https://img.shields.io/badge/SAF-2.0.0-orange)](https://www.saf.guide)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)

</div>

Skills that follow the open [Agent Skills specification](https://agentskills.io/specification), so they work in
Claude Code, Codex, Cursor, GitHub Copilot, Gemini CLI, OpenCode and any other agent that reads `SKILL.md`.

The idea: **don't click through SCIA**. Turn drawings into parameters, generate a
[SAF](https://www.saf.guide) file (Structural Analysis Format, the open Excel-based exchange format managed by
SCIA) with Python, open it in SCIA Engineer with `File > Open from > SAF model`, then mesh, calculate and check.
The same SAF also opens in Dlubal, SOFiSTiK, AxisVM, FEM-Design, RISA and other SAF-capable programs.

<div align="center">
<img src="docs/example-frame-preview.png" alt="Example frame preview" width="95%">
<br><sub>Two-storey frame from assets/params.example.yaml: atrium void, sloped atrium roof, cantilever balcony. Preview drawn without SCIA.</sub>
</div>

## Skills

| Skill | For | Highlights |
| --- | --- | --- |
| [`scia-engineer`](skills/scia-engineer/SKILL.md) | Everything SCIA | SAF writer library, SAF validator, PNG preview, take-off and load totals per load case (reaction check), 3D DXF export, model-to-model diff, import route choice (SAF / IFC / AutoConverter / Revit link / DWG / XML), Eurocode loads and combinations, the workflow inside SCIA, OpenAPI + ADM from Python, licences and system requirements |
| [`scia-frame-model`](skills/scia-frame-model/SKILL.md) | Grid buildings, coursework, batches | One `params.yaml` per building: grids, storeys, columns, beams (with excluded atrium regions), cantilever and secondary beams (auto split, hinges), slabs with openings, sloped roofs, walls, supports, area loads, line loads (facades, cladding), point loads, EN combinations; many students or variants in one run |

## Quick start

```bash
git clone https://github.com/1837620622/scia-engineer-skills.git
cd scia-engineer-skills
python -m pip install -r requirements.txt

# 1. build the example frame, with a check report and a preview
python skills/scia-frame-model/scripts/frame_builder.py skills/scia-frame-model/assets/params.example.yaml --preview

# 2. check any SAF file (your own, or exported from SCIA / Revit / AutoConverter)
python skills/scia-engineer/scripts/saf_check.py skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx

# 3. take-off and total load per load case, DXF for CAD overlay, diff of two models
python skills/scia-engineer/scripts/saf_report.py skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx
python skills/scia-engineer/scripts/saf_to_dxf.py skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx
python skills/scia-engineer/scripts/saf_diff.py a_saf.xlsx b_saf.xlsx

# 4. batch: one base building plus variants
python skills/scia-frame-model/scripts/batch.py --variants examples/variants/base.yaml examples/variants/variants.yaml -o jobs --preview
```

Copy the `*_saf.xlsx` to a Windows PC with SCIA Engineer, `File > Open from > SAF model`, then
Check structure data, Connect members/nodes, mesh and calculate.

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

```bash
./install.sh                       # macOS / Linux / WSL / Git Bash
./install.sh claude gemini cursor  # only these
./install.sh --project ~/my-proj   # into one project
./install.sh --link                # symlinks, updated by git pull
```

```powershell
.\install.ps1                                  # Windows PowerShell
.\install.ps1 -Targets claude,agents,gemini
.\install.ps1 -Project C:\work\my-proj
```

**Claude Code plugin marketplace**:

```
/plugin marketplace add 1837620622/scia-engineer-skills
/plugin install scia-engineer-skills@scia-engineer-skills
```

**skills CLI** (vercel-labs/skills, most agents): `npx skills add 1837620622/scia-engineer-skills`

**Manual**: copy the two folders under `skills/` into a folder from the table and restart the agent.

Then just ask, for example:

> Model this sketch in SCIA: 8 bays of 6 m one way, 4 bays of 7.2 m the other, three storeys of 3.9 m, an atrium between grids 4-6 and B-C with no slabs above ground
>
> Eight students have the same building with different storey heights and spans, make the eight SAF files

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

Full format: [params-format.md](skills/scia-frame-model/references/params-format.md). Steel hall example:
[examples/steel-portal-hall.yaml](examples/steel-portal-hall.yaml).

<div align="center"><img src="docs/steel-hall-preview.png" alt="Steel portal hall preview" width="80%"></div>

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

## Layout

```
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

Every skill folder is self-contained and works when copied alone; `tools/sync_shared.py` keeps the shared
scripts identical and CI checks it.

## Quality

- `tools/validate_skills.py` checks the Agent Skills rules (name format equals folder, description up to
  1024 chars, referenced files exist, scripts compile); the official `skills-ref validate` passes too
- every SAF header comes from the official SAF 2.0.0 example file, none is typed from memory. The online SAF
  docs describe later 2.x versions that may add fields; SCIA reads 2.0.0 files. On SCIA older than 24, import a
  small model first
- `tests/test_skills.py` covers writing, reading back, bad input, the examples and batch variants; CI runs on
  Windows (Python 3.9, 3.10, 3.13; install script under PowerShell 7 and Windows PowerShell 5.1), Linux and macOS
- `saf_check.py` reads the official HOUSE example with 0 errors
- the generated SAF files are checked against the format and the official example but have not been imported in
  every SCIA version; open each model in SCIA and run Check structure data before delivering, and please open an
  issue if an import fails

## FAQ

**macOS?** Generating, checking and previewing SAF runs on macOS and Linux. SCIA Engineer is Windows only, so
opening the model needs a Windows PC or VM.

**Student licence?** It opens SAF files. The student licence is free, renewed yearly, non-commercial only; output
carries a Student version mark and student projects do not open in a commercial licence.

**The client sent a Revit file?** With structural columns, beams and floors (an analytical model) use SCIA's free
CADS Revit link. With an architectural model only, export IFC and try SCIA AutoConverter, else write a params.yaml
from the drawings.

**Internal forces by script?** `scia_openapi_demo.py` starts SCIA from Python through the OpenAPI + ADM,
calculates and exports internal forces (Windows, local SCIA, pythonnet).

## Credits

- [SAF documentation and official example](https://github.com/StructuralAnalysisFormat/StructuralAnalysisFormat-Doc), source of the headers and field rules
- [scia-garage/open-api-adm-jupyter](https://github.com/scia-garage/open-api-adm-jupyter) (MIT, SCIA nv), the OpenAPI demo is adapted from it
- [Agent Skills specification](https://agentskills.io/specification) and [skills-ref](https://github.com/agentskills/agentskills)
- ideas from [LLSM](https://github.com/Quincy987/LLSM) (no code copied)

## Disclaimer

The scripts produce analysis-model geometry and input data, not a structural design. Sections, materials and
loads must be confirmed by a qualified engineer and results checked by hand. SCIA Engineer is a product of SCIA nv,
Nemetschek Group; this project is not affiliated with it.

## License

[MIT](LICENSE)
