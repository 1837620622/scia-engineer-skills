<div align="center">

# SCIA Engineer Skills

**让 AI 编程助手帮你在 SCIA Engineer 里建结构模型**

[English](README.en.md) | 简体中文

[![CI](https://github.com/1837620622/scia-engineer-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/1837620622/scia-engineer-skills/actions/workflows/ci.yml)
[![Version](https://img.shields.io/badge/version-1.6.0-informational)](CHANGELOG.md)
[![License: Non-Commercial](https://img.shields.io/badge/License-Non--Commercial-red.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-spec%20compliant-blue)](https://agentskills.io/specification)
[![SAF](https://img.shields.io/badge/SAF-2.0.0-orange)](https://www.saf.guide)
![Python](https://img.shields.io/badge/python-3.12%20recommended%20%7C%203.9%2B-blue)
![Windows](https://img.shields.io/badge/platform-Windows-0078D6)

</div>

一套符合 [Agent Skills 开放规范](https://agentskills.io/specification) 的技能包，Claude Code、Codex、Cursor、GitHub Copilot、Gemini CLI、OpenCode 等能读 `SKILL.md` 的 Agent 都能直接用。

核心做法是**不手点 SCIA**：把图纸变成参数，用 Python 生成 [SAF](https://www.saf.guide)（Structural Analysis Format，SCIA 主导的开放 Excel 格式），在 SCIA Engineer 里 `File > Open from > SAF model` 打开，再划网格、计算和验算。SAF 也能被 Dlubal、SOFiSTiK、AxisVM、FEM-Design、RISA 等软件读取。

<div align="center">
<img src="docs/example-frame-preview.png" alt="示例框架模型预览" width="95%">
<br><sub><code>skills/scia-frame-model/assets/params.example.yaml</code> 生成的两层框架：中庭开洞、坡屋面、悬挑阳台。没开 SCIA 直接出的预览图</sub>

<img src="docs/steel-hall-preview.png" alt="钢结构门式厂房预览" width="80%">
<br><sub><code>examples/steel-portal-hall.yaml</code> 的钢结构门式厂房预览</sub>
</div>

## 解决什么问题

在 SCIA 里建一栋框架楼要画轴网、点柱、点梁、在中庭处删梁删板、设坡屋面和悬挑，再加上墙、支座和荷载组合；一栋楼几百次点击。课设里 8 个同学是同一栋楼、只有层高和跨度不同，就要建 8 遍。手工建模还容易和图纸对不上：节点、杆件、板的数量，截面和材料写没写全，全靠回头数。

这个仓库把一栋楼写成一份 `params.yaml`，由脚本生成 SAF 并自检：轴网、楼层、柱、梁（可挖中庭）、悬挑/次梁、楼板开洞、坡屋面、墙、支座、荷载和 EN 组合都在参数里；生成后自动出校验报告和 PNG 预览；拿到 SCIA 里打开、Check、计算之后，再用 `results.yaml` 核对。

动手之前先看边界：

- SCIA Engineer 只有 Windows 版。生成和检查 SAF 是纯 Python 脚本，macOS / Linux 上一般也能跑，但不做保证；打开模型、计算、出云图仍要在 Windows 的 SCIA 里做。
- 实机导入验证在 **SCIA Engineer 24.0** 上完成（SAF 2.0.0，0 错误，节点、杆件、板与参数化截面数量一致）。其余版本没有逐一实机测试，交付前请在目标版本里打开并运行 Check structure data / Connect members/nodes。
- 脚本生成的是分析模型的几何和输入数据，**不是结构设计**。截面、材料、荷载要由有资质的工程师确认，计算结果要人工复核。
- 受力云图和结果图由 SCIA 原生导出，脚本只出出图清单和核对结果，不替 SCIA 算数，也不自己画云图。

## 工作流程

```mermaid
flowchart TB
    D["图纸 / 手稿 / 课设题目<br/>DWG · DXF · 口述尺寸"] --> C["cad_extract.py（可选）<br/>提取轴网与柱网 → 草稿 params.yaml"]
    D --> P["params.yaml：一份文件描述整栋楼<br/>轴网 · 楼层 · 柱 · 梁 · 楼板开洞 · 坡屋面 · 墙 · 支座 · 荷载 · EN 组合"]
    C --> P
    P --> B["frame_builder.py / batch.py<br/>生成 SAF .xlsx（默认 2.0.0，旧版 --saf-version 1.0.5）<br/>+ 校验报告 + PNG 预览"]
    B --> V["本地收尾<br/>saf_check.py 校验 · saf_preview.py 4K 总览图<br/>saf_report.py 工程量与荷载 · saf_to_dxf.py · saf_diff.py"]
    B --> Q["Windows 本机 SCIA Engineer<br/>File > Open from > SAF model<br/>Check structure data → Connect members/nodes → 划网格 → 计算"]
    Q --> R["saf_results.py<br/>plan 出云图清单 → 在 SCIA 出图 → check 核对 results.yaml<br/>检查截图宽度（4K）"]
```

脚本这边不替 SCIA 做计算：`saf_results.py plan` 只列出要出的云图（路径、组合、取值、设置），算完把 SCIA 的数填进 `results.yaml`，`check` 再逐项核对。

## 包含的技能

| 技能 | 用途 | 关键能力 |
| --- | --- | --- |
| [`scia-engineer`](skills/scia-engineer/SKILL.md) | SCIA 全能助手 | SAF 读写库，SAF 校验，PNG 预览，工程量和荷载汇总（核对支座反力），导出 3D DXF 套图，两个模型逐项对比，受力云图出图清单和结果核对（3D 位移、3D 应力、楼板挠度、梁柱内力、支座反力），导入路线选择（SAF / IFC / AutoConverter / Revit 插件 / DWG / XML），欧标荷载和组合，SCIA 内操作流程，OpenAPI + ADM Python 调用，授权和系统要求 |
| [`scia-frame-model`](skills/scia-frame-model/SKILL.md) | 轴网框架建模，CAD 提图，课设批量建模 | `cad_extract.py` 从 DWG/DXF（含天正图层，支持 ODA 或本机 AutoCAD 回退）提取轴网与柱网生成草稿；一个 `params.yaml` 描述整栋楼，支持主轴/辅助轴（`at: main`、分数轴号）、楼层、柱、梁（可挖中庭）、悬挑/次梁（自动打断、铰接）、楼板开洞与凹多边形、坡屋面、墙、支座（或 `supports: none` 纯几何模型）、面/线/点荷载与 EN 组合，多方案一次批量生成 |

## 快速开始

```bash
git clone https://github.com/1837620622/scia-engineer-skills.git
cd scia-engineer-skills
python -m pip install -r requirements.txt

# 1. 生成示例框架模型，带校验报告和预览图
python skills/scia-frame-model/scripts/frame_builder.py skills/scia-frame-model/assets/params.example.yaml --preview

# 2. 检查任意 SAF 文件（自己写的，或 SCIA / Revit / AutoConverter 导出的）
python skills/scia-engineer/scripts/saf_check.py skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx
# 交付用 4K 总览图（3840x2160，左 3D 右各层平面；--labels 标签字号随画布缩放）
python skills/scia-engineer/scripts/saf_preview.py skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx --4k
# 指定视图：--view plan（各层平面）| elevation（X-Z / Y-Z 立面）| iso（轴测）；平面与立面按真实几何等比例、同一固定比例

# 3. 工程量和每个工况总荷载，导出 DXF 套 CAD 图（可加 --mm --offset X,Y 直接对齐原图），对比两个模型
python skills/scia-engineer/scripts/saf_report.py skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx
python skills/scia-engineer/scripts/saf_to_dxf.py skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx --mm
python skills/scia-engineer/scripts/saf_diff.py a_saf.xlsx b_saf.xlsx

# 4. 受力分析云图：列出要在 SCIA 里出的图（路径、组合、取值、设置），算完把 SCIA 的数填进 results.yaml 再核对
python skills/scia-engineer/scripts/saf_results.py plan skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx --scia-version 24
python skills/scia-engineer/scripts/saf_results.py check skills/scia-frame-model/assets/out/Example_frame_2_storeys_saf.xlsx skills/scia-frame-model/assets/out/results.yaml

# 5. 从 DWG/DXF 图纸提取轴网与柱网草稿（可选依赖 ezdxf）
python skills/scia-frame-model/scripts/cad_extract.py plan.dxf --plan 1 -o params.yaml

# 6. 批量：一个底稿加多个变体
python skills/scia-frame-model/scripts/batch.py --variants examples/variants/base.yaml examples/variants/variants.yaml -o jobs --preview
```

生成的 `*_saf.xlsx` 拷到装了 SCIA Engineer 的 Windows 电脑，`File > Open from > SAF model` 打开，然后 Check structure data、Connect members/nodes、划网格、计算。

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

```powershell
.\install.ps1                                  # Windows（PowerShell 5.1 / 7）
.\install.ps1 -Targets claude,agents,gemini
.\install.ps1 -Project C:\work\my-proj
powershell -ExecutionPolicy Bypass -File .\install.ps1   # 提示“禁止运行脚本”时用这一行，只对这次生效，不改系统设置
```

```bash
./install.sh                       # Git Bash / WSL（Mac、Linux 未测）
./install.sh claude gemini cursor  # 只装指定的
./install.sh --project ~/my-proj   # 装到某个项目里
./install.sh --link                # 用软链接，git pull 自动更新
```

**Claude Code 插件市场**：

```text
/plugin marketplace add 1837620622/scia-engineer-skills
/plugin install scia-engineer-skills@scia-engineer-skills
```

**skills CLI**（vercel-labs/skills，支持多数 Agent）：`npx skills add 1837620622/scia-engineer-skills`

**手动**：把 `skills/` 下的两个文件夹复制到上表的目录里，重启 Agent。

装好后直接说需求，比如：

> 把这张手稿在 SCIA 里建出来，横向 6 m 一跨共 8 跨，纵向 7.2 m 一跨共 4 跨，三层，层高 3.9 m，4 到 6 轴、B 到 C 轴是中庭，二层以上不要楼板
>
> 我有 8 个同学的课设，同一栋楼层高和跨度不一样，批量出 8 个 SAF

## 兼容哪些 SCIA 版本

| SCIA Engineer 版本 | 用哪个 SAF | 怎么生成 |
| --- | --- | --- |
| 21.1、22、23、24、25、26 及以后 | 2.0.0（默认） | 直接用，什么都不用加 |
| 19.1、20.0、21.0 | 1.0.5（旧格式） | 加 `--saf-version 1.0.5`，或 params.yaml 里写 `saf_version: 1.0.5` |

- 为什么默认 2.0.0：SCIA 从 21.1 起完整支持 SAF 2.0.0，官方列出的 SCIA 导入范围是 1.0.5 到 2.1.0，2.0.0 在中间，新旧 SCIA 和 Dlubal、SOFiSTiK、AxisVM、FEM-Design 都能读
- 不写 2.2.0：SCIA 目前不导入 2.2.0，`saf_check.py` 遇到 2.2.0 文件会提醒
- 1.0.5 模式按 saf.guide 发布说明去掉 1.0.5 之后新增的列（偏心、面积、斜向荷载向量、National code 等），属于尽力兼容，没在 19.x/20.x 真机上试过，用前先导个小模型
- 读取方向更宽：`saf_check`、`saf_report`、`saf_diff`、`saf_to_dxf` 能读 1.0.5 到 2.2.0 的文件，不管是 SCIA、Revit、AutoConverter 还是其他软件导出的，英制单位（ft、in、kip、psf）自动换算成公制，表头大小写空格不一致也能认，只有 Begin node/End node 的梁也能读
- 学生版和商业版读写 SAF 一样，区别只在授权和水印
- 云图出图（`saf_results.py`）不挑 SCIA 版本：19.1 到 25 是经典界面，在主树 Results 下；26/2026、2027 是新界面，在 Results 工作区，命令名一样（3D displacement、3D stress、Reactions、1D internal forces、2D displacement），`--scia-version` 只改提示里的菜单位置。脚本只出清单和核对，不替 SCIA 算数，也不自己画云图，图都是 SCIA 原生导出，和官方一模一样
- 4K 出图：SCIA 里右键 Save image to file，宽度填 3840，抗锯齿选 Super，图形窗口调成 16:9 就是 3840x2160；`check` 会读每张图的像素，宽度不到 3840 直接报错，`--exact-4k` 要求正好 3840x2160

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

## 中文字体与预览

- **内置字体**：两个技能共用仓库里唯一一份 **Source Han Sans SC Regular**（思源黑体简体，SIL Open Font License 1.1）：`skills/scia-engineer/assets/fonts/SourceHanSansSC-Regular.otf`（16,529,832 字节 ≈ 15.8 MB，SHA-256 `f1d8611151880c6c336aabeac4640ef434fa13cbfbf1ffe82d0a71b2a5637256`），同目录有许可全文 `LICENSE.txt`（4,463 字节）和来源、哈希、覆盖统计 `README.md`。来源是 Adobe 官方仓库 Release `2.005R`（2025-06-18）的资产 `09_SourceHanSansSC.zip`（官方 SHA-256 `ef7364f7ac2564be1ae9c1d74276de2653fe38b73449070398c4fc0b7e032ff1`）。插件来源是 `./`，安装脚本会把两个技能装到同一层目录，所以 `scia-frame-model` 里的同一份 `saf_preview.py` 能在同级 `scia-engineer/assets/fonts/` 找到它。
- **默认字体**：`saf_preview.py` 导入时用 `matplotlib.font_manager.fontManager.addfont()` 登记内置字体，并把 `font.sans-serif` 的首选设为 `Source Han Sans SC`，其后保留原有系统 CJK 回退链（Windows / macOS / Linux 各类中文字体）和 `DejaVu Sans`；思源自带拉丁字形，中西文同一字体、同一基线，没装任何中文字体的机器也能正确出图。只内置 Regular 一个字重，4K 总览图标题也统一用 Regular（不再请求粗体）。
- **实测覆盖**：GB2312 全部 **6763 / 6763** 个汉字（一级 3755、二级 3008）、ASCII 95 / 95、常用符号 `− – — ± × ÷ ≥ ≤ ° ％ ‰ · … “ ” ‘ ’ （ ） 【 】 《 》 、 。 ， ： ？！ ｜ η Ω μ` 全含；两个技能内全部内置文案（汉字、中文标点（U+3000–303F）与全角字符（U+FF00–FFEF）合计 125 个不同 CJK 字符，去重共 241 个不同字符）缺字 0。
- **逐字符缺字报警**：保存前对画面实际会画出的标题、轴标题、刻度、图例和杆件标签逐字核对字体字符表（matplotlib `FT2Font`）；内置字体也没有的字（例如 CJK 扩展 B 的 `𠀀`）在 stderr 逐字列出（`字体缺少以下字形，这些字符无法渲染: …`），matplotlib 自身的缺字警告保留。只有内置字体和系统字体都没有中文能力且标题或 `--labels` 名称含中文时，才打印原先的 `no Chinese-capable font found` 提示。
- **样张**：上面两张 README 预览图是在内置字体生效后用 `frame_builder.py --preview` 重新生成的 matplotlib 真实输出（2340×780 和 1560×780，130 dpi），已逐张目视检查无缺字、无重叠、无裁切。

## 目录结构

```text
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

每个技能文件夹自包含，单独复制就能用；共享脚本由 `tools/sync_shared.py` 保持一致，CI 会检查。内置中文字体只有一份，放在 `scia-engineer` 里；把 `scia-frame-model` 单独复制到没有中文系统字体的机器上时，预览会退回系统字体候选（官方安装脚本和插件市场都会把两个技能一起安装）。

## 质量保证

- `tools/validate_skills.py` 按 Agent Skills 规范逐条校验（name 格式和文件夹一致，description 不超 1024 字符，引用文件存在，脚本能编译），官方 `skills-ref validate` 也通过
- SAF 表头全部取自官方 SAF 2.0.0 示例文件，不凭记忆写列名；各 SCIA 版本怎么选见上面的兼容表
- `tests/test_skills.py` 覆盖写入、读回校验、错误输入、示例模型、批量变体；CI 全部跑在 Windows 上（SCIA 只有 Windows 版）：Python 3.9 到 3.14 每个版本都跑，主测和推荐的是 3.12，其他版本 CI 能过但不做保证；安装脚本在 PowerShell 7、Windows PowerShell 5.1、Git Bash 下都测
- `saf_check.py` 用官方 HOUSE（2.0.0 / 2.1.0 / 2.2.0）和 STEEL_HALL（1.0.5）示例文件测过，全部 0 错误
- 安全：GitHub Actions 全部按 commit SHA 固定、只读权限、不保留凭据（zizmor 检查 0 问题），Dependabot 每月检查 Actions 和依赖更新（requirements 只写最低版本，保证 3.9 也能装，只有安全漏洞才抬最低版本），CI 里跑 bandit 扫代码、pip-audit 扫依赖漏洞；读 xlsx 时用 defusedxml 防恶意文件，写 xlsx 时以 `=` 开头的名字一律存成文字，不会变成公式；批量任务的文件夹名过滤 `..`、CON、NUL 这类 Windows 保留名，中文名照常保留。漏洞报告方式见 [SECURITY.md](SECURITY.md)
- 实机验证：生成的 SAF 2.0.0 实际工程框架模型已在 Windows 本机 SCIA Engineer 24.0 中通过 `File > Open from > SAF model` 实测导入通过（节点、1D 杆件、2D 板与参数化截面数量 100% 吻合，0 错误）；其余 SCIA 版本尚未逐一实机测试，交付前务必在目标版本 SCIA 里打开并运行 Check structure data / Connect members/nodes，发现问题欢迎提 Issue

## 常见问题

**Mac 能用吗？** SCIA Engineer 只有 Windows 版，这个仓库也只针对 Windows 测试。脚本是纯 Python，在 Mac、Linux 上一般也能生成和检查 SAF，但不保证，打开模型还是要 Windows。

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

版权所有 (c) 2026 [1837620622](https://github.com/1837620622)，保留所有权利。

[非商业学习许可](LICENSE)：仅限个人学习、教学和学术研究免费使用。禁止任何商业使用，禁止出售、转售（包括代做课设、代建模等付费服务，以及在闲鱼、淘宝等任何平台上架），禁止再分发或重新上传。商业授权或购买版权请发邮件至 chuankangkk1@gmail.com。协议以英文文本为准，附中文译本。第三方部分保留其原许可，见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。v1.4.1 及以前的版本以 MIT 发布，2026-12-11 之前获得的副本仍按 MIT。
