# fig-contract/v1 — 图契约字段说明

契约是这张图的**验收标准**：检查器按契约查覆盖、查数据出处、查字号与配色。先写契约再搭场景；契约改了要重建/重新 `attach_contract`（否则会报 `scene.stale_contract`）。

## 顶层字段

| 字段 | 必填 | 说明 |
|---|---|---|
| `schema` | ✅ | 固定 `"fig-contract/v1"` |
| `title` | ✅ | 非空字符串 |
| `claim` | ✅ | 一句话科学结论；>280 字符给警告 |
| `figure_type` | 建议 | `framework` / `pipeline` / `mechanism` / `schematic` / `data` / `mixed` / `graphical-abstract` / `workflow`；未知值仅警告 |
| `venue` | 建议 | 目标期刊/会议或 "internal" |
| `canvas` | ✅ | `{"width_in": 7.0, "height_in": 3.2, "background": "#FFFFFF"}`；1..20 in；>7.5 in 宽给警告 |
| `regions` | ✅ | 非空分区列表，见下 |
| `components` | ✅ | 非空组件列表，见下 |
| `relations` | ✅ | 关系列表（可为空列表） |
| `reading_order` | ✅ | 分区 id 的顺序列表；漏掉的分区给警告 |
| `required_labels` | 建议 | 必须出现在任意文本里的字符串列表（大小写不敏感、空白归一） |
| `forbidden_labels` | 建议 | 不允许出现的字符串列表（如 `TODO`、`placeholder`） |
| `verified_numbers` | 建议 | 已核对过的数字字符串，如 `["11.7", "n = 42"]` 中的数字部分；图里出现未列出的数字会给 `fidelity.unverified_number` 警告 |
| `palette` | ✅ | `{"name": "okabe-ito", "colorblind": true, "colors": {"primary": "#0072B2", ...}}`；`colors` 必须是非空对象、值都是合法颜色 |
| `typography` | ✅ | `{"font_family": "Arial", "base_pt": 8.0, "min_pt": 6.0, "allowed_fonts": ["Arial"]}`；base 6–10 pt（否则警告），min ≥5，min>base 警告 |
| `constraints` | ✅ | `{"editable_text": true, "no_whole_image": true, "min_contrast": 4.5, "strict_palette": false}`；前两个必须为 `true`，`min_contrast` 在 1..21 |
| `source` | 建议 | `{"kind": "manuscript", "citation": "...", "figure_number": "", "grounded_facts": [...]}`；缺失时只给警告，但不是对象会报错 |

### region

```json
{"id": "plan", "role": "工作区", "label": "Plan", "bbox_hint": [0.02, 0.03, 0.33, 0.45]}
```
- `id` 唯一且不能与组件 id 重名；`role` 缺失仅警告；`bbox_hint` 是 0..1 归一化 `[x, y, w, h]`（可选，仅提示）。

### component

```json
{"id": "C-contract", "region_id": "plan", "label": "Contract",
 "representation": "native", "priority": "must", "must_show": ["claim", "regions"]}
```
- `region_id` 必须存在；`label` 缺失警告；`representation` ∈ `native` / `python-chart` / `asset`，其中 `python-chart` 必须带非空 `data_source`；`priority` ∈ `must` / `should` / `optional`（缺省视为 must）；`must_show` 为字符串列表（仅声明，不自动检查）。

### relation

```json
{"id": "L1", "source": "C-contract", "target": "C-scene", "kind": "flow",
 "label": "plan", "required": true}
```
- `source` / `target` 必须是组件 id；`kind` ∈ `flow` / `feedback` / `inhibition` / `regulation` / `association` / `contains` / `sequence`；`required` 缺省 true（缺元素时 error），false 时缺失只 warning。

## 最小可用示例

```json
{
  "schema": "fig-contract/v1",
  "title": "Figure 1. Method overview",
  "claim": "Our pipeline reduces viewer cost by separating claim, scene and verification.",
  "figure_type": "framework",
  "canvas": {"width_in": 7.0, "height_in": 3.2, "background": "#FFFFFF"},
  "regions": [
    {"id": "R1", "role": "stage", "label": "Plan", "bbox_hint": [0.02, 0.05, 0.30, 0.55]},
    {"id": "R2", "role": "stage", "label": "Build", "bbox_hint": [0.35, 0.05, 0.30, 0.55]}
  ],
  "components": [
    {"id": "C1", "region_id": "R1", "label": "Contract", "representation": "native", "priority": "must"},
    {"id": "C2", "region_id": "R2", "label": "Scene", "representation": "native", "priority": "must"}
  ],
  "relations": [
    {"id": "L1", "source": "C1", "target": "C2", "kind": "flow", "label": "plan", "required": true}
  ],
  "reading_order": ["R1", "R2"],
  "required_labels": ["Contract", "Scene"],
  "forbidden_labels": ["TODO", "placeholder"],
  "verified_numbers": [],
  "palette": {
    "name": "okabe-ito", "colorblind": true,
    "colors": {"primary": "#0072B2", "secondary": "#E69F00", "ink": "#222222"}
  },
  "typography": {"font_family": "Arial", "base_pt": 8.0, "min_pt": 6.0, "allowed_fonts": ["Arial"]},
  "constraints": {"editable_text": true, "no_whole_image": true, "min_contrast": 4.5,
                  "strict_palette": false, "colorblind_safe": true},
  "source": {"kind": "manuscript", "citation": "manuscript Fig. 1", "figure_number": "1",
             "grounded_facts": []}
}
```

## 生成方式

- 手写：`python scripts/figarchitect.py new <dir>` 会写出带 `dump_template` 的 `figure_contract.json`。
- Python：`from fa_drafts import make_contract, write_contract`（字段名同上，`source` 可传字符串或对象）。
- 校验：`python scripts/figarchitect.py validate-contract figure_contract.json`，退出码 1 表示有 error。
