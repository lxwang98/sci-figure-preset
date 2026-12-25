# fig-scene/v1 — 场景字段、meta 约定与 patch ops

场景是图的**可编辑对象**：元素按自下而上的绘制顺序放在 `elements` 数组里，每个元素有唯一 `id` 和类型。单位是 pt（1 in = 72 pt），y 轴向下。所有值都平铺在元素上（不嵌套 style/geometry 对象），方便按字段打补丁。

## 顶层

```json
{
  "schema": "fig-scene/v1",
  "revision": 1,
  "title": "optional",
  "canvas": {"width_in": 7.0, "height_in": 3.2, "background": "#FFFFFF"},
  "contract": {"path": "figure_contract.json", "sha256": "<canonical-json sha256>"},
  "elements": [],
  "history": []
}
```
- `contract.path` 相对场景文件所在目录；`sha256` 是解析后契约的 canonical JSON 哈希（`fa_common.sha256_json`），换格式不失效、改内容即失效。
- `history` 由 `apply_patch_ops` 维护（保留最近 30 条）。

## 元素类型

| type | 必填几何/字段 | 说明 |
|---|---|---|
| `text` | `text`；点定位：`x`,`y`（首基线），`anchor`=start/middle/end；或盒定位：`box`=[x,y,w,h] + `align`/`valign`/`wrap` | 原生 `<text>`，支持 `size` 4–72、`font`、`weight`、`style`、`color`、`line_height` 0.8–3.0 |
| `rect` | `x`,`y`,`w`,`h`；`fill`/`stroke`/`stroke_width`，可选 `rx`、`dash`、`opacity` | 圆角矩形可当卡片/节点/色块 |
| `ellipse` | `cx`,`cy`,`rx`,`ry` | 圆形/椭圆 |
| `polygon` | `points` ≥ 3 个 `[x,y]` | 三角形、菱形、箭头头部等 |
| `polyline` | `points` ≥ 2 个 `[x,y]`；`stroke`、`stroke_width`，可选 `dash`、`arrow_start`、`arrow_end`、`arrow_size` | 折线/箭头；箭头在端点处按线端缩进，避免超出 |
| `image` | `x`,`y`,`w`,`h`,`href` | 图片路径（相对场景目录）或 data URI；`.svg` 也可嵌入（作为整体图片，内部文字不可单独编辑） |

通用可选字段：`opacity` 0..1、`meta` 对象。文本元素还有 `region_id` 不放在元素顶层——**所有归属都写在 `meta` 里**。

## meta 约定（检查器靠它做契约覆盖与数据审计）

| meta 键 | 作用 |
|---|---|
| `region_id` | 对应契约 `regions[].id`；每个分区至少要有一个元素带它 |
| `component_id` | 对应契约 `components[].id`；must 组件至少一个元素带它，否则 error |
| `relation_id` | 对应契约 `relations[].id`；必须关系至少要有一个箭头/连线元素带它 |
| `role` | 自由角色名，建议：`card` / `title` / `body` / `badge` / `edge` / `bar` / `tick` / `value` / `error-bar` / `legend` / `chart-title` / `chart-axis` / `category-label`。检查器用它做卡片重叠检查（role 为 card/node 的 rect） |
| `chart_id` | 同一图表的元素共享同一 `chart_id`，检查器把它们归组 |
| `data_source` | 图表组必填（否则 error）；写清数据文件/论文/表格位置 |
| `data_values` | 数值列表：该图表声称绘制的数据；元素 `meta.data_value` 必须在其中（否则 error） |
| `error_bar` + `error_meaning` | 有误差棒元素时，组内必须给 `error_meaning`（SD / SEM / 95% CI / n 等） |
| `ignore_numbers` | 置 `true` 时跳过 `fidelity.unverified_number` 数字审计（只给结构性刻度/编号用） |
| `allow_edge_overlap` | 置 `true` 时跳过该文本与连线相交的警告（正文被边压住时通常该改布局而不是关检查） |

`fa_kit.Scene` 的所有方法都把 `region`/`component`/`relation` 自动写进 `meta`，`card()`、`arrow_between()`、`bar_panel()` 也带好上述角色与数据键。

## patch ops（按对象 id 修改，自动 revision+1）

`ops.json` 是操作数组（最多 64 条），`python scripts/figarchitect.py patch scene.json --ops ops.json [--out scene.json]`：

```json
[
  {"op": "set", "id": "card-scene-body", "fields": {"color": "#222222", "size": 6.8}},
  {"op": "replace", "id": "chart-score-bar1", "element": {"id": "chart-score-bar1", "type": "rect", "...": "..."}},
  {"op": "add", "element": {"id": "note-1", "type": "text", "...": "..."}, "index": 3},
  {"op": "remove", "id": "arrow-old"}
]
```
- `set`：`fields` 为要覆盖的字段，值为 `null` 时删除该字段；不能改 `id`/`type`。
- `replace`：整元素替换，`element.id` 必须等于目标 id。
- `add`：`id` 不能已存在；`index` 可选（缺省追加到末尾）。
- `remove`：删除元素。
- 校验失败会抛 `ValueError` 并列出 `ops[i]` 原因，**不会写半截文件**。
- 每次成功 patch 追加一条 `history` 记录（含时间、note、变更摘要），并保留最近 30 条。

## 场景搭建 API 速查（fa_kit.Scene）

```python
from fa_kit import Scene, OKABE_ITO, tint
s = Scene(7.0, 3.2, family="Arial", base_pt=8.0)
s.attach_contract("figure_contract.json", "<path to contract file>")

s.card("card-1", [14, 16, 152, 98], badge="A", title="Contract",
       body="claim · regions · components · relations",
       fill=tint(OKABE_ITO["blue"], .9), stroke=OKABE_ITO["blue"],
       region="plan", component="C-contract")
s.text("note-1", 14, 180, "caption", size=7, region="plan", component="C-contract")
s.box_text("note-2", [14, 186, 200, 12], "wrapped long text", size=7, wrap=True)
s.ellipse("dot-1", 40, 40, 4, 4, fill=OKABE_ITO["orange"], region="plan", component="C1")
s.polyline("line-1", [(0, 0), (20, 0)], stroke="#333", arrow_end=True)
s.arrow_between("arrow-1", box_a, box_b, from_side="right", to_side="left",
                region="plan", component="C1", relation="L1")
s.bar_panel("chart-1", [14, 132, 240, 92], ["A", "B"], [11.7, 14.1],
            data_source="paper Table 2", errors=[0.4, 0.5], error_meaning="SD (n = 3)",
            region="evidence", component="C-evidence")
s.legend_h("legend-1", 14, 60, [{"label": "Ours", "color": "#0072B2"}])
s.write("scene.json")
```
几何助手：`inset(box, dx)`、`row(box, n, gap, weights)`、`column(...)`、`gridbox(box, cols, rows, gapx, gapy)`、`side_anchor(box, side, frac)`、`route_ortho(p1, s1, p2, s2, stub)`。

## 渲染输出

`render_files()` 写出 `final.svg`、`final.pdf`、`final.png`。SVG 上每个元素带 `data-fa-id`，文字是 `<text>`（多行拆成 `<tspan>`，不转路径），图片以 base64 内嵌。用 Illustrator/Inkscape/Figma 打开 SVG 或 PDF 即可逐项改字改色。
