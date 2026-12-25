"""Shared helpers for figarchitect: colors, geometry, JSON digests.

Original implementation for the sci-figure preset. No upstream code is copied.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re

HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")

NAMED_COLORS = {
    "white": "#FFFFFF",
    "black": "#000000",
    "gray": "#808080",
    "grey": "#808080",
    "lightgray": "#D3D3D3",
    "lightgrey": "#D3D3D3",
    "darkgray": "#A9A9A9",
    "darkgrey": "#A9A9A9",
    "silver": "#C0C0C0",
    "red": "#FF0000",
    "green": "#008000",
    "blue": "#0000FF",
    "orange": "#FFA500",
    "purple": "#800080",
    "yellow": "#FFFF00",
    "navy": "#000080",
    "teal": "#008080",
}

OKABE_ITO = {
    "blue": "#0072B2",
    "orange": "#E69F00",
    "green": "#009E73",
    "vermillion": "#D55E00",
    "purple": "#CC79A7",
    "sky": "#56B4E9",
    "yellow": "#F0E442",
    "black": "#000000",
    "grey": "#999999",
}

NEUTRALS = {"#FFFFFF", "#000000", "#333333", "#444444", "#666666", "#999999",
            "#CCCCCC", "#DDDDDD", "#EEEEEE", "#F5F5F5"}


def is_color(value) -> bool:
    if not isinstance(value, str):
        return False
    v = value.strip()
    if v in ("none", "transparent"):
        return True
    if v.lower() in NAMED_COLORS:
        return True
    return bool(HEX_RE.match(v))


def normalize_color(value):
    """Return upper-cased #RRGGBB, or None for none/transparent/unknown."""
    if value is None:
        return None
    v = str(value).strip()
    if v in ("none", "transparent"):
        return None
    low = v.lower()
    if low in NAMED_COLORS:
        v = NAMED_COLORS[low]
    m = re.match(r"^#([0-9a-fA-F]{3})$", v)
    if m:
        h = m.group(1)
        v = "#" + "".join(c * 2 for c in h)
    m = re.match(r"^#([0-9a-fA-F]{6})([0-9a-fA-F]{2})?$", v)
    if m:
        return "#" + m.group(1).upper()
    return None


def parse_rgb(value):
    hexv = normalize_color(value)
    if not hexv:
        return None
    return tuple(int(hexv[i:i + 2], 16) for i in (1, 3, 5))


def _lin(c: float) -> float:
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(value: float) -> float:
    rgb = parse_rgb(value)
    if rgb is None:
        return 1.0
    r, g, b = rgb
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast_ratio(a, b) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def mix(color_a: str, color_b: str, t: float) -> str:
    """Linear blend: t=0 -> color_a, t=1 -> color_b."""
    ra = parse_rgb(color_a) or (255, 255, 255)
    rb = parse_rgb(color_b) or (255, 255, 255)
    t = max(0.0, min(1.0, float(t)))
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(ra, rb))


def tint(color: str, t: float = 0.86) -> str:
    return mix(color, "#FFFFFF", t)


def shade(color: str, t: float = 0.25) -> str:
    return mix(color, "#000000", t)


# ── geometry ──────────────────────────────────────────────────────────────────

def bbox_union(boxes):
    boxes = [b for b in boxes if b]
    if not boxes:
        return None
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def overlap_area(a, b) -> float:
    if not a or not b:
        return 0.0
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return max(0.0, w) * max(0.0, h)


def bbox_contains(outer, inner, pad: float = 0.0) -> bool:
    if not outer or not inner:
        return False
    return (inner[0] >= outer[0] - pad and inner[1] >= outer[1] - pad
            and inner[2] <= outer[2] + pad and inner[3] <= outer[3] + pad)


def point_in_bbox(x, y, b, pad: float = 0.0) -> bool:
    return b[0] - pad <= x <= b[2] + pad and b[1] - pad <= y <= b[3] + pad


def point_in_polygon(x, y, pts) -> bool:
    inside = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def dedupe_points(pts, tol: float = 1e-6):
    out = []
    for p in pts:
        if not out or abs(p[0] - out[-1][0]) > tol or abs(p[1] - out[-1][1]) > tol:
            out.append(p)
    # drop collinear interior points
    changed = True
    while changed and len(out) >= 3:
        changed = False
        for i in range(1, len(out) - 1):
            ax, ay = out[i - 1]
            bx, by = out[i]
            cx, cy = out[i + 1]
            cross = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if abs(cross) < 1e-6:
                del out[i]
                changed = True
                break
    return out


def segment_intersects_bbox(p, q, bbox) -> bool:
    """Liang-Barsky segment vs axis-aligned rectangle intersection test."""
    x0, y0 = p
    x1, y1 = q
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for pv, qv in ((-dx, x0 - bbox[0]), (dx, bbox[2] - x0), (-dy, y0 - bbox[1]), (dy, bbox[3] - y0)):
        if abs(pv) < 1e-12:
            if qv < 0:
                return False
        else:
            r = qv / pv
            if pv < 0:
                if r > t1:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False
                if r < t1:
                    t1 = r
    return t1 - t0 > 1e-9


# ── json ──────────────────────────────────────────────────────────────────────

def canonical_json(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False)


def sha256_json(value) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path, value, *, indent: int = 2):
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(value, fh, ensure_ascii=False, indent=indent, allow_nan=False)
        fh.write("\n")
    os.replace(tmp, path)


def is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def fmt_num(value: float) -> str:
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text
