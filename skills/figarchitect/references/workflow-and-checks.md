# 检查器、修复对照与停止条件

`python scripts/figarchitect.py check scene.json --out out` 写出 `out/check_report.json`：

```json
{"schema": "fig-check-report/v1", "ok": true, "errors": 0, "warnings": 0,
 "issues": [{"code": "...", "severity": "error|warning", "message": "...", "ids": ["..."]}],
 "stats": {...}, "checked": [...]}
```
退出码：有 error 返回 1；加 `--strict` 时 warning 也返回 1。`ok = (errors == 0)`。

## 检查码 → 修复动作

### 契约 / 场景骨架
| 码 | 级别 | 含义 | 怎么办 |
|---|---|---|---|
| `contract.missing` | warn | 没传契约，覆盖/保真检查受限 | 传 `--contract` 或在 `scene.contract.path` 里挂契约 |
| `contract.*`（如 missing_field / region_role / relation_endpoint / palette / typography_* 等） | error/warn | 契约字段不合法 | 按 message 改 `figure_contract.json`；改完重建或 `attach_contract` 后重写 scene |
| `scene.stale_contract` | error | 契约已改而场景没重建 | 重跑 `build_*.py`（会重新 attach），或至少更新 `scene.contract.sha256` |
| `scene.contract_missing_ref` | warn | 场景没记录契约 | 用 `Scene.attach_contract` |
| `scene.bbox_error` | error | 元素几何无法计算 | 查该元素坐标/尺寸是否为数字、矩形宽高是否 >0 |
| `contract.unknown_ref` | error | 元素 meta 指向不存在的分区/组件/关系 | 改 meta 或补契约条目（两边 id 保持一致） |

### 覆盖
| 码 | 级别 | 含义 | 怎么办 |
|---|---|---|---|
| `contract.missing_component` | error（must）/warn（should/optional） | 没有任何元素带该 `component_id` | 给对应元素/卡片加 `component` 标签（`card(..., component="C1")`） |
| `contract.missing_relation` | error（required）/warn | 必须关系没有元素带 `relation_id` | 给对应箭头加 `relation="L1"`，或补箭头 |
| `contract.missing_region` | error | 分区没有元素带 `region_id` | 给该分区内的至少一个元素加 `region` 标签 |
| `contract.region_not_in_order` | warn | 分区不在 `reading_order` | 补入 `reading_order` |
| `contract.required_label_missing` | error | `required_labels` 里某个标签没出现在任何文本 | 补文本（或改 `verified` 契约里写错的标签） |
| `contract.forbidden_label_present` | error | 出现 `forbidden_labels` 里的字符串 | 删掉/替换 |

### 版面与文字
| 码 | 级别 | 含义 | 怎么办 |
|---|---|---|---|
| `text.overflow_width` / `text.overflow_height` | error | 盒内文字宽度/高度超出盒子 | 缩字（不低于 min_pt）、缩短文本、加宽盒子或加高盒子；别把 `wrap` 关掉 |
| `text.unbreakable_token` | error | 一个超长词放不进盒子 | 手动断词或加宽 |
| `text.min_font` | error | 字号小于契约 `min_pt` | 提字号；若必须小，改契约 `min_pt`（但 <6 不利于投稿） |
| `text.font_not_declared` | warn | 字体不在 `typography.allowed_fonts` | 统一字体或把字体加进契约 |
| `text.overlap` | error | 两个 text 的 bbox 重叠 | 挪位置、缩字、缩短文本；真需要叠放时至少确保不是关键正文互压 |
| `text.edge_crossing` | warn | 连线穿过文本 bbox | 改路由（绕行 stub/侧边）、挪文本，或给箭头改 `from_side/to_side`；确认无害再 `meta.allow_edge_overlap` |
| `bounds.outside` | error | 元素超出画布 | 缩回画布内或加大画布（注意目标期刊宽度） |
| `bounds.margin` | warn | 文本距画布边缘 <0.8 pt | 留出安全边距，避免印刷裁切 |
| `layout.overlap_shapes` | warn | 两张卡片（role=card 的 rect）大幅重叠 | 调布局（`row/column/gridbox`） |

### 对比度与配色
| 码 | 级别 | 含义 | 怎么办 |
|---|---|---|---|
| `color.contrast_text` | error（低于 min_contrast）/warn（大字一般 3.0 也提醒） | 文字与其下方背景对比度不足 | 换深色文字/浅底，或调整 `min_contrast`（依据目标期刊要求） |
| `color.contrast_stroke` | warn | 描边对背景对比度 <2 | 加深描边色 |
| `color.off_palette` | warn | 出现调色板外颜色（`strict_palette=true` 时每个都报，否则 >6 个才报） | 收拢到 Okabe-Ito / 声明的颜色 |

### 数据与可编辑性
| 码 | 级别 | 含义 | 怎么办 |
|---|---|---|---|
| `data.chart_missing_source` | error | 某图表组（同 `chart_id`）没有 `data_source` | 给这个图表组元素补 `meta.data_source` |
| `data.chart_value_untracked` | error | 元素的 `meta.data_value` 不在组内 `data_values` | 修数据或修数值标签（`bar_panel` 自动保持一致；手画图元时自己写准） |
| `data.error_meaning_missing` | error | 有误差棒但没写 `error_meaning` | 给误差棒/组元素加 `meta.error_meaning`（写 SD / SEM / 95% CI / n） |
| `fidelity.unverified_number` | warn | 文本里出现未在 `verified_numbers` 的数字 | 核对来源后加入 `verified_numbers`；结构性刻度/编号可 `meta.ignore_numbers=true` |
| `editability.no_text` | error | 场景没有任何 text 元素 | 用原生文本，不要全用图片 |
| `editability.whole_image` | error | 单个 image 面积 >60% 画布或所有 image 合计 >85% | 拆成原生图元/文字；图片只作为数据面板或插画 |
| `editability.image_missing` | error | image href 找不到文件 | 修路径或改用绝对相对路径（相对 scene 文件） |
| `editability.svg_viewbox` / `svg_no_text` / `svg_foreign_object` / `svg_parse` | error | 导出的 SVG 的 viewBox 与画布不符/没有 `<text>`/含 `<foreignObject>`/无法解析 | 用本技能渲染器重新导出；别用把文字描边的导出设置 |
| `editability.svg_text_mismatch` | warn | SVG 的 `<text>` 数与场景 text 数不一致 | 检查是否被外部工具改写；确认无碍后再交付 |

## 修复循环（与 SKILL.md S2–S5 对应）

1. 跑 `render` + `check`，读 `check_report.json` 的 errors 与 warnings；把每个 issue 的 `ids` 记下来。
2. 用 `read_image final.png` 看真实成图，记录检查器抓不到的观感问题（对齐、间隙不均、箭头别扭、留白太空、图例位置、色彩区分）。
3. 合并成 `ops.json`（优先 `set` 改字段，组件大改才 `replace`/重跑 build）。每次补丁后 `patch` → `render` → `check` → `read_image`。
4. **停止条件**：`check` 的 `ok=true`（errors=0；warnings 逐条确认可接受并说明理由），读图无可见缺陷，契约里 must 的组件/关系/标签全部覆盖，且数字均能溯源。通常 2–3 轮。
5. 不要用"删元素/缩字到看不清/隐藏误差棒/把未核对数字加进 ignore"来骗过检查器——检查器只是底线，数据保真与可读性是第一位的。

## 已知边界（如实告知用户）

- 文本测量用 Pillow 按本机字体度量 + 1.015 安全系数；换字体/换平台可能略有差异（±1–2%）。SVG 在别的机器上打开时若字体缺失会被替换，宽度可能变。
- PDF/PNG 由本机 Chromium/Edge 打印 SVG 再经 PyMuPDF 转出；PDF 页面尺寸会被 Chromium 取整到约 0.01 in（例如 7×3.2 in 的图 PNG 可能是 2100×958 而非 960 px 高）。需要逐像素精确尺寸时用 Illustrator/Inkscape 从 SVG 重新导出。
- 检查器不做统计推断、不验证数字真伪、不检查颜色是否色盲可及（只查是否在声明的调色板内）；统计口径与色盲友好需要按预设规则自行把关并把口径写进图注/交付说明。
- 只审计原生元素；嵌入的 `image` 内部文字不可编辑、不受文本检查约束。
- 本技能不调用 LLM、不联网；"规划"/"修订决策"由当前会话的 agent 完成。
