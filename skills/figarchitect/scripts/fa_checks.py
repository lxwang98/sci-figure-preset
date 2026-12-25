"""Deterministic checks for fig-scene/v1 + fig-contract/v1.

These checks are the local "runtime diagnostics" of the FigArchitect-style
loop: they catch contract drift, text overflow/overlap, contrast, palette,
editability, data-provenance and unverified-number problems without any model
call. Visual judgement still requires reading the rendered preview.
"""
from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET

from fa_common import (NEUTRALS, bbox_contains, contrast_ratio, overlap_area,
                       point_in_bbox, point_in_polygon, normalize_color, sha256_json,
                       is_number, segment_intersects_bbox)
from fa_contract import validate_contract
from fa_scene import element_bbox, validate_scene

REPORT_SCHEMA = "fig-check-report/v1"
NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_.])(\d+(?:\.\d+)?)")


def _mk(code, severity, message, ids=None):
    item = {"code": code, "severity": severity, "message": message}
    if ids:
        item["ids"] = list(dict.fromkeys(str(i) for i in ids))
    return item


def _norm_text(value: str) -> str:
    return re.sub(r"\s+", " ", str(value)).strip().lower()


def run_checks(scene: dict, contract: dict | None, *, scene_path: str | None = None,
               contract_path: str | None = None, svg_path: str | None = None) -> dict:
    issues = []

    def err(code, message, ids=None):
        issues.append(_mk(code, "error", message, ids))

    def warn(code, message, ids=None):
        issues.append(_mk(code, "warning", message, ids))

    contract = contract if isinstance(contract, dict) else {}
    if not contract:
        warn("contract.missing", "no contract supplied; contract-coverage and fidelity checks are limited")
    else:
        for item in validate_contract(contract):
            issues.append(_mk(item["code"], item["severity"], item["message"]))
    for item in validate_scene(scene):
        issues.append(_mk(item["code"], item["severity"], item["message"]))

    canvas = scene.get("canvas") if isinstance(scene, dict) else None
    canvas = canvas if isinstance(canvas, dict) else {}
    W = float(canvas.get("width_in", 7.0) or 7.0) * 72.0
    H = float(canvas.get("height_in", 4.0) or 4.0) * 72.0
    canvas_bg = normalize_color(canvas.get("background", "#FFFFFF")) or "#FFFFFF"

    typo = contract.get("typography") or {}
    family = str(typo.get("font_family") or "Arial")
    base_size = float(typo.get("base_pt", 8.0) or 8.0)
    min_pt = float(typo.get("min_pt", 6.0) or 6.0)
    allowed_fonts = {family}
    for f in (typo.get("allowed_fonts") or []):
        if isinstance(f, str) and f.strip():
            allowed_fonts.add(f.strip())
    cons = contract.get("constraints") or {}
    min_contrast = float(cons.get("min_contrast", 3.0) or 3.0)
    strict_palette = bool(cons.get("strict_palette", False))
    palette = ((contract.get("palette") or {}).get("colors") or {})
    palette_colors = {c for c in (normalize_color(v) for v in palette.values()) if c}

    ref = scene.get("contract") if isinstance(scene, dict) else None
    if contract:
        if isinstance(ref, dict):
            want = ref.get("sha256")
            if want and want != sha256_json(contract):
                err("scene.stale_contract",
                    "scene.contract.sha256 does not match the supplied contract; the contract changed "
                    "after the scene was built — rebuild or regenerate the scene")
        else:
            warn("scene.contract_missing_ref",
                 "scene.contract reference is missing; record the contract path and sha256 for traceability")
    elif isinstance(ref, dict):
        pass

    region_ids = {r.get("id") for r in (contract.get("regions") or []) if isinstance(r, dict)}
    comp_by_id = {c.get("id"): c for c in (contract.get("components") or []) if isinstance(c, dict)}
    rel_by_id = {r.get("id"): r for r in (contract.get("relations") or []) if isinstance(r, dict)}

    elements = [el for el in (scene.get("elements") or []) if isinstance(el, dict)]
    infos = []
    seen_ids = set()
    for idx, el in enumerate(elements):
        eid = el.get("id")
        etype = el.get("type")
        if not isinstance(eid, str) or eid in seen_ids or etype not in (
                "text", "rect", "ellipse", "polygon", "polyline", "image"):
            continue
        seen_ids.add(eid)
        try:
            bbox = element_bbox(el, family, base_size)
        except Exception as exc:
            err("scene.bbox_error", f"element '{eid}' geometry cannot be evaluated: {exc}", [eid])
            bbox = None
        layout = None
        if etype == "text":
            from fa_text import text_layout
            layout = text_layout(el, family, base_size)
            for code, msg in layout["issues"]:
                err(code, f"text '{eid}': {msg}", [eid])
            if layout["size"] < min_pt - 1e-6:
                err("text.min_font", f"text '{eid}' font size {layout['size']}pt < min_pt {min_pt}pt", [eid])
            fam = layout["font_family"].strip()
            if fam not in allowed_fonts:
                warn("text.font_not_declared",
                     f"text '{eid}' uses font '{fam}' not in the contract typography", [eid])
        infos.append({"el": el, "id": eid, "type": etype, "bbox": bbox, "layout": layout})

    # bounds
    for info in infos:
        b = info["bbox"]
        if not b:
            continue
        el = info["el"]
        eid = info["id"]
        out = []
        if b[0] < -0.5:
            out.append(f"left by {(-b[0]):.1f}pt")
        if b[1] < -0.5:
            out.append(f"top by {(-b[1]):.1f}pt")
        if b[2] > W + 0.5:
            out.append(f"right by {(b[2] - W):.1f}pt")
        if b[3] > H + 0.5:
            out.append(f"bottom by {(b[3] - H):.1f}pt")
        if out:
            err("bounds.outside", f"element '{eid}' extends outside the canvas: " + ", ".join(out), [eid])
        elif info["type"] == "text" and not el.get("meta", {}).get("bleed"):
            margin = min(b[0], b[1], W - b[2], H - b[3])
            if margin < 0.8:
                warn("bounds.margin", f"text '{eid}' is within {margin:.1f}pt of the canvas edge", [eid])

    # contract references inside scene metadata
    for info in infos:
        meta = info["el"].get("meta")
        if not isinstance(meta, dict):
            continue
        eid = info["id"]
        if meta.get("region_id") is not None and region_ids and meta["region_id"] not in region_ids:
            err("contract.unknown_ref", f"element '{eid}' references unknown region '{meta['region_id']}'", [eid])
        if meta.get("component_id") is not None and comp_by_id and meta["component_id"] not in comp_by_id:
            err("contract.unknown_ref",
                f"element '{eid}' references unknown component '{meta['component_id']}'", [eid])
        if meta.get("relation_id") is not None and rel_by_id and meta["relation_id"] not in rel_by_id:
            err("contract.unknown_ref",
                f"element '{eid}' references unknown relation '{meta['relation_id']}'", [eid])

    # coverage
    comp_meta = {i["el"].get("meta", {}).get("component_id") for i in infos if isinstance(i["el"].get("meta"), dict)}
    reg_meta = {i["el"].get("meta", {}).get("region_id") for i in infos if isinstance(i["el"].get("meta"), dict)}
    rel_meta = {i["el"].get("meta", {}).get("relation_id") for i in infos if isinstance(i["el"].get("meta"), dict)}
    for cid, comp in comp_by_id.items():
        if cid in comp_meta:
            continue
        prio = comp.get("priority", "must")
        if prio == "must":
            err("contract.missing_component",
                f"must-have component '{cid}' ({comp.get('label', '')}) is not present in the scene", [cid])
        elif prio == "should":
            warn("contract.missing_component",
                 f"should-have component '{cid}' ({comp.get('label', '')}) is not present in the scene", [cid])
    for lid, rel in rel_by_id.items():
        if lid in rel_meta:
            continue
        if rel.get("required", True) is False:
            continue
        err("contract.missing_relation",
            f"relation '{lid}' ({rel.get('source')} -> {rel.get('target')}) has no tagged connector/label "
            f"element (meta.relation_id)", [lid])
    reading_order = [r for r in (contract.get("reading_order") or []) if r in region_ids]
    for rid in reading_order:
        if rid not in reg_meta:
            err("contract.missing_region", f"region '{rid}' has no element tagged with meta.region_id", [rid])
    for rid in region_ids:
        if rid not in reading_order and reading_order:
            warn("contract.region_not_in_order", f"region '{rid}' is not listed in reading_order", [rid])

    # text-level checks
    texts = [i for i in infos if i["type"] == "text" and i["bbox"]]
    all_text = _norm_text(" \n ".join(i["el"].get("text", "") for i in texts))
    for label in (contract.get("required_labels") or []):
        if _norm_text(label) and _norm_text(label) not in all_text:
            err("contract.required_label_missing", f"required label not found in any text element: {label!r}")
    for label in (contract.get("forbidden_labels") or []):
        if _norm_text(label) and _norm_text(label) in all_text:
            err("contract.forbidden_label_present", f"forbidden label appears in the figure: {label!r}")

    for ia in range(len(texts)):
        a = texts[ia]
        for ib in range(ia + 1, len(texts)):
            b = texts[ib]
            area = overlap_area(a["bbox"], b["bbox"])
            if area <= 1.2:
                continue
            ow = min(a["bbox"][2], b["bbox"][2]) - max(a["bbox"][0], b["bbox"][0])
            oh = min(a["bbox"][3], b["bbox"][3]) - max(a["bbox"][1], b["bbox"][1])
            if ow > 1.0 and oh > 1.0:
                err("text.overlap",
                    f"text '{a['id']}' and '{b['id']}' overlap by {area:.1f}pt² "
                    f"(adjust text or box by ~{min(ow, oh):.1f}pt)", [a["id"], b["id"]])

    polylines = [i for i in infos if i["type"] == "polyline"]
    for t in texts:
        if isinstance(t["el"].get("meta"), dict) and t["el"]["meta"].get("allow_edge_overlap"):
            continue
        for line in polylines:
            pts = line["el"].get("points") or []
            hit = False
            for p, q in zip(pts, pts[1:]):
                if segment_intersects_bbox(p, q, t["bbox"]):
                    hit = True
                    break
            if hit:
                warn("text.edge_crossing",
                     f"text '{t['id']}' is crossed by connector '{line['id']}' "
                     f"(set meta.allow_edge_overlap=true if intentional)", [t["id"], line["id"]])

    # contrast
    def background_for(index, center):
        bg = canvas_bg
        cx, cy = center
        for prev in infos[:index]:
            el, bb = prev["el"], prev["bbox"]
            if not bb:
                continue
            fill = normalize_color(el.get("fill"))
            if not fill:
                continue
            if prev["type"] in ("rect", "ellipse") and point_in_bbox(cx, cy, bb):
                bg = fill
            elif prev["type"] == "polygon" and point_in_polygon(cx, cy, el.get("points") or []):
                bg = fill
        return bg

    for idx, info in enumerate(infos):
        if info["type"] != "text" or not info["bbox"]:
            continue
        lay = info["layout"]
        b = info["bbox"]
        bg = background_for(idx, ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0))
        color = normalize_color(lay["color"]) or "#111111"
        ratio = contrast_ratio(color, bg)
        large = lay["size"] >= 14 or (lay["weight"].lower() == "bold" and lay["size"] >= 12)
        if ratio < min_contrast:
            err("color.contrast_text",
                f"text '{info['id']}' contrast {ratio:.2f} < {min_contrast} (text {color} on {bg})",
                [info["id"]])
        elif not large and ratio < 4.5:
            warn("color.contrast_text",
                 f"text '{info['id']}' contrast {ratio:.2f} below 4.5 (text {color} on {bg})", [info["id"]])

    stroke_seen = {}
    for info in infos:
        el = info["el"]
        if info["type"] not in ("polyline", "polygon", "rect", "ellipse"):
            continue
        stroke = normalize_color(el.get("stroke"))
        if not stroke:
            continue
        own_fill = normalize_color(el.get("fill"))
        bg = own_fill if (own_fill and info["type"] in ("rect", "ellipse")) else canvas_bg
        ratio = contrast_ratio(stroke, bg)
        if ratio < 2.0 and stroke not in stroke_seen:
            stroke_seen[stroke] = info["id"]
    for color, eid in stroke_seen.items():
        warn("color.contrast_stroke",
             f"stroke color {color} has low contrast vs its background (e.g. '{eid}')", [eid])

    # palette
    used = set()
    for info in infos:
        el = info["el"]
        for key in ("fill", "stroke", "color"):
            value = normalize_color(el.get(key))
            if value:
                used.add(value)
    allowed_colors = palette_colors | NEUTRALS | {"#FFFFFF", "#000000"}
    off = sorted(used - allowed_colors)
    if off:
        if strict_palette:
            for color in off[:10]:
                warn("color.off_palette",
                     f"color {color} is outside the declared palette (strict_palette=true)")
        elif len(off) > 6:
            warn("color.off_palette",
                 f"{len(off)} colors are outside the declared palette (e.g. {', '.join(off[:5])})")

    # charts / data provenance
    chart_groups = {}
    for info in infos:
        meta = info["el"].get("meta")
        if not isinstance(meta, dict):
            continue
        cid = meta.get("chart_id")
        if cid is not None:
            chart_groups.setdefault(str(cid), []).append(info)
    for chart_id, group in chart_groups.items():
        sources = [i["el"]["meta"].get("data_source") for i in group]
        if not any(isinstance(s, str) and s.strip() for s in sources):
            err("data.chart_missing_source",
                f"chart '{chart_id}' has no meta.data_source; every chart must name its data source",
                [i["id"] for i in group[:4]])
        values = []
        for i in group:
            dv = i["el"]["meta"].get("data_values")
            if isinstance(dv, list):
                values.extend(float(v) for v in dv if is_number(v))
        for i in group:
            meta = i["el"]["meta"]
            if "data_value" in meta and is_number(meta["data_value"]):
                token = float(meta["data_value"])
                if not any(abs(token - v) <= max(1e-6, abs(v) * 1e-9) for v in values):
                    err("data.chart_value_untracked",
                        f"element '{i['id']}' renders value {token} not present in the chart's declared "
                        f"data_values {sorted(set(values))[:8]}", [i["id"]])
            if meta.get("error_bar") and not any(
                    isinstance(g["el"]["meta"].get("error_meaning"), str) and g["el"]["meta"]["error_meaning"].strip()
                    for g in group):
                err("data.error_meaning_missing",
                    f"chart '{chart_id}' draws error bars but does not declare meta.error_meaning "
                    "(SD / SEM / 95% CI)", [i["id"]])

    # numeric fidelity
    verified_strings = set()
    verified_floats = []
    for s in (contract.get("verified_numbers") or []):
        for m in NUMBER_RE.finditer(str(s)):
            verified_strings.add(m.group(1))
            try:
                verified_floats.append(float(m.group(1)))
            except ValueError:
                pass
    unverified = {}
    for info in texts:
        meta = info["el"].get("meta") if isinstance(info["el"].get("meta"), dict) else {}
        if meta.get("ignore_numbers"):
            continue
        for m in NUMBER_RE.finditer(str(info["el"].get("text", ""))):
            tok = m.group(1)
            if tok in verified_strings:
                continue
            try:
                val = float(tok)
            except ValueError:
                continue
            if any(abs(val - f) <= max(1e-9, abs(f) * 1e-9) for f in verified_floats):
                continue
            unverified.setdefault(tok, []).append(info["id"])
    if unverified:
        toks = list(unverified)[:10]
        warn("fidelity.unverified_number",
             "numeric tokens in figure text are not listed in contract.verified_numbers: "
             + ", ".join(toks)
             + (" ..." if len(unverified) > 10 else "")
             + " (confirm each number against the source, add it to verified_numbers, "
               "or set meta.ignore_numbers for structural labels)",
             [i for t in toks for i in unverified[t]][:8])

    # editability / anti-raster
    text_count = len(texts)
    images = [i for i in infos if i["type"] == "image" and i["bbox"]]
    canvas_area = max(1.0, W * H)
    if text_count == 0:
        err("editability.no_text", "the scene contains no text elements; native editable text is required")
    for im in images:
        b = im["bbox"]
        area = max(0.0, (b[2] - b[0]) * (b[3] - b[1]))
        if area > 0.6 * canvas_area:
            err("editability.whole_image",
                f"image '{im['id']}' covers {area / canvas_area * 100:.0f}% of the canvas; "
                "whole-figure raster images are not allowed", [im["id"]])
        href = str(im["el"].get("href", ""))
        if not href.startswith("data:") and scene_path:
            base = os.path.dirname(os.path.abspath(scene_path))
            path = href if os.path.isabs(href) else os.path.join(base, href)
            if not os.path.isfile(path):
                err("editability.image_missing", f"image '{im['id']}' href not found: {href}", [im["id"]])
    total_image_area = sum(max(0.0, (i["bbox"][2] - i["bbox"][0]) * (i["bbox"][3] - i["bbox"][1])) for i in images)
    if images and total_image_area > 0.85 * canvas_area:
        err("editability.whole_image",
            f"images cover {total_image_area / canvas_area * 100:.0f}% of the canvas; this is a raster figure")

    if svg_path:
        try:
            tree = ET.parse(svg_path)
            root = tree.getroot()

            def tag_count(local):
                return sum(1 for e in root.iter() if isinstance(e.tag, str)
                           and e.tag.rsplit("}", 1)[-1] == local)

            svg_texts = tag_count("text")
            svg_images = tag_count("image")
            svg_foreign = tag_count("foreignObject")
            vb = root.get("viewBox")
            if vb:
                try:
                    nums = [float(v) for v in re.split(r"[\s,]+", vb.strip()) if v]
                    if len(nums) != 4 or abs(nums[2] - W) > 0.6 or abs(nums[3] - H) > 0.6:
                        err("editability.svg_viewbox",
                            f"SVG viewBox {vb!r} does not match canvas 0 0 {W:.1f} {H:.1f}")
                except ValueError:
                    err("editability.svg_viewbox", f"SVG viewBox {vb!r} is not numeric")
            else:
                err("editability.svg_viewbox", "SVG has no viewBox")
            if svg_texts == 0:
                err("editability.svg_no_text", "exported SVG contains no <text> elements")
            if svg_foreign > 0:
                err("editability.svg_foreign_object", "exported SVG contains <foreignObject>; not portable")
            if text_count > 0 and svg_texts < text_count:
                warn("editability.svg_text_mismatch",
                     f"SVG has {svg_texts} <text> but the scene has {text_count} text elements")
        except ET.ParseError as exc:
            err("editability.svg_parse", f"cannot parse SVG: {exc}")

    # sibling card overlap (layout sanity)
    cards = [i for i in infos if i["type"] in ("rect", "ellipse") and i["bbox"]
             and isinstance(i["el"].get("meta"), dict)
             and i["el"]["meta"].get("role") in ("card", "node")]
    for ia in range(len(cards)):
        for ib in range(ia + 1, len(cards)):
            a, b = cards[ia], cards[ib]
            area_a = max(0.0, (a["bbox"][2] - a["bbox"][0]) * (a["bbox"][3] - a["bbox"][1]))
            area_b = max(0.0, (b["bbox"][2] - b["bbox"][0]) * (b["bbox"][3] - b["bbox"][1]))
            ov = overlap_area(a["bbox"], b["bbox"])
            smaller = max(1e-9, min(area_a, area_b))
            if ov > 0.1 * smaller and not bbox_contains(a["bbox"], b["bbox"], 1.0) \
                    and not bbox_contains(b["bbox"], a["bbox"], 1.0):
                warn("layout.overlap_shapes",
                     f"cards '{a['id']}' and '{b['id']}' overlap ({ov / smaller * 100:.0f}% of the smaller)",
                     [a["id"], b["id"]])

    errors = [i for i in issues if i["severity"] == "error"]
    warnings = [i for i in issues if i["severity"] == "warning"]
    font_sizes = [i["layout"]["size"] for i in texts if i["layout"]]
    stats = {
        "elements": len(infos),
        "text": text_count,
        "shapes": sum(1 for i in infos if i["type"] in ("rect", "ellipse", "polygon", "polyline")),
        "images": len(images),
        "canvas_pt": [round(W, 2), round(H, 2)],
        "font_sizes": {"min": round(min(font_sizes), 2), "max": round(max(font_sizes), 2)} if font_sizes else None,
        "colors_used": len(used),
        "off_palette": len(off),
        "charts": len(chart_groups),
    }
    report = {
        "schema": REPORT_SCHEMA,
        "ok": len(errors) == 0,
        "errors": len(errors),
        "warnings": len(warnings),
        "issues": errors + warnings,
        "stats": stats,
        "checked": {"scene": scene_path, "contract": contract_path, "svg": svg_path},
    }
    return report
