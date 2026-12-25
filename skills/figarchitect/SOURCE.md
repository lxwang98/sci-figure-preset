# SOURCE — figarchitect

| 项 | 内容 |
|---|---|
| 技能名 | `figarchitect`（原创实现，纳入「科研绘图模式」预设 v1.1.0） |
| 方法来源 | arXiv:2612.16979 *FigArchitect: Multimodal Agent Policies for Native Editable Scientific Figure Generation*（上海人工智能实验室 × 香港科技大学，2026-12） |
| 论文页面 | https://arxiv.org/abs/2612.16979 （v1，2026-12-21；36 页；项目页链接见论文） |
| 参考仓库 | https://github.com/SGYSY/FigArchitect （研究代码；**仓库未声明开源许可**，API `license: null`，`/license` 返回 404） |
| 许可结论 | 本技能**未复制**上游仓库的任何源码、数据、提示词或素材。上游论文正文为 CC BY 4.0，但代码/资源无许可 → 只借鉴其**高层方法**（分层图契约 → 图形场景 → 渲染预览 + 运行时诊断 → 局部修补或重建 → 反复迭代），全部实现为本预设作者原创，采用 MIT（见同目录 LICENSE）。 |
| 本地化实现 | `scripts/*.py`（~1800 行）、`templates/*.py`、`references/*.md` 均为原创；不依赖联网、生图模型、Node、npm；仅用本机 Python 3.13 + Pillow（文本测量）+ 本机 Edge headless + PyMuPDF（矢量化/栅格化）。 |
| 与上游的差异 | 上游是 Python+Node 的研究系统（需 OpenAI 兼容网关、模型 API key、npm 依赖，Windows 上未实测）；本技能是**离线、确定性**的轻量复刻：不调用任何 LLM，图的规划与内容由当前会话的 agent 完成，工具只负责契约/场景/渲染/检查/补丁。检查器为自研，非上游复现。 |
| 方法要点对照 | 契约含 claim/regions/components/relations/labels/verified_numbers；场景是持久可编辑对象（`fig-scene/v1`）；渲染后看预览 + 诊断报告；修改按对象 `id` 打补丁并保留 revision/history；原生 SVG 文字保持 `<text>`，不做整图生成、不走 raster→vector。 |
| 版本 | 技能 1.0.0 · 预设 v1.1.0（2026-12-25） |
| 维护 | lxwang98 · https://github.com/lxwang98/sci-figure-preset |

## 引用（若论文中用到该方法论）

> FigArchitect: Multimodal Agent Policies for Native Editable Scientific Figure Generation.
> arXiv:2612.16979, 2026. https://arxiv.org/abs/2612.16979

## 说明

- 上游论文报告的收益数字（Qwen3.8 Flash：CraftBench Overall +11.7%、FigureBench Overall +14.1%；约 93% 成本下降，$1.852→$0.121/图）仅作为示意出现在 `templates/demo_build.py` 的柱状图里，并在契约 `verified_numbers` 与 `data_source` 中标注出处；它们**不是**本技能在本机的实测结果。
- 本技能的检查器不验证统计推断、不验证数字是否来自真实实验——它只检查数字有没有声明出处；数据真伪由使用者与上游技能（sci-visualization / academic-paper-figures 等）把关。
