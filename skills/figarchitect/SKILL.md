---
name: figarchitect
description: FigArchitect 式原生可编辑科研图工作流（原创实现）：先写分层图契约（claim / regions / components / relations / labels / verified_numbers），再生成 fig-scene/v1 场景图，用本地确定性渲染器输出可编辑 SVG（文字保持 <text>）、矢量 PDF 与 300 dpi PNG；随后跑原生检查（契约覆盖、文本溢出/重叠/裁切、对比度、数据溯源、可编辑性）并按 element id 打补丁迭代，适合框架图、流程图、机制图与原生矢量图表。
whenToUse: 要画/改多面板框架图、流程图、机制图、数据流图、概念图，或需要"文字形状都可编辑、可打补丁迭代"的原生 SVG/PDF 成图；也用于审一张已有场景图是否满足可编辑与契约一致性
---

> **来源**：原创实现，方法与术语参考 arXiv:2612.16979《FigArchitect: Multimodal Agent Policies for Native Editable Scientific Figure Generation》（上海人工智能实验室 × 香港科技大学）。上游研究仓库未声明开源许可，本技能未复制其任何代码或资源；脚本、模板、schema 与检查器均为本预设作者原创（MIT，见本目录 LICENSE 与 SOURCE.md）。
> 预设版本：sci-figure-preset v1.1.0 · 技能版本 1.0.0（2026-12-25）

# figarchitect — 原生可编辑科研图工作流

把「想画什么（契约）」和「画成什么样（场景）」分开：先写一份机器可读的**图契约**，再搭**原生场景图**，渲染出 SVG/PDF/PNG 后跑**检查器**，按报告用**补丁操作**改场景再渲染。整个链路确定性、可复现，不依赖生图模型；产出里所有文字都是 SVG `<text>`，形状是基础矢量图元，可在 Illustrator / Inkscape / Figma 里逐项编辑。

## 何时用 / 何时不用

用：
- 框架图、架构图、流程图、机制图、数据流图、概念对比图、图文摘要（graphical abstract）的**原生矢量版**。
- 需要「按契约验收」的多面板图：主张、分区、组件、关系、必现标签、已核对数字都要有据可查。
- 需要在同一张图上多轮修订，每次只动受影响的元素并留下 revision/history。

不用：
- 已经有成熟 matplotlib / R 脚本的统计图 → 优先 `paper-figure` / `plot-from-data` / `nature-figure` 等，本技能只做原生可编辑层或版式整合。
- 照片、电镜图、实验示意图的"插画化" → 用 `academic-figure-prompt` 写生图提示词。
- 复杂统计图（生存曲线、热图、地图等）不要硬画：用绘图库生成数据图后用 `image` 嵌入（见 references/chart-patterns.md 的边界说明），或改用 `r-graph-gallery` / 对应数据图技能。

## 硬性原则（与预设十条硬规则一致）

1. **先契约后画图**：动手前写 `figure_contract.json`（`claim` 一句话；`regions`、`components`、`relations`、`reading_order`、`required_labels`、`verified_numbers`、`palette`、`typography`、`constraints`）。
2. **不伪造、不篡改**：图里出现的每个数字都要能在 `verified_numbers` 或元素 `meta.data_source` 里找到出处；图表元素必须带 `meta.chart_id` + `meta.data_source` + `meta.data_values`；不确定的数字不要画进去。
3. **原生可编辑**：文字用 `text` 元素（绝不把文字转路径、不把整图当 image 贴进去）；整图 `image` 面积不得超过画布 60%、所有 `image` 合计不超过 85%。
4. **一图一核心信息**：多面板每面板独立成立；分区/组件/关系与契约一一对应。
5. **图注写统计口径**：误差棒含义、n、检验方法写进图注或契约的 `source.grounded_facts`（本技能的检查器不校验统计过程，只校验声明；统计口径仍按预设规则写进交付说明）。
6. **出图后必须看图**：渲染后必须用 `read_image` 读 `final.png` 自检（裁切、重叠、图例、对齐、颜色可区分），再决定补丁。
7. **不编造期刊规格**；尺寸/字体/格式以目标期刊 Author Guidelines 为准。

## 工作流（S0 → S5）

| 步骤 | 做什么 | 产出 |
|---|---|---|
| S0 契约 | 填 `figure_contract.json`（可先 `new` 或用 `fa_drafts.make_contract`）。分区 bbox 用画布坐标（pt，1 in = 72 pt）或归一化提示。 | `figure_contract.json` |
| S1 搭建 | 写 `build_*.py`，用 `fa_kit.Scene`（card / box_text / arrow_between / bar_panel / text / rect / ellipse / polygon / polyline / image）把元素落到场景；每个元素都打 `region`/`component`/`relation` 标签；场景 `attach_contract`。输出 `scene.json`。 | `scene.json`、`build_*.py` |
| S2 渲染 | `python scripts/figarchitect.py render scene.json --out out`（或 `build` 脚本里直接调 `fa_render.render_files`）。生成 `final.svg`（原生 text）、`final.pdf`（矢量）、`final.png`（300 dpi 预览）。 | `final.svg` / `final.pdf` / `final.png` |
| S3 检查 | `python scripts/figarchitect.py check scene.json --out out`。检查器输出 `check_report.json`：errors / warnings / stats / 每条 issue 的位置与 id。 | `check_report.json` |
| S4 读图 | `read_image out/final.png`，逐项看：文字是否被裁切/溢出、刻度是否重叠、图例是否遮数据、箭头是否穿过文字、子图是否对齐、颜色是否可区分。并把肉眼发现的问题记成列表。 | 问题列表（附 element id） |
| S5 补丁循环 | 把「检查器 errors/warnings + 读图发现」合并成 `ops.json`（按 id 的 add/replace/set/remove），`patch scene.json --ops ops.json` 升 revision，回到 S2。一般 2–3 轮收敛；停止条件：检查器 `ok=true`、无 errors，读图确认无视觉问题，且契约里 `must` 组件/关系/标签全覆盖。 | 新 `scene.json`（带 revision + history）、新报告 |

快速开始：
```powershell
python scripts/figarchitect.py new my_fig --width 7 --height 3.2 --title "Figure 1"
# 编辑 my_fig/figure_contract.json 与 my_fig/build_figure.py 后：
python scripts/figarchitect.py render my_fig/scene.json --out my_fig/out
python scripts/figarchitect.py check  my_fig/scene.json --out my_fig/out
# 读图后写 ops.json，再：
python scripts/figarchitect.py patch  my_fig/scene.json --ops my_fig/ops.json
```
自测：`python scripts/figarchitect.py smoke --out .\smoke`（会跑自带示例 `templates/demo_build.py`，覆盖 card/arrow/bar chart/误差棒/契约检查/补丁全链路）。

## 文件一览

```
figarchitect/
├─ SKILL.md
├─ SOURCE.md                     上游信息、许可状态与去向（引用来源）
├─ LICENSE                       （本技能原创部分 MIT）
├─ scripts/
│  ├─ figarchitect.py            CLI：new / validate-contract / validate-scene / render / check / patch / smoke
│  ├─ fa_kit.py                  场景搭建工具：Scene（card、box_text、arrow_between、bar_panel、legend_h…）
│  ├─ fa_contract.py             fig-contract/v1 校验与模板
│  ├─ fa_scene.py                fig-scene/v1 校验、bbox、apply_patch_ops
│  ├─ fa_text.py                 文本测量/换行（CJK 支持）；与渲染共用同一布局
│  ├─ fa_render.py               场景 → 原生 SVG（文字是 <text>）
│  ├─ fa_raster.py               SVG → PDF（本机 Edge headless 打印），PDF → PNG（PyMuPDF，300 dpi）
│  ├─ fa_checks.py               原生检查器（契约覆盖/布局/对比度/数据/可编辑性）
│  ├─ fa_drafts.py               contract / scene 的 JSON 草稿助手
│  └─ fa_common.py               颜色、几何、JSON 工具
├─ templates/
│  ├─ demo_build.py              可跑通的示范（本文件自测用）
│  └─ starter_build.py           `new` 生成的项目起点
└─ references/
   ├─ workflow-and-checks.md     检查码 → 修复动作对照、停止条件、边界与局限
   ├─ contract-schema.md         fig-contract/v1 字段说明与示例
   ├─ scene-schema.md            fig-scene/v1 元素类型、meta 约定、patch ops 语义
   └─ chart-patterns.md          原生图元画常见图型（折线、散点、分组柱、误差棒、热图、嵌入数据图的边界）
```

## 本机依赖与工具链（Windows / PowerShell 7）

- Python：一律用 `python`（`python3` 是商店占位存根）；脚本头部已 `sys.stdout.reconfigure(encoding="utf-8")`。
- 渲染：`final.svg` 由 `fa_render` 纯 Python 生成，无第三方依赖（除 Pillow 用于文本测量，缺失时按字符估算）。
- 光栅/PDF：`fa_raster` 用本机 Edge（或 Chrome）`--headless=new --print-to-pdf` 打印 SVG，再用已装的 `pymupdf` 存 300 dpi PNG；脚本自动定位 `msedge.exe`，可用环境变量 `FIGARCHITECT_BROWSER` 覆盖。PDF 页面 = 画布英寸尺寸（Chromium 会做 ~0.01 in 级取整，PNG 高度可能少 1–2 px，属正常）。
- 无 Edge 会报 `RasterError`：此时仍可交付 `final.svg`；要 PNG 请安装 Edge/Chrome 或改用其他方式光栅化（并把这一步写进交付说明）。
- 不依赖 matplotlib / R / 网络 / 生图模型；不联网。

## 场景搭建要点（详细见 references/scene-schema.md）

- 所有坐标单位是**点**（1 in = 72 pt），画布 `canvas.width_in/height_in` 用英寸。y 轴向下（SVG 坐标）。
- 每个元素必须有唯一 `id`、带 `meta`：`region_id` / `component_id` / `relation_id` 要与契约里的 id 一致；卡片用 `meta.role="card"`，箭头用 `meta.role="edge"`。
- 文本两种定位：`text`（点定位：`x`,`y` 为首基线，`anchor=start|middle|end`）与 `box_text`（盒定位：`box` 内按 `align`/`valign` 排列，`wrap=true` 自动换行）。`card()` 已内置标题/正文/角标三件套。
- 字号 6–10 pt（默认 8）；`min_pt` 不得小于 6；字体名要写进契约 `typography.allowed_fonts`，默认 `Arial`（中文期刊改 `Noto Sans SC` 并在场景里统一设置）。
- 连线用 `arrow_between`（正交折线 + 箭头），跨区关系记得 `relation="L1"` 之类与契约 `relations` 对上。
- 简单柱状/分组柱状用 `bar_panel`（自动带 meta 数据溯源）；其他图型用原生图元自己画（见 references/chart-patterns.md）。
- 写场景用 `fa_kit.Scene.write` / `fa_drafts.make_scene`，不要手搓长 JSON 字符串。

## 检查器会抓什么（详见 references/workflow-and-checks.md）

- **错误**：契约/场景 schema 问题（缺字段、重复 id、非法颜色、非法枚举）、`scene.stale_contract`（契约改过没重建场景）、`contract.missing_component`（must 组件没元素带它的 `component_id`）、`contract.missing_relation`、`contract.missing_region`、`text.overflow_width` / `text.overflow_height` / `text.unbreakable_token`、`text.min_font`、`layout.bounds_outside`、对比度不足、图表缺 `data_source`、图表元素值不在 `data_values` 里、有误差棒但没写 `error_meaning`、`editability.whole_image`、`svg.audit` 失败等。
- **警告**：字体未声明、数字未列入 `verified_numbers`（审核数据保真）、`text.overlap`、`text.edge_crossing`、卡片重叠、off-palette 颜色、描边对比度、未在 reading_order 中的分区等。
- 修复优先按检查报告里的 `ids` 找元素 → 改样式/位置/文本 → 重新渲染 → 重新读图。**不要为了让检查变绿而删掉内容、改小字号糊弄或隐藏数据**。

## 交付清单（每次成图）

`final.svg`（原生可编辑矢量，文字可编辑）+ `final.pdf`（矢量，投稿/附件用）+ `final.png`（300 dpi 预览，给 read_image 自检与插图卡用）+ `scene.json`（含 revision/history）+ `figure_contract.json`（图契约，含 source 与 grounded_facts）+ `check_report.json` + `build_*.py`（可复跑脚本）+ 一段说明（数据来源、统计口径、是否需要微调）。图内文字默认英文；中文期刊/汇报才用中文并在场景里显式设 CJK 字体（`Noto Sans SC`），同时设了负号方框修复说明。

## 常见陷阱

- 别用 `x`/`y` 直接摆一大段文字：窄卡片里会溢出 → 用 `box_text(..., wrap=True)` 或 `card()`。
- 箭头别用斜线硬连：用 `arrow_between` 的正交路由，跨卡片时给 `stub` 并检查是否穿字。
- `bar_panel` 只画柱状：`values` 与 `labels` 必须同长，`data_source` 必填且是真的来源；误差棒必须给 `error_meaning`（如 "SD" / "SEM" / "95% CI"）。
- 画布尺寸按目标：单栏 3.5 in / 双栏 7 in；改宽高后所有坐标按 pt 重排。
- 画完先看 `check_report.json` 再看 `final.png`；检查器绿了不等于好看，读图发现的问题同样要写进 ops。
