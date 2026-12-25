"""Scene graph (schema fig-scene/v1): validation, geometry and patch ops.

The scene is the persistent state: a list of native primitives (text, rect,
ellipse, polygon, polyline, image). List order is z-order (later = on top).
Coordinates are in points (1 in = 72 pt) with origin at the top-left.
"""
from __future__ import annotations

import copy
import datetime as _dt

from fa_common import (bbox_contains, bbox_union, is_color, is_number, load_json,
                       write_json)
from fa_text import text_layout

SCENE_SCHEMA = "fig-scene/v1"
ELEMENT_TYPES = {"text", "rect", "ellipse", "polygon", "polyline", "image"}
REQUIRED_FIELDS = {
    "text": ("id", "type", "text"),
    "rect": ("id", "type", "x", "y", "w", "h"),
    "ellipse": ("id", "type", "cx", "cy", "rx", "ry"),
    "polygon": ("id", "type", "points"),
    "polyline": ("id", "type", "points"),
    "image": ("id", "type", "x", "y", "w", "h", "href"),
}


def _issue(code, message, severity="error", ids=None):
    issue = {"code": code, "severity": severity, "message": message}
    if ids:
        issue["ids"] = list(ids)
    return issue


def validate_scene(scene) -> list:
    issues = []
    if not isinstance(scene, dict):
        return [_issue("scene.schema", "scene must be a JSON object")]
    if scene.get("schema") != SCENE_SCHEMA:
        issues.append(_issue("scene.schema", f"schema must be '{SCENE_SCHEMA}'"))
    canvas = scene.get("canvas")
    if not isinstance(canvas, dict):
        issues.append(_issue("scene.canvas", "canvas must be an object"))
    else:
        for key in ("width_in", "height_in"):
            val = canvas.get(key)
            if not is_number(val) or val <= 0 or val > 30:
                issues.append(_issue("scene.canvas", f"canvas.{key} must be a positive number (<= 30 in)"))
        if not is_color(canvas.get("background", "#FFFFFF")):
            issues.append(_issue("scene.canvas_bg", "canvas.background is not a valid color"))
    rev = scene.get("revision", 1)
    if not isinstance(rev, int) or isinstance(rev, bool) or rev < 1:
        issues.append(_issue("scene.revision", "revision must be a positive integer"))
    elements = scene.get("elements")
    if not isinstance(elements, list) or not elements:
        issues.append(_issue("scene.elements", "elements must be a non-empty list"))
        elements = []
    seen = set()
    for i, el in enumerate(elements):
        where = f"elements[{i}]"
        if not isinstance(el, dict):
            issues.append(_issue("scene.element", f"{where} must be an object"))
            continue
        eid = el.get("id")
        if not isinstance(eid, str) or not eid.strip():
            issues.append(_issue("scene.element_id", f"{where} needs a non-empty string id"))
            continue
        if eid in seen:
            issues.append(_issue("scene.element_id", f"duplicate element id '{eid}'", ids=[eid]))
        seen.add(eid)
        etype = el.get("type")
        if etype not in ELEMENT_TYPES:
            issues.append(_issue("scene.element_type",
                                 f"element '{eid}' type {etype!r} not in {sorted(ELEMENT_TYPES)}",
                                 ids=[eid]))
            continue
        for key in REQUIRED_FIELDS[etype]:
            if key not in el:
                issues.append(_issue("scene.element_field",
                                     f"element '{eid}' ({etype}) missing required field '{key}'",
                                     ids=[eid]))
        if "meta" in el and not isinstance(el["meta"], dict):
            issues.append(_issue("scene.meta", f"element '{eid}' meta must be an object", ids=[eid]))
        for key in ("fill", "stroke"):
            if key in el and not is_color(el[key]):
                issues.append(_issue("scene.color",
                                     f"element '{eid}' {key} is not a valid color: {el[key]!r}",
                                     ids=[eid]))
        if "color" in el and not is_color(el["color"]):
            issues.append(_issue("scene.color", f"element '{eid}' color is invalid", ids=[eid]))
        if "opacity" in el and (not is_number(el["opacity"]) or not 0 <= el["opacity"] <= 1):
            issues.append(_issue("scene.opacity", f"element '{eid}' opacity must be 0..1", ids=[eid]))
        if "stroke_width" in el and (not is_number(el["stroke_width"]) or el["stroke_width"] < 0):
            issues.append(_issue("scene.stroke_width",
                                 f"element '{eid}' stroke_width must be >= 0", ids=[eid]))
        if etype == "text":
            if not isinstance(el.get("text"), str) or not el.get("text", "").strip():
                issues.append(_issue("scene.text", f"text element '{eid}' has empty text", ids=[eid]))
            if "size" in el and (not is_number(el["size"]) or not 4 <= el["size"] <= 72):
                issues.append(_issue("scene.text_size",
                                     f"text element '{eid}' size must be 4..72 pt", ids=[eid]))
            if "box" in el:
                box = el["box"]
                if (not isinstance(box, list) or len(box) != 4
                        or not all(is_number(v) for v in box) or box[2] <= 0 or box[3] <= 0):
                    issues.append(_issue("scene.text_box",
                                         f"text element '{eid}' box must be [x, y, w, h] with w,h > 0",
                                         ids=[eid]))
            elif not (is_number(el.get("x")) and is_number(el.get("y"))):
                issues.append(_issue("scene.text_position",
                                     f"text element '{eid}' needs either 'box' or numeric 'x','y'",
                                     ids=[eid]))
            if el.get("anchor", "start") not in ("start", "middle", "end"):
                issues.append(_issue("scene.text_anchor", f"text element '{eid}' anchor invalid", ids=[eid]))
            if el.get("align", "center") not in ("left", "center", "right"):
                issues.append(_issue("scene.text_align", f"text element '{eid}' align invalid", ids=[eid]))
            if el.get("valign", "middle") not in ("top", "middle", "bottom"):
                issues.append(_issue("scene.text_valign", f"text element '{eid}' valign invalid", ids=[eid]))
            if "line_height" in el and (not is_number(el["line_height"])
                                        or not 0.8 <= el["line_height"] <= 3.0):
                issues.append(_issue("scene.line_height",
                                     f"text element '{eid}' line_height must be 0.8..3.0", ids=[eid]))
        elif etype in ("rect", "image"):
            for key in ("x", "y", "w", "h"):
                if key in el and not is_number(el[key]):
                    issues.append(_issue("scene.geometry", f"element '{eid}' {key} must be a number",
                                         ids=[eid]))
            if is_number(el.get("w")) and el.get("w", 0) <= 0 or is_number(el.get("h")) and el.get("h", 0) <= 0:
                issues.append(_issue("scene.geometry", f"element '{eid}' w,h must be > 0", ids=[eid]))
            if etype == "rect" and "rx" in el and (not is_number(el["rx"]) or el["rx"] < 0):
                issues.append(_issue("scene.rx", f"rect '{eid}' rx must be >= 0", ids=[eid]))
            if etype == "image" and (not isinstance(el.get("href"), str) or not el.get("href")):
                issues.append(_issue("scene.image_href", f"image '{eid}' needs a non-empty href", ids=[eid]))
        elif etype == "ellipse":
            for key in ("cx", "cy", "rx", "ry"):
                if key in el and not is_number(el[key]):
                    issues.append(_issue("scene.geometry", f"ellipse '{eid}' {key} must be a number",
                                         ids=[eid]))
            if (is_number(el.get("rx")) and el.get("rx", 0) <= 0) or (is_number(el.get("ry")) and el.get("ry", 0) <= 0):
                issues.append(_issue("scene.geometry", f"ellipse '{eid}' rx,ry must be > 0", ids=[eid]))
        elif etype in ("polygon", "polyline"):
            pts = el.get("points")
            if (not isinstance(pts, list) or len(pts) < (3 if etype == "polygon" else 2)
                    or not all(isinstance(p, (list, tuple)) and len(p) == 2
                               and is_number(p[0]) and is_number(p[1]) for p in pts)):
                issues.append(_issue("scene.points",
                                     f"'{eid}' points must be a list of [x, y] pairs "
                                     f"(>= {3 if etype == 'polygon' else 2})", ids=[eid]))
        if etype in ("rect", "ellipse", "polygon", "polyline"):
            fill = el.get("fill", "none" if etype in ("polyline",) else None)
            if fill is None and "fill" not in el and etype != "polyline":
                issues.append(_issue("scene.fill", f"element '{eid}' needs a fill (use 'none' if unfilled)",
                                     severity="warning", ids=[eid]))
    # basic contract reference check
    ref = scene.get("contract")
    if ref is not None and not isinstance(ref, dict):
        issues.append(_issue("scene.contract_ref", "scene.contract must be an object or omitted"))
    return issues


def element_bbox(el: dict, default_family: str = "Arial", default_size: float = 8.0):
    """Visual bounding box (x0, y0, x1, y1) of an element, or None."""
    etype = el.get("type")
    if etype == "text":
        return tuple(text_layout(el, default_family, default_size)["bbox"])
    if etype in ("rect", "image"):
        x, y, w, h = (float(el.get(k, 0)) for k in ("x", "y", "w", "h"))
        return (x, y, x + w, y + h)
    if etype == "ellipse":
        cx, cy, rx, ry = (float(el.get(k, 0)) for k in ("cx", "cy", "rx", "ry"))
        return (cx - rx, cy - ry, cx + rx, cy + ry)
    if etype in ("polygon", "polyline"):
        pts = el.get("points") or []
        if not pts:
            return None
        xs = [float(p[0]) for p in pts]
        ys = [float(p[1]) for p in pts]
        pad = 0.0
        if etype == "polyline":
            sw = float(el.get("stroke_width", 1.0) or 1.0)
            pad = sw / 2.0
            if el.get("arrow_end") or el.get("arrow_start"):
                pad = max(pad, float(el.get("arrow_size", 6.0) or 6.0) * 0.5)
        return (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)
    return None


def scene_bbox(scene, default_family="Arial", default_size=8.0):
    boxes = [element_bbox(el, default_family, default_size)
             for el in scene.get("elements", []) if isinstance(el, dict)]
    return bbox_union([b for b in boxes if b])


def get_element(scene, element_id):
    for el in scene.get("elements", []):
        if isinstance(el, dict) and el.get("id") == element_id:
            return el
    return None


def apply_patch_ops(scene, ops, *, note=None):
    """Apply targeted object-level patch ops and bump the scene revision.

    Ops:
      {"op": "add", "element": {...}, "index": optional int}
      {"op": "replace", "id": "...", "element": {...}}
      {"op": "set", "id": "...", "fields": {...}}   (null removes a field)
      {"op": "remove", "id": "..."}
    Returns (new_scene, op_results). Raises ValueError on malformed ops.
    """
    if not isinstance(ops, list) or not ops:
        raise ValueError("patch ops must be a non-empty list")
    if len(ops) > 64:
        raise ValueError("too many patch ops (max 64); rebuilding the scene may be cleaner")
    new = copy.deepcopy(scene)
    elements = new.get("elements", [])
    results = []
    for i, op in enumerate(ops):
        if not isinstance(op, dict):
            raise ValueError(f"ops[{i}] must be an object")
        kind = op.get("op")
        if kind == "add":
            el = op.get("element")
            if not isinstance(el, dict) or not isinstance(el.get("id"), str) or not el.get("id"):
                raise ValueError(f"ops[{i}] add requires an element object with id")
            if any(isinstance(e, dict) and e.get("id") == el["id"] for e in elements):
                raise ValueError(f"ops[{i}] add: element id '{el['id']}' already exists")
            idx = op.get("index", len(elements))
            if not isinstance(idx, int) or isinstance(idx, bool) or not 0 <= idx <= len(elements):
                raise ValueError(f"ops[{i}] add: index out of range")
            elements.insert(idx, copy.deepcopy(el))
            results.append({"op": "add", "id": el["id"]})
        elif kind in ("replace", "set"):
            eid = op.get("id")
            target = None
            for e in elements:
                if isinstance(e, dict) and e.get("id") == eid:
                    target = e
                    break
            if target is None:
                raise ValueError(f"ops[{i}] {kind}: unknown element id {eid!r}")
            if kind == "replace":
                el = op.get("element")
                if not isinstance(el, dict) or not isinstance(el.get("id"), str):
                    raise ValueError(f"ops[{i}] replace requires an element object with id")
                if el["id"] != eid:
                    raise ValueError(f"ops[{i}] replace: element id must equal '{eid}'")
                pos = elements.index(target)
                elements[pos] = copy.deepcopy(el)
                results.append({"op": "replace", "id": eid})
            else:
                fields = op.get("fields")
                if not isinstance(fields, dict) or not fields:
                    raise ValueError(f"ops[{i}] set requires non-empty 'fields'")
                for key, value in fields.items():
                    if key in ("id", "type"):
                        raise ValueError(f"ops[{i}] set: cannot change '{key}'")
                    if value is None:
                        target.pop(key, None)
                    else:
                        target[key] = copy.deepcopy(value)
                results.append({"op": "set", "id": eid, "fields": sorted(fields)})
        elif kind == "remove":
            eid = op.get("id")
            pos = next((j for j, e in enumerate(elements)
                        if isinstance(e, dict) and e.get("id") == eid), None)
            if pos is None:
                raise ValueError(f"ops[{i}] remove: unknown element id {eid!r}")
            elements.pop(pos)
            results.append({"op": "remove", "id": eid})
        else:
            raise ValueError(f"ops[{i}] unsupported op {kind!r} (use add|replace|set|remove)")
    new["revision"] = int(new.get("revision", 1)) + 1
    history = list(new.get("history") or [])
    history.append({
        "revision": new["revision"],
        "time": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "note": note or "",
        "ops": len(ops),
        "changes": results,
    })
    new["history"] = history[-30:]
    return new, results


def attach_contract(scene, contract_path, contract_sha):
    scene = copy.deepcopy(scene)
    scene["contract"] = {"path": str(contract_path).replace("\\", "/"), "sha256": contract_sha}
    return scene


def load_contract_for(scene_path, contract_path=None):
    """Load the contract referenced by a scene (or an explicit path)."""
    if contract_path:
        return load_json(contract_path), contract_path
    scene = load_json(scene_path)
    ref = scene.get("contract") or {}
    rel = ref.get("path")
    if not rel:
        return None, None
    import os
    base = os.path.dirname(os.path.abspath(scene_path))
    path = rel if os.path.isabs(rel) else os.path.normpath(os.path.join(base, rel))
    if not os.path.isfile(path):
        return None, path
    return load_json(path), path


__all__ = ["SCENE_SCHEMA", "ELEMENT_TYPES", "validate_scene", "element_bbox", "scene_bbox",
           "get_element", "apply_patch_ops", "attach_contract", "load_contract_for",
           "load_json", "write_json", "bbox_contains"]
