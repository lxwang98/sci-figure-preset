# 本 bundle 的本地说明

本目录是「科研绘图模式」（preset id: `sci-figure`）的 DSH Agent 预设 bundle，
内容来自 <https://github.com/lxwang98/sci-figure-preset>（v1.1.0，2026-12-25）
加上 4 个未随仓库分发的上游技能，以及本机的少量适配。
v1.1.0 新增原创技能 `figarchitect`（FigArchitect 式原生可编辑图工作流），
预设技能数 16 → 17。

## 哪个文件生效

- **生效**：`cordis.patch.yml` —— `package.json` 里 `dsh.bundle.patch` 指向它，
  宿主只读这个文件。
- **仅作上游参考**：`agent.cordis.yml`（仓库原版组合）、`preset.yml`（仓库原版声明）、
  `README.md`、`docs/SOURCES.md`、`LICENSE`。改这些不会影响运行。

## 与仓库原版的差异（本地适配，均为 0.2.x 运行时约束）

1. `workflow-ptc` 代替仓库的 `workflow-worker-thread`（本机宿主只装了前者）。
2. persona 不写 `{{cwd}}` 占位符 —— 工作目录由 harness 的 runtime-context 段注入。
3. 技能目录用 `createRequire(baseUrl).resolve('@local/dsh-preset-sci-figure/package.json')`
   的 dirname 拼接，而不是仓库的 `new URL('skills/', baseUrl)`。
4. 不声明 `backgroundMode: continuable`（宿主层 `tool-subagent*` 为 inactive，
   schema 校验不到该字段，改动有挂载风险）。
5. persona「本机工具链」一节按本机实测重写：已装的 Python/R 包、Noto Sans SC /
   Noto Serif SC 中文字体、Graphviz / TinyTeX 可用、researchclaw 与 gpt-image-cli 不可用。
6. preset `description` 采用仓库 `preset.yml` 的完整描述。

## 技能

`skills/` 下 17 个技能：13 个来自仓库（12 个上游 MIT/Apache 技能 + 本项目原创的
`figarchitect`），4 个（academic-paper-figures、scientific-figure-making、
mathmodel-figure-templates、plot-from-data）由 `install-remaining.ps1 -FromRepo` 从各上游拉取。
`skills/academic-figure-skill/assets/figures/` 下的图集脚本仓库未收录，本地保留。

`skills/paper-framework-studio/SKILL.md` 末尾带一段
「Local-environment override」—— 本机没有任何生图通道，必须解除技能里的
image-route lock，否则 S2/S5 会死锁。**更新技能时不要丢掉这一段。**

`skills/figarchitect/` 为纯本地实现，不调用 LLM、不联网。渲染 PNG/PDF 依赖本机
Chromium/Edge 无头模式 + PyMuPDF（已装）；若 Edge 路径变化，用环境变量
`FIGARCHITECT_CHROME` 指定浏览器可执行文件。

## 依赖

Python（3.13.7，`C:\Users\wanglinx\AppData\Local\Programs\Python\Python313\python.exe`）：
绘图主链见 persona；另装 statannotations / sankeyplot / qutip / pymatgen / mp-api /
pymoo / simpy / astropy / opencv-python / scholarly / defusedxml / pdf2image。
`researchclaw`、`torch`、`timesfm`、`gpt_image_cli` 未装（原因见 persona）。
`sankeyplot` 0.1.0 自身 import 了名为 `sankey` 的顶层包但未随包分发，
本机在 site-packages 下放了一个三行的兼容 shim（`sankey/__init__.py`）。

R 4.6.1：ggplot2 / patchwork / cowplot / survival / GGally / ComplexHeatmap / circlize /
linkET / ggridges / ggnewscale / factoextra / vegan / data.table / svglite / ragg /
extrafont / Cairo。

字体：Noto Sans SC、Noto Serif SC（系统级安装）。
