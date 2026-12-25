"""Hierarchical figure contract (schema fig-contract/v1) validation.

A contract states the one-sentence claim, regions, components, relations and
the constraints (palette, typography, required/forbidden labels, verified
numbers) that the scene must satisfy. Validation returns issue dicts:
{"code", "severity": "error"|"warning", "message"}.
"""
from __future__ import annotations

import os

from fa_common import is_color, is_number

CONTRACT_SCHEMA = "fig-contract/v1"
FIGURE_TYPES = {"framework", "pipeline", "mechanism", "schematic", "data",
                "mixed", "graphical-abstract", "workflow"}
REPRESENTATIONS = {"native", "python-chart", "asset"}
PRIORITIES = {"must", "should", "optional"}
RELATION_KINDS = {"flow", "feedback", "inhibition", "regulation",
                  "association", "contains", "sequence"}

REQUIRED_FIELDS = ("schema", "title", "claim", "canvas", "regions", "components",
                   "relations", "reading_order", "palette", "typography", "constraints")


def _issue(code, message, severity="error"):
    return {"code": code, "severity": severity, "message": message}


def validate_contract(contract) -> list:
    issues = []
    if not isinstance(contract, dict):
        return [_issue("contract.schema", "contract must be a JSON object")]
    for key in REQUIRED_FIELDS:
        if key not in contract:
            issues.append(_issue("contract.missing_field", f"missing required field '{key}'"))
    if contract.get("schema") != CONTRACT_SCHEMA:
        issues.append(_issue("contract.schema",
                             f"schema must be '{CONTRACT_SCHEMA}', got {contract.get('schema')!r}"))
    if issues and any(i["code"] == "contract.schema" for i in issues):
        return issues

    title = contract.get("title")
    if not isinstance(title, str) or not title.strip():
        issues.append(_issue("contract.title", "title must be a non-empty string"))
    claim = contract.get("claim")
    if not isinstance(claim, str) or not claim.strip():
        issues.append(_issue("contract.claim", "claim must be a non-empty one-sentence statement"))
    elif len(claim) > 280:
        issues.append(_issue("contract.claim_long",
                             f"claim is {len(claim)} chars; keep the core message under ~200 chars",
                             "warning"))
    ftype = contract.get("figure_type", "mixed")
    if ftype not in FIGURE_TYPES:
        issues.append(_issue("contract.figure_type",
                             f"figure_type must be one of {sorted(FIGURE_TYPES)}, got {ftype!r}",
                             "warning"))

    canvas = contract.get("canvas")
    if not isinstance(canvas, dict):
        issues.append(_issue("contract.canvas", "canvas must be an object with width_in and height_in"))
    else:
        w, h = canvas.get("width_in"), canvas.get("height_in")
        if not is_number(w) or not is_number(h) or w <= 0 or h <= 0:
            issues.append(_issue("contract.canvas", "canvas.width_in/height_in must be positive numbers"))
        else:
            if w < 1 or h < 1 or w > 20 or h > 20:
                issues.append(_issue("contract.canvas", f"canvas {w}x{h} in is outside 1..20 in"))
            if w > 7.5:
                issues.append(_issue("contract.canvas_width",
                                     f"canvas width {w} in exceeds a typical double-column width (7.0 in); "
                                     "confirm venue limits", "warning"))
        bg = canvas.get("background", "#FFFFFF")
        if not is_color(bg):
            issues.append(_issue("contract.canvas_bg", f"canvas.background is not a valid color: {bg!r}"))

    regions = contract.get("regions")
    region_ids = []
    if not isinstance(regions, list) or not regions:
        issues.append(_issue("contract.regions", "regions must be a non-empty list"))
        regions = []
    for i, region in enumerate(regions):
        if not isinstance(region, dict):
            issues.append(_issue("contract.region", f"regions[{i}] must be an object"))
            continue
        rid = region.get("id")
        if not isinstance(rid, str) or not rid.strip():
            issues.append(_issue("contract.region_id", f"regions[{i}].id must be a non-empty string"))
            continue
        if rid in region_ids:
            issues.append(_issue("contract.region_id", f"duplicate region id '{rid}'"))
        region_ids.append(rid)
        if not isinstance(region.get("role", ""), str) or not region.get("role"):
            issues.append(_issue("contract.region_role",
                                 f"region '{rid}' needs a short 'role' (e.g. panel, stage, legend)",
                                 "warning"))
        hint = region.get("bbox_hint")
        if hint is not None:
            if (not isinstance(hint, list) or len(hint) != 4
                    or not all(is_number(v) for v in hint)
                    or not (0 <= hint[0] < 1 and 0 <= hint[1] < 1
                            and 0 < hint[2] <= 1 and 0 < hint[3] <= 1)):
                issues.append(_issue("contract.region_hint",
                                     f"region '{rid}' bbox_hint must be [x, y, w, h] in 0..1",
                                     "warning"))

    components = contract.get("components")
    comp_ids = []
    if not isinstance(components, list) or not components:
        issues.append(_issue("contract.components", "components must be a non-empty list"))
        components = []
    for i, comp in enumerate(components):
        if not isinstance(comp, dict):
            issues.append(_issue("contract.component", f"components[{i}] must be an object"))
            continue
        cid = comp.get("id")
        if not isinstance(cid, str) or not cid.strip():
            issues.append(_issue("contract.component_id", f"components[{i}].id must be a non-empty string"))
            continue
        if cid in comp_ids or cid in region_ids:
            issues.append(_issue("contract.component_id", f"duplicate id '{cid}'"))
        comp_ids.append(cid)
        rid = comp.get("region_id")
        if rid not in region_ids:
            issues.append(_issue("contract.component_region",
                                 f"component '{cid}' references unknown region_id {rid!r}"))
        if not isinstance(comp.get("label"), str) or not comp.get("label"):
            issues.append(_issue("contract.component_label",
                                 f"component '{cid}' needs a non-empty 'label'", "warning"))
        rep = comp.get("representation", "native")
        if rep not in REPRESENTATIONS:
            issues.append(_issue("contract.representation",
                                 f"component '{cid}' representation must be one of {sorted(REPRESENTATIONS)}"))
        if rep == "python-chart":
            if not isinstance(comp.get("data_source"), str) or not comp.get("data_source").strip():
                issues.append(_issue("contract.chart_data_source",
                                     f"component '{cid}' is a python-chart and must declare 'data_source'"))
        prio = comp.get("priority", "must")
        if prio not in PRIORITIES:
            issues.append(_issue("contract.priority",
                                 f"component '{cid}' priority must be one of must|should|optional or omitted"))
        must_show = comp.get("must_show")
        if must_show is not None and (not isinstance(must_show, list)
                                      or not all(isinstance(s, str) for s in must_show)):
            issues.append(_issue("contract.must_show",
                                 f"component '{cid}' must_show must be a list of strings"))

    relations = contract.get("relations")
    rel_ids = []
    if not isinstance(relations, list):
        issues.append(_issue("contract.relations", "relations must be a list (may be empty)"))
        relations = []
    for i, rel in enumerate(relations):
        if not isinstance(rel, dict):
            issues.append(_issue("contract.relation", f"relations[{i}] must be an object"))
            continue
        lid = rel.get("id")
        if not isinstance(lid, str) or not lid.strip():
            issues.append(_issue("contract.relation_id", f"relations[{i}].id must be a non-empty string"))
            continue
        if lid in rel_ids or lid in comp_ids or lid in region_ids:
            issues.append(_issue("contract.relation_id", f"duplicate id '{lid}'"))
        rel_ids.append(lid)
        if rel.get("source") not in comp_ids:
            issues.append(_issue("contract.relation_endpoint",
                                 f"relation '{lid}' source {rel.get('source')!r} is not a component id"))
        if rel.get("target") not in comp_ids:
            issues.append(_issue("contract.relation_endpoint",
                                 f"relation '{lid}' target {rel.get('target')!r} is not a component id"))
        kind = rel.get("kind", "flow")
        if kind not in RELATION_KINDS:
            issues.append(_issue("contract.relation_kind",
                                 f"relation '{lid}' kind must be one of {sorted(RELATION_KINDS)}"))

    order = contract.get("reading_order")
    if not isinstance(order, list) or not order:
        issues.append(_issue("contract.reading_order", "reading_order must be a non-empty list of region ids"))
    else:
        for rid in order:
            if rid not in region_ids:
                issues.append(_issue("contract.reading_order",
                                     f"reading_order references unknown region {rid!r}"))
        missing_order = [r for r in region_ids if r not in order]
        if missing_order:
            issues.append(_issue("contract.reading_order_incomplete",
                                 f"regions not in reading_order: {missing_order}", "warning"))

    palette = contract.get("palette")
    if not isinstance(palette, dict) or not isinstance(palette.get("colors"), dict) \
            or not palette.get("colors"):
        issues.append(_issue("contract.palette", "palette.colors must be a non-empty object"))
    else:
        for name, value in palette["colors"].items():
            if not isinstance(name, str) or not name:
                issues.append(_issue("contract.palette", "palette color names must be non-empty strings"))
            if not is_color(value):
                issues.append(_issue("contract.palette", f"palette color {name!r} is invalid: {value!r}"))

    typo = contract.get("typography")
    if not isinstance(typo, dict):
        issues.append(_issue("contract.typography", "typography must be an object"))
    else:
        if not isinstance(typo.get("font_family"), str) or not typo.get("font_family", "").strip():
            issues.append(_issue("contract.typography_font",
                                 "typography.font_family must be a non-empty string"))
        base = typo.get("base_pt", 8)
        minimum = typo.get("min_pt", 6)
        if not is_number(base) or not is_number(minimum):
            issues.append(_issue("contract.typography_size", "base_pt/min_pt must be numbers"))
        else:
            if base < 6 or base > 10:
                issues.append(_issue("contract.typography_base",
                                     f"base_pt {base} is outside the 6-10 pt convention", "warning"))
            if minimum < 5:
                issues.append(_issue("contract.typography_min", f"min_pt {minimum} < 5 pt is illegible"))
            if minimum > base:
                issues.append(_issue("contract.typography_min",
                                     f"min_pt {minimum} exceeds base_pt {base}", "warning"))

    cons = contract.get("constraints")
    if not isinstance(cons, dict):
        issues.append(_issue("contract.constraints", "constraints must be an object"))
    else:
        if cons.get("editable_text") is not True:
            issues.append(_issue("contract.editable_text",
                                 "constraints.editable_text must be true (native <text> required)"))
        if cons.get("no_whole_image") is not True:
            issues.append(_issue("contract.no_whole_image",
                                 "constraints.no_whole_image must be true"))
        mc = cons.get("min_contrast", 3.0)
        if not is_number(mc) or not (1.0 <= mc <= 21.0):
            issues.append(_issue("contract.min_contrast", "constraints.min_contrast must be 1..21"))

    for key in ("required_labels", "forbidden_labels", "verified_numbers"):
        if key in contract:
            val = contract[key]
            if not isinstance(val, list) or not all(isinstance(s, str) for s in val):
                issues.append(_issue(f"contract.{key}", f"{key} must be a list of strings"))

    src = contract.get("source")
    if src is not None and not isinstance(src, dict):
        issues.append(_issue("contract.source", "source must be an object when present"))
    if "source" not in contract:
        issues.append(_issue("contract.source_missing",
                             "source is missing: record where the content and numbers come from",
                             "warning"))
    return issues


def summarize_contract(contract) -> dict:
    return {
        "title": contract.get("title"),
        "claim": contract.get("claim"),
        "figure_type": contract.get("figure_type", "mixed"),
        "regions": len(contract.get("regions") or []),
        "components": len(contract.get("components") or []),
        "relations": len(contract.get("relations") or []),
        "canvas": contract.get("canvas"),
    }


def dump_template(path, *, title="Untitled figure", claim="One sentence scientific claim.",
                  figure_type="framework", width_in=7.0, height_in=3.6,
                  font_family="Arial", base_pt=8):
    """Write a contract skeleton that the user edits before building."""
    template = {
        "schema": CONTRACT_SCHEMA,
        "title": title,
        "claim": claim,
        "figure_type": figure_type,
        "venue": "target journal / conference (or internal)",
        "canvas": {"width_in": width_in, "height_in": height_in, "background": "#FFFFFF"},
        "reading_order": ["R1"],
        "regions": [
            {"id": "R1", "role": "main panel", "label": "Main",
             "bbox_hint": [0.03, 0.08, 0.94, 0.86]},
        ],
        "components": [
            {"id": "C1", "region_id": "R1", "label": "First element",
             "must_show": ["key term"], "representation": "native", "priority": "must"},
        ],
        "relations": [],
        "required_labels": [],
        "forbidden_labels": [],
        "verified_numbers": [],
        "palette": {
            "name": "okabe-ito",
            "colorblind": True,
            "colors": {"primary": "#0072B2", "secondary": "#E69F00",
                       "tertiary": "#009E73", "accent": "#D55E00",
                       "purple": "#CC79A7", "sky": "#56B4E9",
                       "ink": "#222222", "muted": "#666666"},
        },
        "typography": {"font_family": font_family, "base_pt": base_pt, "min_pt": 6.0,
                       "allowed_fonts": [font_family]},
        "constraints": {"editable_text": True, "no_whole_image": True, "min_contrast": 3.0,
                        "strict_palette": False, "colorblind_safe": True},
        "source": {"kind": "manuscript", "citation": "", "figure_number": "",
                   "grounded_facts": []},
    }
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    import json
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(template, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return template
