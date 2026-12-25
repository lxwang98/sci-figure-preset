# Changelog

本预设的版本记录。版本号与 `package.json`、GitHub Release / 标签保持一致。

## v1.1.0 — 2026-12-25

### Added

- **新增原创技能 `skills/figarchitect/`**（MIT，技能版本 1.0.0）—— FigArchitect 式原生可编辑
  科研图工作流。受上海人工智能实验室 & 港科大 FigArchitect（论文
  [arXiv:2612.16979](https://arxiv.org/abs/2612.16979)，代码
  [SGYSY/FigArchitect](https://github.com/SGYSY/FigArchitect)）公开方法论启发，**清洁室
  原创实现**；上游仓库无 LICENSE 文件，本仓库未复制其任何代码或资产。
  - `scripts/figarchitect.py` CLI：`new` / `validate-contract` / `validate-scene` / `render` /
    `check` / `patch` / `smoke`。
  - `scripts/fa_kit.py`：原创场景搭建库（row/column/gridbox 布局、box_text、card、
    arrow_between、bar_panel、legend_h、几何校验）。
  - `scripts/fa_checks.py`：独立审查器 —— 契约覆盖（components/relations/regions/labels）、
    文字溢出/重叠/裁切、边界、对比度与调色板、数据溯源（chart_id/data_source/data_value）、
    数字保真、可编辑性（整图占比、SVG `<text>`/`foreignObject`/viewBox 审计）。
  - `scripts/fa_drafts.py`：`fig-contract/v1` 契约与 `fig-scene/v1` 场景图的一次成型模板；
    `templates/demo_build.py`（7.0×3.2 in 可 `smoke` 示例）、`templates/starter_build.py`
    （`new` 生成的脚手架）。
  - 渲染器：确定性 SVG（文字保持 `<text>`，每元素 `data-fa-id`）→ Chromium/Edge 无头打印
    矢量 PDF → PyMuPDF 转 300 dpi PNG；纯本地、不联网、不需要 API key。
  - 文档：`SKILL.md`、`SOURCE.md`、`LICENSE`、`references/contract-schema.md`、
    `references/scene-schema.md`、`references/workflow-and-checks.md`、`references/chart-patterns.md`。
- 预设 persona 的技能路由新增 `figarchitect` 条目；description 与注释中的技能数 16 → 17。
- 本 `CHANGELOG.md`，README 新增「版本 / Release 信息」一节。

### Changed

- `package.json`：`1.0.0` → `1.1.0`。
- `preset.yml` / `cordis.patch.yml` / `agent.cordis.yml`：description、技能路由、工具链说明
  同步加入 figarchitect（17 个技能）。
- `docs/SOURCES.md`：新增「C 组：本项目原创的 1 个技能」；记录上游 FigArchitect 无 LICENSE 的
  事实、吸收/未吸收的方法论清单、论文数字仅作 smoke 示例的声明，以及 v1.1.0 实测结果。
- `docs/LOCAL-NOTES.md`：更新为 v1.1.0 / 17 个技能，补充 figarchitect 的本地依赖说明。
- `README.md`：技能表加入 `figarchitect`（原创 / MIT），更新安装、用法与依赖说明。

### Verification (2026-12-25)

- `python skills/figarchitect/scripts/figarchitect.py smoke --out <tmp>` →
  `ok=True errors=0 warnings=0`，产出 `final.svg` / `final.pdf`（矢量可提取文字）/
  `final.png`（2100×958 px @ 300 dpi），已用 `read_image` 目视复核。
- `new` → `build_figure.py` → `check` 通过；`patch`（set + add）按 element id 修改场景、
  版本号 1 → 2，再渲染检查通过。
- 预设技能目录 16 → 17，共约 83.0 MB / 4800+ 文件。

## v1.0.0 — 2026-10-15

### Added

- 初始版本：16 个科研绘图 Skill（12 个宽松许可随仓库分发，4 个非宽松许可由
  `install-remaining.ps1` 按需拉取）、persona 十条硬规则与技能路由、
  `docs/SOURCES.md` / `docs/LOCAL-NOTES.md` / `install-remaining.ps1`。
