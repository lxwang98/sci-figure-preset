# 原生图元画常见图型（+ 何时改用数据图技能）

所有原生图元都在 pt 坐标里画（y 向下）。`fa_kit.Scene` 提供 `rect / ellipse / polygon / polyline / text / box_text / card / arrow_between / bar_panel / legend_h`。颜色用 Okabe-Ito（`OKABE_ITO`）或契约声明的调色板。

**数据溯源是硬要求**：手画图表时，把同一图表的元素归到同一个 `meta.chart_id`，并在组内至少一个元素上写 `meta.data_source` 与 `meta.data_values`，每个数据元素写 `meta.data_value`。可以给自己的小助手统一带 `meta={...}`。

## 1. 简单/分组柱状图

- 简单柱：`bar_panel(id, box, labels, values, y_label=..., y_max=..., data_source=..., errors=..., error_meaning=..., title=...)`。
- 分组柱：给每组放一个 `bar_panel`（各自 `box`、`colors`、相同的 `y_max` 与 `data_source`），或者用 `gridbox` 划槽、手画 rect + 数值标签 + 误差棒。手画时每个柱 `rect` 都要带 `{"chart_id": "chart-x", "data_source": "...", "data_values": [...], "data_value": v, "role": "bar"}`；误差棒 polyline 带 `role="error-bar", error_bar=True, error_meaning="SD (n=5)"`。
- Y 轴要 0 起点（除非有充分理由，并在图注里写清截断）；柱宽不要撑满槽（`bar_w ≈ 0.56·slot`）。

## 2. 折线 / 置信带

```python
# 先铺 CI 带（polygon，低透明度），再画折线，再画点
upper = [(x, y_hi) for x, y_hi in zip(xs, hi)]
lower = [(x, y_lo) for x, y_lo in zip(xs, lo)]
s.polygon("band-1", upper + lower[::-1], fill="#0072B2", opacity=0.18, stroke="none",
          meta={"chart_id": "chart-1", "data_source": "data/fig2.csv", "data_values": vals})
s.polyline("line-1", list(zip(xs, ys)), stroke="#0072B2", stroke_width=1.4,
           meta={"chart_id": "chart-1", "data_source": "data/fig2.csv", "data_values": vals})
# 数据点（有空缺就断开折线，不要连过去）
for i, (x, y) in enumerate(zip(xs, ys)):
    s.ellipse(f"pt-{i+1}", x, y, 2.2, 2.2, fill="#FFFFFF", stroke="#0072B2", stroke_width=1.0,
              meta={"chart_id": "chart-1", "data_source": "data/fig2.csv", "data_values": vals,
                    "data_value": y, "role": "point"})
```
- 轴：`polyline` 画 L 形；刻度线短（2–3 pt），刻度数字 6–7 pt；轴标题用 `text`。
- 折线不要连分类点（scipilot-figure 的经典拦截项）；x 为时间/连续量时才连线。
- 缺测：留空并加图注说明，不要用 0 填补。

## 3. 散点 / 分布

- 散点：`ellipse`（`rx=ry=1.6..2.4`），分组用颜色 + 不同描边/形状（方=rect，三角=polygon）实现冗余编码。
- 抖动/蜂群/小提琴这类高密度分布：原生图元不划算 → 用 matplotlib/seaborn 出矢量图后 `image` 嵌入（见文末边界）；或改用 `scipilot-figure` 推荐的云雨图模板。
- 均值±误差棒：点+竖线+端帽，必须写 `error_meaning`。
- 别用柱高代替小样本均值（n<10 时优先点图/条带图）——这是检查器之外的统计口径规则。

## 4. 热图 / 矩阵

```python
n = len(labels)
cells = gridbox([x0, y0, W, H], n, n, gapx=0.6, gapy=0.6)
for i, row in enumerate(values):          # 行
    for j, v in enumerate(row):           # 列
        b = cells[i * n + j]
        s.rect(f"cell-{i+1}-{j+1}", b, fill=color_of(v), stroke="none", rx=0.8,
               meta={"chart_id": "heat-1", "data_source": "data/fig3.csv",
                     "data_values": flat_values, "data_value": v, "role": "cell"})
```
- 用同一色阶（单色系 sequential），配离散 legend 条 + 最小/最大刻度标注；标注 `min`, `max` 的文字要么列进 `verified_numbers` 要么 `ignore_numbers`。
- 分类标签用 `box_text(..., wrap=False)`，太挤就旋转不了（本渲染器不支持文字旋转）→ 换短标签或换图型（`gridbox` 列宽≥最长标签宽）。

## 5. 多面板 / 框架图

- 用 `gridbox(box, cols, rows, gapx, gapy)` 或 `row/column` 划槽；面板字母（A/B/C）用 `circle` + `box_text(weight="bold")` 或直接 `text`，左上角留 6 pt 边距。
- 每个面板单独设一个 `region` 与 `component`，`reading_order` 按阅读顺序；箭头跨面板时写 `relation`。
- 面板内字号比面板间标题小一档（如标题 8.5–9 pt，正文 6.8–7.2 pt，刻度 6–6.5 pt）；同一层级字号保持一致。

## 6. 图标 / 简单图形

用 `polygon`、`ellipse`、`rect` 组合出简单示意图标（圆形=细胞、圆角矩形=模块、菱形=判断、三角=输入数据、箭头=流向）。复杂插画/照片**不要**用图元硬画，放到 `image` 里或改用 `academic-figure-prompt` / `gpt-image` 生成。

## 7. 什么时候该嵌入数据图（`image`）而不是硬画

适合嵌入：
- 生存曲线 / ROC / 热图 / 地图 / 小提琴 / 山脊 / 网络图 / 大量数据点的散点图，matplotlib/R 已有成熟图形语法。
- 嵌入后仍满足可编辑性约束：单张 image ≤60% 画布、所有 image 合计 ≤85%，主图文字仍是原生 `<text>`。

嵌入步骤：
1. 用 `paper-figure` / `plot-from-data` / `nature-figure` / R 脚本按目标尺寸出 **SVG 或 300–600 dpi PNG**（推荐矢量 SVG，颜色与字体与主图一致）。
2. 把文件放图目录（如 `assets/panel_b.svg`），在 `fa_kit` 里 `s.image("panel-b", [x, y, w, h], "assets/panel_b.svg", component="C-panelb", region="R2", meta={"chart_id":"chart-2","data_source":"results/roc.csv"})`。
3. 该面板在契约里 `representation` 写 `python-chart` 或 `asset`，并附 `data_source`；图注写清统计口径。
4. 嵌入的 SVG 作为**整体图片**导出，内部文字在主图 SVG 里不可单独编辑——若期刊要求所有文字可编辑，就必须用原生图元重画，或把该面板交给数据图技能单独出图。

## 8. 快速自检清单（画完对照）

- [ ] 每张图表组有 `chart_id` + `data_source`；数据元素 `data_value` 能在 `data_values` 里找到。
- [ ] 误差棒有 `error_meaning`；分类点没被连成线；Y 轴 0 起点或有说明。
- [ ] 刻度/轴标题/图例不压数据、不出画布；数值标签不叠在别的元素上。
- [ ] 颜色只用契约调色板 + 中性色；关键差异不只靠颜色（形状/线型/标签冗余）。
- [ ] 文字都是原生 `text`，没有转路径；嵌入图占比不超限。
- [ ] 图内数字都能溯源到 `verified_numbers` 或 `data_source`。
