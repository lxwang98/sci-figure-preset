# 科研绘图模式 · DSH Agent 预设（sci-figure）

一个把 **17 个科研绘图 Skill** 整合在一起的 DSH Agent 预设。装上它，会话里的 Agent
就是一名科研绘图工程师：能写并运行 Python/R 出图脚本、能读回成图做视觉自检、能按目标期刊
规格交付矢量与位图、能画数据图与论文框架图，也能用 AI 生图；**v1.1.0 起新增 FigArchitect
式「分层契约 → 场景图 → 原生可编辑 SVG 渲染 → 自动检查 → 补丁修订」工作流（`figarchitect`）**。

> **这是 Agent 预设，不是 Skill。**
> `preset.yml` + `agent.cordis.yml` 定义一个 Agent 的身份（persona）、工具集与技能路由；
> `skills/` 下的技能是这个 Agent 按需加载的能力包。

## 版本 / Release 信息

- **当前版本：`v1.1.0`（2026-12-25）** —— 新增原创技能 `figarchitect`（FigArchitect 式
  原生可编辑图工作流），预设技能数 16 → 17；预设 description、persona 技能路由与工具链说明
  同步更新。完整变更见 [`CHANGELOG.md`](CHANGELOG.md)，GitHub Releases 页有对应的 `v1.1.0` 标签。
- **上一版本：`v1.0.0`（2026-10-15）** —— 初始整合：16 个科研绘图 Skill、persona 硬规则、
  4 个非宽松许可技能的按需拉取脚本。
- `figarchitect` 技能版本：`1.0.0`（见 [`skills/figarchitect/SOURCE.md`](skills/figarchitect/SOURCE.md)）。
- 引入 `figarchitect` 的缘由：上海人工智能实验室联合港科大开源的
  [FigArchitect](https://github.com/SGYSY/FigArchitect)（论文
  [arXiv:2612.16979](https://arxiv.org/abs/2612.16979)）展示了"分层契约 + 持久场景 +
  预览驱动补丁修订"对原生可编辑科研图的价值。上游仓库**没有 LICENSE**，本预设没有复制其
  代码或模型资产，而是按论文公开方法论在原预设内做了一份清洁室、纯本地的原创实现。

## 仓库内容与许可边界

本仓库**只分发可以再分发的内容**：

| 内容 | 是否入库 | 说明 |
|------|---------|------|
| `preset.yml`、`agent.cordis.yml`、`README.md`、`docs/SOURCES.md` | ✅ | 本项目的组合与人设，作者原创 |
| `overrides/academic-paper-figures/SKILL.md` | ✅ | 本项目的整合正文，作者原创 |
| `skills/figarchitect/`（`figarchitect`） | ✅ | **本项目原创**（清洁室实现），MIT |
| 12 个采用宽松许可（MIT / Apache-2.0 / MIT-0）的技能 | ✅ | 完整入库，各带 `LICENSE` 与 `SOURCE.md` |
| 4 个非宽松许可的技能 | 由脚本拉取 | CC BY-NC 4.0 ×2、作者自定义禁商用 ×1、上游无许可证 ×1 |

入库的 13 个技能及其上游许可：

| 技能 | 上游项目 | 许可 |
|------|---------|------|
| `sci-visualization` | K-Dense-AI/scientific-agent-skills | MIT |
| `nature-figure` | Yuan1z0825/nature-skills | Apache-2.0 |
| `paper-figure` | wanshuiyin/Auto-claude-code-research-in-sleep | MIT |
| `researchclaw-visualization` | aiming-lab/AutoResearchClaw | MIT |
| `gpt-image` | wuyoscar/GPT-Image2-Skill | MIT |
| `scientific-toolkit` | zLanqing/codex-claude-academic-skills | MIT |
| `academicforge-figures` | HughYau/AcademicForge | MIT |
| `scipilot-figure` | Haojae/scipilot-figure-skill | MIT |
| `academic-figure-prompt` | LigphiDonk/academic-figure-generator | MIT |
| `paper-framework-studio` | c-narcissus/paper-framework-figure-studio-pro | MIT-0 |
| `visio-figure-rebuild` | pengjunchi0/codex-visio-paper-figure-skill | MIT |
| `academic-figure-skill` | TingxiYu/academic-figure-skill | Apache-2.0 |
| `figarchitect` | 本项目原创（受 arXiv:2612.16979 启发，未复制上游代码） | MIT |

未入库、由 `install-remaining.ps1` 从上游拉取的 4 个：`academic-paper-figures`（CC BY-NC 4.0）、
`scientific-figure-making`（CC BY-NC 4.0）、`mathmodel-figure-templates`（作者自定义：个人免费、
禁商用、禁闭源分发）、`plot-from-data`（上游未提供许可证）。

每个技能目录内的 `SOURCE.md` 记录上游地址、技能名与改动范围；完整清单、Star 数与整合口径见
[`docs/SOURCES.md`](docs/SOURCES.md)。

## 安装

**要求**：Windows + PowerShell，已安装 [Git](https://git-scm.com/download/win)，并且已经装了 DSH。

```powershell
# 1) 克隆到 DSH 的本地预设目录（目录名必须正好是 sci-figure —— 它就是 preset id；
#    预设根以你所用 DSH 版本为准：旧版声明式预设为 ~\.dsh\.agent-presets\sci-figure，
#    0.2.x bundle 形态预设（本机为 D:\dsh-bundles\sci-figure）另需 package.json +
#    cordis.patch.yml 入口，见 docs/LOCAL-NOTES.md 的结构说明）
git clone https://github.com/lxwang98/sci-figure-preset.git "$env:USERPROFILE\.dsh\.agent-presets\sci-figure"

# 2) 补齐另外 4 个技能（从上游下载，不在本仓库分发）
cd "$env:USERPROFILE\.dsh\.agent-presets\sci-figure"
powershell -ExecutionPolicy Bypass -File .\install-remaining.ps1
```

装完在 DSH Web GUI 的预设/模式选择器里选 **科研绘图模式** 即可（花名册不缓存，无需重启）。

也可以一步到位（把仓库内容与那 4 个技能一起装到预设目录）：

```powershell
git clone https://github.com/lxwang98/sci-figure-preset.git "$env:TEMP\sci-figure"
powershell -ExecutionPolicy Bypass -File "$env:TEMP\sci-figure\install-remaining.ps1" -FromRepo
```

## 怎么用

开新会话后直接说需求，Agent 会按 persona 里的路由挑技能：

- 「这批数据帮我出一张方法对比图，投 ICML」→ `plot-from-data` / `paper-figure`
- 「我不知道这些数据该用什么图」→ `scipilot-figure`
- 「画一个方法总览框架图，先给我三个候选」→ `paper-framework-studio`
- 「画一张**全文字可编辑**的框架图/流程图，按 FigArchitect 式契约 → 场景图 → 渲染 → 检查 → 补丁走」→ `figarchitect`
  （技能自带 `scripts/figarchitect.py`：`new` / `render` / `check` / `patch` / `smoke`；
  纯本地渲染 SVG + 矢量 PDF + 300 dpi PNG，不联网、无 API key）
- 「复刻这张云雨图 / 泰勒图」→ `mathmodel-figure-templates`
- 「我要投稿的图，按 APA 格式检查一遍」→ `academic-paper-figures`
- 「做一个四面板主图，闭环自审」→ `academicforge-figures`
- 「写一段 NanoBanana 提示词」→ `academic-figure-prompt`；「直接生成图」→ `gpt-image`
- 「这张图用 Visio 重画成可编辑的」→ `visio-figure-rebuild`（需本机装 Visio）

## 行为约定（persona 里的硬规则）

- 不改数据、不编造：不得为好看而隐藏/增强数据点或静默截断坐标轴。
- 动手前先确定目标期刊、这张图的科学结论、统计口径与交付格式。
- 默认 300 dpi + 矢量（PDF/SVG，文字可编辑）、单栏 3.5 in / 双栏 7 in、字号 6–10 pt、
  色盲友好配色；图内文字默认英文。
- **出图后必须用 `read_image` 读回成图自检**（裁切、刻度重叠、图例遮挡、子图对齐），
  不合格就回改重渲——不交付没看过的图。
- 图与可复现脚本一起交付；误差棒含义、样本量、检验方法必须写进图注或交付说明。

## 依赖

- Python 3.11+：`matplotlib` / `seaborn` / `numpy` / `pandas` / `scipy` / `Pillow`
  （`scienceplots`、`plotly` 按需 `pip install`）。
- R 4.x + `ggplot2`（可选，`nature-figure` 的 R 分支用）。
- PowerShell（Windows）；`visio-figure-rebuild` 的 `.ps1` 脚本需要本机安装 Visio 桌面版。
- `gpt-image` 需要 `OPENAI_API_KEY` 与 `gpt-image` / `uv` CLI，调用会产生 OpenAI 费用。
- `figarchitect`：Python 3.11+、`Pillow`、`PyMuPDF`、以及本机一个 Chromium/Edge 浏览器
  （把 SVG 无头打印成矢量 PDF 再转 300 dpi PNG；换浏览器路径用环境变量 `FIGARCHITECT_CHROME`）。
  纯本地运行，不联网、不需要任何 API key。

## 体积

约 **83.0 MB / 4800+ 文件**（v1.1.0），其中绝大部分来自两个技能自带的素材：
`nature-figure/assets`（28 MB，第三方 figures4papers 参考图）与
`paper-framework-studio/assets`（35 MB，3976 个矢量素材 + 子类型图集）。
如需瘦身可删除这两处 `assets/`（技能正文仍可用，只是正文里指向图片的引用会失效），
或改用 Git LFS：

```powershell
git lfs install
git lfs track "*.png" "*.pptx"
git add .gitattributes
```

## 许可

- 本项目原创部分（组合、persona、文档、`overrides/`、`skills/figarchitect/`）：**MIT**，见 [`LICENSE`](LICENSE)。
- 上游 `SGYSY/FigArchitect` 仓库未提供许可证（论文 CC BY 4.0）；本仓库不含其任何代码、
  模型权重或资产，`figarchitect` 为清洁室原创实现。
- `skills/` 下每个技能的内容版权归各自上游作者所有，许可见该目录内的 `LICENSE` 与 `SOURCE.md`；
  再分发或商用前请逐一核对。
- 特别注意：脚本拉取的 4 个技能中含 **CC BY-NC 4.0（禁止商业用途）** 与
  **作者自定义禁商用条款**，请勿用于商业项目。
