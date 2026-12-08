<div align="center">

# SCIA Engineer Skills

**让 AI 编程助手帮你在 SCIA Engineer 里建结构模型**

[English](README.en.md) | 简体中文

[![CI](https://github.com/1837620622/scia-engineer-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/1837620622/scia-engineer-skills/actions/workflows/ci.yml)
[![Version](https://img.shields.io/badge/version-1.1.0-informational)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-spec%20compliant-blue)](https://agentskills.io/specification)
[![SAF](https://img.shields.io/badge/SAF-2.0.0-orange)](https://www.saf.guide)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)

</div>

一套符合 [Agent Skills 开放规范](https://agentskills.io/specification) 的技能包，Claude Code、Codex、Cursor、GitHub Copilot、Gemini CLI、OpenCode 等支持 `SKILL.md` 的 Agent 都能直接用。

核心思路是**不手点 SCIA**，把图纸变成参数，用 Python 生成 [SAF](https://www.saf.guide)（Structural Analysis Format，SCIA 主导的开放 Excel 格式），在 SCIA Engineer 里 `File > Open from > SAF model` 一键打开，再做网格划分、计算和验算。SAF 也能被 Dlubal、SOFiSTiK、AxisVM、FEM-Design、RISA 等软件读取。

<div align="center">
<img src="docs/example-frame-preview.png" alt="示例框架模型预览" width="95%">
<br><sub>assets/params.example.yaml 生成的两层框架，中庭开洞、坡屋面、悬挑阳台，没开 SCIA 直接出的预览图</sub>
</div>

## 包含的技能

| 技能 | 用途 | 关键能力 |
| --- | --- | --- |
| [`scia-engineer`](skills/scia-engineer/SKILL.md) | SCIA 全能助手 | SAF 读写库，SAF 校验，PNG 预览，工程量和荷载汇总（核对支座反力），导出 3D DXF 套图，两个模型逐项对比，导入路线选择（SAF / IFC / AutoConverter / Revit 插件 / DWG / XML），欧标荷载和组合，SCIA 内操作流程，OpenAPI + ADM Python 调用，授权和系统要求 |
| [`scia-frame-model`](skills/scia-frame-model/SKILL.md) | 轴网框架建模，课设批量建模 | 一个 `params.yaml` 描述整栋楼，轴网、楼层、柱、梁（可挖掉中庭）、悬挑梁和次梁（自动打断、铰接）、楼板开洞、坡屋面、墙、支座、面荷载、线荷载（外墙、檐口）、集中力、EN 组合，多个学生或多个方案一次批量生成 |

## 快速开始

```bash
git clone https://github.com/1837620622/scia-engineer-skills.git
cd scia-engineer-skills
python -m pip install -r requirements.txt

# 1. 生成示例框架模型，带校验报告和预览图
python skills/scia-frame-model/scripts/frame_builder.py skills/scia-frame-model/assets/params.example.yaml --preview

# 2. 检查任意 SAF 文件（自己写的，或 SCIA / Revit / AutoConverter 导出的）
python skills/scia-engineer/scripts/saf_check.py skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx

# 3. 工程量和每个工况总荷载，导出 DXF 套 CAD 图，对比两个模型
python skills/scia-engineer/scripts/saf_report.py skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx
python skills/scia-engineer/scripts/saf_to_dxf.py skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx
python skills/scia-engineer/scripts/saf_diff.py a_saf.xlsx b_saf.xlsx

# 4. 批量，一个底稿加多个变体
python skills/scia-frame-model/scripts/batch.py --variants examples/variants/base.yaml examples/variants/variants.yaml -o jobs --preview
```

生成的 `*_saf.xlsx` 拷到装了 SCIA Engineer 的 Windows 电脑，`File > Open from > SAF model` 打开，然后 Check structure data，Connect members/nodes，划网格，计算。

## 安装到你的 Agent

| Agent | 用户级目录 | 项目级目录 |
| --- | --- | --- |
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| Codex | `~/.agents/skills/` | `.agents/skills/` |
| Cursor | `~/.agents/skills/` 或 `~/.cursor/skills/` | `.agents/skills/` 或 `.cursor/skills/` |
| GitHub Copilot | `~/.copilot/skills/` 或 `~/.agents/skills/` | `.github/skills/`、`.claude/skills/`、`.agents/skills/` |
| Gemini CLI | `~/.gemini/skills/` 或 `~/.agents/skills/` | `.gemini/skills/` 或 `.agents/skills/` |
| OpenCode | `~/.config/opencode/skills/`，也读 `~/.claude/skills/` 和 `~/.agents/skills/` | `.opencode/skills/` |

**一键安装**，默认装到 `~/.claude/skills` 和 `~/.agents/skills`，覆盖上面所有 Agent：

```bash
./install.sh                       # macOS / Linux / WSL / Git Bash
./install.sh claude gemini cursor  # 只装指定的
./install.sh --project ~/my-proj   # 装到某个项目里
./install.sh --link                # 用软链接，git pull 自动更新
```

```powershell
.\install.ps1                                  # Windows PowerShell
.\install.ps1 -Targets claude,agents,gemini
.\install.ps1 -Project C:\work\my-proj
```

**Claude Code 插件市场**：

```
/plugin marketplace add 1837620622/scia-engineer-skills
/plugin install scia-engineer-skills@scia-engineer-skills
```

**skills CLI**（vercel-labs/skills，支持多数 Agent）：`npx skills add 1837620622/scia-engineer-skills`

**手动**：把 `skills/` 下的两个文件夹复制到上表的目录里，重启 Agent。

装好后直接说需求就行，比如：

> 把这张手稿在 SCIA 里建出来，横向 6 m 一跨共 8 跨，纵向 7.2 m 一跨共 4 跨，三层，层高 3.9 m，4 到 6 轴、B 到 C 轴是中庭，二层以上不要楼板
>
> 我有 8 个同学的课设，同一栋楼层高和跨度不一样，批量出 8 个 SAF

## params.yaml 长什么样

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
  - {level: L1, except: [{x: [3, 5], y: [B, D]}]}    # 中庭里不要梁
  - {level: Roof}
slabs:
  - {level: L1, outline: all, openings: [{x: [3, 5], y: [B, D]}]}
loads:
  combinations: en                                   # 让 SCIA 按 EN 1990 自动组合
  cases:
    - {name: Q1, type: variable, load_type: Offices, value: -3.0, on: {level: L1}}
todo:
  - 截面和混凝土标号为假定值
```

完整格式见 [params-format.md](skills/scia-frame-model/references/params-format.md)，钢结构厂房的例子见 [examples/steel-portal-hall.yaml](examples/steel-portal-hall.yaml)。

<div align="center"><img src="docs/steel-hall-preview.png" alt="钢结构门式厂房预览" width="80%"></div>

## 也可以当 Python 库用

```python
import sys; sys.path.insert(0, "skills/scia-engineer/scripts")
from saf_writer import SafModel

m = SafModel("Portal")
m.add_material("C30/37", "Concrete", "C30/37")
m.add_rect_section("C400", "C30/37", h_mm=400, b_mm=400)
a, b = m.node(0, 0, 0), m.node(0, 0, 3.6)       # 坐标单位 m，1 mm 内自动合并节点
m.add_member(a, b, "C400", member_type="Column")
m.add_point_support(a, "Fixed")
m.save("portal_saf.xlsx")
```

## 目录结构

```
scia-engineer-skills/
├── skills/
│   ├── scia-engineer/            全能技能：SKILL.md, scripts/, references/, assets/
│   └── scia-frame-model/         框架和批量建模技能：SKILL.md, scripts/, references/, assets/
├── examples/                     钢厂房、批量变体示例
├── tools/                        validate_skills.py（规范校验）, sync_shared.py
├── tests/                        端到端测试
├── .claude-plugin/               Claude Code 插件市场清单
├── install.sh / install.ps1      多 Agent 安装脚本
├── CHANGELOG.md                  版本记录
└── AGENTS.md / CLAUDE.md         给 Agent 的仓库说明
```

每个技能文件夹自包含，单独复制就能用，共享脚本由 `tools/sync_shared.py` 保持一致，CI 会检查。

## 质量保证

- `tools/validate_skills.py` 按 Agent Skills 规范逐条校验（name 格式和文件夹一致，description 不超 1024 字符，引用文件存在，脚本能编译），官方 `skills-ref validate` 也通过
- SAF 表头全部取自官方 SAF 2.0.0 示例文件，不凭记忆写列名。SAF 在线文档已到 2.x 后续版本，个别字段可能新增，SCIA 读得懂 2.0.0 文件，旧版 SCIA（24 之前）请先在本机试导一个小模型
- `tests/test_skills.py` 覆盖写入、读回校验、错误输入、示例模型、批量变体，CI 在 Windows（Python 3.9 / 3.10 / 3.13，PowerShell 7 和 Windows PowerShell 5.1 安装脚本）、Linux、macOS 上跑
- `saf_check.py` 用官方 HOUSE 示例文件测过，0 错误
- 注意，脚本生成的 SAF 目前只做了格式校验和对照官方示例，还没在每个 SCIA 版本里实际导入过，交付前务必在 SCIA 里打开检查一遍（Check structure data），发现问题欢迎提 Issue

## 常见问题

**Mac 能用吗？** 生成、校验、预览 SAF 在 Mac、Linux 都能跑。SCIA Engineer 本身只有 Windows 版，打开模型要 Windows 电脑或虚拟机。

**学生版能用吗？** 能打开 SAF。学生版授权免费、一年一续、仅限非商业用途，结果带 Student version 标记，学生版保存的项目在商业版里打不开。

**客户给的是 Revit？** Revit 里有结构柱梁板（分析模型）就用 SCIA 官方免费的 CADS Revit 插件直接传，只有建筑模型就导 IFC 用 SCIA AutoConverter 试，再不行按图写 params.yaml。

**能自动算内力吗？** `scia_openapi_demo.py` 演示了用 OpenAPI + ADM 从 Python 启动 SCIA、计算、导出内力，需要 Windows、本机 SCIA 和 pythonnet。

## 致谢

- [SAF 文档与官方示例](https://github.com/StructuralAnalysisFormat/StructuralAnalysisFormat-Doc)，表头和字段说明的来源
- [scia-garage/open-api-adm-jupyter](https://github.com/scia-garage/open-api-adm-jupyter)（MIT，SCIA nv），OpenAPI 示例改编自此
- [Agent Skills 规范](https://agentskills.io/specification) 与 [skills-ref](https://github.com/agentskills/agentskills)
- 思路参考 [LLSM](https://github.com/Quincy987/LLSM)（未复制代码）

## 免责声明

脚本生成的是分析模型的几何和输入数据，不是结构设计。截面、材料、荷载都要由有资质的工程师确认，计算结果要人工复核。SCIA Engineer 是 Nemetschek 集团 SCIA nv 的产品，本项目与其无关联。

## 许可

[MIT](LICENSE)
