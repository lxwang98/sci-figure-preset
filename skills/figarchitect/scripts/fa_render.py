"""Native SVG renderer for fig-scene/v1.

Every scene element becomes a native SVG primitive: <text> for text,
<rect>/<ellipse>/<polygon>/<polyline> for shapes and connectors, <image> only
for explicit image leaves. Text is never converted to paths.
"""
from __future__ import annotations

import base64
import mimetypes
import os
from pathlib import Path
from xml.sax.saxutils import escape as _xml_escape

from fa_common import fmt_num, normalize_color
from fa_text import text_layout

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"


def _esc_text(value) -> str:
    return _xml_escape(str(value))


def _esc_attr(value) -> str:
    return _xml_escape(str(value)).replace('"', "&quot;")


def _points_str(points) -> str:
    return " ".join(f"{fmt_num(float(p[0]))},{fmt_num(float(p[1]))}" for p in points)


def _arrow_head(prev, tip, size):
    import math
    dx, dy = float(tip[0]) - float(prev[0]), float(tip[1]) - float(prev[1])
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return None
    ux, uy = dx / length, dy / length
    bx, by = float(tip[0]) - ux * size, float(tip[1]) - uy * size
    half = size * 0.42
    px, py = -uy, ux
    return [(float(tip[0]), float(tip[1])),
            (bx + px * half, by + py * half),
            (bx - px * half, by - py * half)]


def _text_svg(el: dict, family: str, base_size: float, index: int) -> str:
    lay = text_layout(el, family, base_size)
    color = normalize_color(lay["color"]) or "#111111"
    size = lay["size"]
    attrs = [
        f'x="{fmt_num(lay["tx"])}"',
        f'y="{fmt_num(lay["baselines"][0])}"',
        f'font-family="{_esc_attr(lay["font_family"])}"',
        f'font-size="{fmt_num(size)}"',
        f'fill="{color}"',
        f'data-fa-id="{_esc_attr(el["id"])}"',
    ]
    if str(lay["weight"]).lower() == "bold":
        attrs.append('font-weight="bold"')
    if str(lay["style"]).lower() in ("italic", "oblique"):
        attrs.append('font-style="italic"')
    if lay["anchor"] != "start":
        attrs.append(f'text-anchor="{lay["anchor"]}"')
    if el.get("opacity") is not None:
        attrs.append(f'opacity="{fmt_num(float(el["opacity"]))}"')
    lines = lay["lines"]
    body = _esc_text(lines[0])
    for line in lines[1:]:
        body += (f'<tspan x="{fmt_num(lay["tx"])}" '
                 f'dy="{fmt_num(size * lay["line_height"])}">{_esc_text(line)}</tspan>')
    return f'<text {" ".join(attrs)}>{body}</text>'


def _shape_paint(el: dict, default_fill="none", default_stroke="none") -> str:
    attrs = []
    fill = el.get("fill", default_fill)
    fill_norm = normalize_color(fill)
    attrs.append(f'fill="{fill_norm if fill_norm else "none"}"')
    stroke = el.get("stroke", default_stroke)
    stroke_norm = normalize_color(stroke)
    if stroke_norm:
        attrs.append(f'stroke="{stroke_norm}"')
        attrs.append(f'stroke-width="{fmt_num(float(el.get("stroke_width", 1.0) or 0.0))}"')
        dash = el.get("dash")
        if isinstance(dash, (list, tuple)):
            dash = ",".join(fmt_num(float(v)) for v in dash)
        if dash:
            attrs.append(f'stroke-dasharray="{_esc_attr(dash)}"')
    return " ".join(attrs)


def _image_href(href: str, base_dir: str) -> str:
    if href.startswith("data:"):
        return href
    path = href if os.path.isabs(href) else os.path.join(base_dir or ".", href)
    if not os.path.isfile(path):
        raise FileNotFoundError(f"image href not found: {href} (resolved {path})")
    with open(path, "rb") as fh:
        raw = fh.read()
    mime = mimetypes.guess_type(path)[0]
    if not mime:
        ext = Path(path).suffix.lower()
        mime = {".svg": "image/svg+xml", ".png": "image/png",
                ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}.get(ext, "application/octet-stream")
    return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"


def render_svg(scene: dict, contract: dict | None = None, *, base_dir: str | None = None) -> str:
    canvas = scene.get("canvas") or {}
    w_in = float(canvas.get("width_in", 7.0))
    h_in = float(canvas.get("height_in", 4.0))
    W, H = w_in * 72.0, h_in * 72.0
    typo = (contract or {}).get("typography") or {}
    family = str(typo.get("font_family") or "Arial")
    base_size = float(typo.get("base_pt", 8.0) or 8.0)
    background = normalize_color(canvas.get("background", "#FFFFFF")) or "#FFFFFF"
    title = scene.get("title") or (contract or {}).get("title") or "Scientific figure"
    desc = (contract or {}).get("claim") or scene.get("description") or ""
    out = ['<?xml version="1.0" encoding="UTF-8"?>']
    out.append(
        f'<svg xmlns="{SVG_NS}" xmlns:xlink="{XLINK_NS}" version="1.1" '
        f'width="{fmt_num(w_in)}in" height="{fmt_num(h_in)}in" '
        f'viewBox="0 0 {fmt_num(W)} {fmt_num(H)}" font-family="{_esc_attr(family)}">'
    )
    out.append(f"<title>{_esc_text(title)}</title>")
    out.append(f"<desc>{_esc_text(desc)}</desc>")
    out.append(f'<rect data-fa-id="__background" x="0" y="0" width="{fmt_num(W)}" '
               f'height="{fmt_num(H)}" fill="{background}" stroke="none"/>')
    for i, el in enumerate(scene.get("elements", [])):
        if not isinstance(el, dict):
            continue
        etype = el.get("type")
        eid = _esc_attr(el.get("id", f"el{i}"))
        if etype == "text":
            out.append(_text_svg(el, family, base_size, i))
        elif etype == "rect":
            attrs = [
                f'x="{fmt_num(float(el.get("x", 0)))}"',
                f'y="{fmt_num(float(el.get("y", 0)))}"',
                f'width="{fmt_num(float(el.get("w", 0)))}"',
                f'height="{fmt_num(float(el.get("h", 0)))}"',
            ]
            rx = float(el.get("rx", 0) or 0)
            if rx > 0:
                attrs.append(f'rx="{fmt_num(rx)}"')
            attrs.append(_shape_paint(el))
            if el.get("opacity") is not None:
                attrs.append(f'opacity="{fmt_num(float(el["opacity"]))}"')
            attrs.append(f'data-fa-id="{eid}"')
            out.append(f'<rect {" ".join(attrs)}/>')
        elif etype == "ellipse":
            attrs = [
                f'cx="{fmt_num(float(el.get("cx", 0)))}"',
                f'cy="{fmt_num(float(el.get("cy", 0)))}"',
                f'rx="{fmt_num(float(el.get("rx", 0)))}"',
                f'ry="{fmt_num(float(el.get("ry", 0)))}"',
                _shape_paint(el),
            ]
            if el.get("opacity") is not None:
                attrs.append(f'opacity="{fmt_num(float(el["opacity"]))}"')
            attrs.append(f'data-fa-id="{eid}"')
            out.append(f'<ellipse {" ".join(attrs)}/>')
        elif etype == "polygon":
            attrs = [f'points="{_points_str(el.get("points", []))}"', _shape_paint(el)]
            if el.get("opacity") is not None:
                attrs.append(f'opacity="{fmt_num(float(el["opacity"]))}"')
            attrs.append('stroke-linejoin="round"')
            attrs.append(f'data-fa-id="{eid}"')
            out.append(f'<polygon {" ".join(attrs)}/>')
        elif etype == "polyline":
            _polyline_svg(out, el)
        elif etype == "image":
            href = _image_href(str(el.get("href", "")), base_dir or ".")
            attrs = [
                f'x="{fmt_num(float(el.get("x", 0)))}"',
                f'y="{fmt_num(float(el.get("y", 0)))}"',
                f'width="{fmt_num(float(el.get("w", 0)))}"',
                f'height="{fmt_num(float(el.get("h", 0)))}"',
                f'href="{href}"',
                f'xlink:href="{href}"',
                'preserveAspectRatio="xMidYMid meet"',
            ]
            if el.get("opacity") is not None:
                attrs.append(f'opacity="{fmt_num(float(el["opacity"]))}"')
            attrs.append(f'data-fa-id="{eid}"')
            out.append(f'<image {" ".join(attrs)}/>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def _polyline_svg(out: list, el: dict):
    eid = _esc_attr(el.get("id", "line"))
    stroke = normalize_color(el.get("stroke", "#444444")) or "#444444"
    sw = float(el.get("stroke_width", 1.0) or 1.0)
    size = float(el.get("arrow_size", max(5.0, sw * 4.2)) or 5.0)
    pts = [tuple(float(v) for v in p) for p in el.get("points", [])]
    if len(pts) < 2:
        return
    line_pts = list(pts)
    heads = []
    if el.get("arrow_end"):
        head = _arrow_head(pts[-2], pts[-1], size)
        if head:
            heads.append(head)
            line_pts[-1] = (head[1][0] + (head[2][0] - head[1][0]) / 2.0,
                            head[1][1] + (head[2][1] - head[1][1]) / 2.0)
    if el.get("arrow_start"):
        head = _arrow_head(pts[1], pts[0], size)
        if head:
            heads.append(head)
            line_pts[0] = (head[1][0] + (head[2][0] - head[1][0]) / 2.0,
                           head[1][1] + (head[2][1] - head[1][1]) / 2.0)
    attrs = [
        f'points="{_points_str(line_pts)}"',
        'fill="none"',
        f'stroke="{stroke}"',
        f'stroke-width="{fmt_num(sw)}"',
        'stroke-linejoin="round"',
        'stroke-linecap="butt"',
    ]
    dash = el.get("dash")
    if isinstance(dash, (list, tuple)):
        dash = ",".join(fmt_num(float(v)) for v in dash)
    if dash:
        attrs.append(f'stroke-dasharray="{_esc_attr(dash)}"')
    if el.get("opacity") is not None:
        attrs.append(f'opacity="{fmt_num(float(el["opacity"]))}"')
    attrs.append(f'data-fa-id="{eid}"')
    out.append(f'<polyline {" ".join(attrs)}/>')
    for head in heads:
        out.append(f'<polygon points="{_points_str(head)}" fill="{stroke}" stroke="none" '
                   f'data-fa-id="{eid}-arrow" stroke-linejoin="round"/>')


def render_files(scene: dict, out_dir: str, *, contract: dict | None = None,
                 contract_path: str | None = None, base_dir: str | None = None,
                 dpi: float = 300, want_png: bool = True, want_pdf: bool = True,
                 stem: str = "final") -> dict:
    """Write final.svg, final.pdf and final.png into out_dir.

    Returns {"svg", "pdf", "png", "width_px", "height_px", "warnings"}.
    """
    import fa_raster as raster

    out_dir = str(Path(out_dir).resolve())
    os.makedirs(out_dir, exist_ok=True)
    svg_text = render_svg(scene, contract, base_dir=base_dir)
    svg_path = os.path.join(out_dir, stem + ".svg")
    with open(svg_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(svg_text)
    result = {"svg": svg_path, "pdf": None, "png": None, "width_px": None,
              "height_px": None, "warnings": [], "dpi": dpi}
    canvas = scene.get("canvas") or {}
    w_in = float(canvas.get("width_in", 7.0))
    h_in = float(canvas.get("height_in", 4.0))
    pdf_path = os.path.join(out_dir, stem + ".pdf")
    png_path = os.path.join(out_dir, stem + ".png")
    pdf_ok = False
    if want_pdf or want_png:
        try:
            info = raster.svg_to_pdf(svg_text, pdf_path, w_in, h_in)
            pdf_ok = True
            if want_pdf:
                result["pdf"] = pdf_path
            else:
                os.remove(pdf_path)
        except Exception as exc:
            result["warnings"].append(f"PDF/PNG export skipped: {exc}")
    if want_png and pdf_ok:
        try:
            tmp_pdf = pdf_path if os.path.isfile(pdf_path) else None
            if tmp_pdf is None:
                tmp = raster.svg_to_pdf(svg_text, os.path.join(out_dir, ".tmp_preview.pdf"), w_in, h_in)
                tmp_pdf = tmp["pdf"]
            dims = raster.pdf_to_png(tmp_pdf, png_path, dpi=dpi)
            result["png"] = png_path
            result["width_px"] = dims["width_px"]
            result["height_px"] = dims["height_px"]
            if tmp_pdf != pdf_path:
                os.remove(tmp_pdf)
        except Exception as exc:
            result["warnings"].append(f"PNG export skipped: {exc}")
    return result
