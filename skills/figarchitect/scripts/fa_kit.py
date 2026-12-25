"""Authoring kit for building fig-scene/v1 scenes in Python.

Original helper library for the sci-figure preset. Typical use:

    from fa_kit import Scene, OKABE_ITO, tint
    s = Scene(7.0, 3.2)
    s.attach_contract("figure_contract.json", "figure_contract.json")
    s.card("card-1", [20, 50, 80, 90], title="Contract",
           body="regions, components, relations", badge="A",
           stroke=OKABE_ITO["blue"], fill=tint(OKABE_ITO["blue"]), ...)
    s.arrow_between("arrow-1", box_a, box_b, component="C1", relation="L1")
    s.write("scene.json")

All coordinates are in points (1 in = 72 pt). Text is always native.
"""
from __future__ import annotations

import os
from typing import Iterable

from fa_common import (OKABE_ITO, dedupe_points, is_number, mix, sha256_file,
                       tint, shade, write_json)

__all__ = ["Scene", "OKABE_ITO", "tint", "mix", "shade", "inset", "row", "column",
           "gridbox", "side_anchor", "route_ortho"]


# ── pure geometry helpers ─────────────────────────────────────────────────────

def inset(box, dx, dy=None):
    x, y, w, h = (float(v) for v in box)
    dy = dx if dy is None else dy
    return [x + dx, y + dy, max(0.5, w - 2 * dx), max(0.5, h - 2 * dy)]


def row(box, n, gap=0.0, weights=None):
    x, y, w, h = (float(v) for v in box)
    if n <= 0:
        return []
    ws = list(weights) if weights else [1.0] * n
    total = sum(ws)
    usable = w - gap * (n - 1)
    out, cursor = [], x
    for i in range(n):
        size = usable * ws[i] / total
        out.append([cursor, y, size, h])
        cursor += size + gap
    return out


def column(box, n, gap=0.0, weights=None):
    x, y, w, h = (float(v) for v in box)
    if n <= 0:
        return []
    ws = list(weights) if weights else [1.0] * n
    total = sum(ws)
    usable = h - gap * (n - 1)
    out, cursor = [], y
    for i in range(n):
        size = usable * ws[i] / total
        out.append([x, cursor, w, size])
        cursor += size + gap
    return out


def gridbox(box, cols, rows, gapx=0.0, gapy=0.0):
    x, y, w, h = (float(v) for v in box)
    cw = (w - gapx * (cols - 1)) / cols
    rh = (h - gapy * (rows - 1)) / rows
    out = []
    for r in range(rows):
        for c in range(cols):
            out.append([x + c * (cw + gapx), y + r * (rh + gapy), cw, rh])
    return out


def side_anchor(box, side, frac=0.5):
    x, y, w, h = (float(v) for v in box)
    if side == "left":
        return (x, y + h * frac)
    if side == "right":
        return (x + w, y + h * frac)
    if side == "top":
        return (x + w * frac, y)
    if side == "bottom":
        return (x + w * frac, y + h)
    raise ValueError(f"side must be left|right|top|bottom, got {side!r}")


def route_ortho(p_from, side_from, p_to, side_to, stub=7.0, extra=None):
    """Orthogonal connector route between two side anchors."""
    dirs = {"left": (-1, 0), "right": (1, 0), "top": (0, -1), "bottom": (0, 1)}
    d1 = dirs[side_from]
    d2 = dirs[side_to]
    p1 = (p_from[0] + d1[0] * stub, p_from[1] + d1[1] * stub)
    p2 = (p_to[0] + d2[0] * stub, p_to[1] + d2[1] * stub)
    if side_from in ("left", "right"):
        elbow = (p2[0], p1[1])
    else:
        elbow = (p1[0], p2[1])
    pts = [p_from, p1, elbow, p2, p_to]
    if extra:
        pts = extra(pts) or pts
    return dedupe_points(pts)


class Scene:
    """Mutable scene builder with contract tagging and native primitives."""

    def __init__(self, width_in: float, height_in: float, *, background="#FFFFFF",
                 title=None, family="Arial", base_pt=8.0, contract_path=None):
        self.width_in = float(width_in)
        self.height_in = float(height_in)
        self.background = background
        self.title = title
        self.family = family
        self.base_pt = float(base_pt)
        self.elements = []
        self._ids = set()
        self._contract = None
        self.contract_path = contract_path

    # -- contract reference ---------------------------------------------------
    def attach_contract(self, contract_path: str, contract_file: str | None = None):
        """Record the contract path (relative to the scene file) and its content hash.

        The hash is the canonical-JSON hash of the parsed contract, so reformatting
        the contract file does not invalidate the scene while any semantic edit does.
        """
        contract_file = contract_file or contract_path
        if not os.path.isfile(contract_file):
            raise FileNotFoundError(f"contract file not found: {contract_file}")
        from fa_common import load_json, sha256_json
        self._contract = {"path": str(contract_path).replace("\\", "/"),
                          "sha256": sha256_json(load_json(contract_file))}
        self.contract_path = contract_path
        return self

    def _register(self, element):
        eid = element.get("id")
        if not isinstance(eid, str) or not eid:
            raise ValueError("element id must be a non-empty string")
        if eid in self._ids:
            raise ValueError(f"duplicate element id '{eid}'")
        self._ids.add(eid)
        self.elements.append(element)
        return element

    @staticmethod
    def tag(element, *, region=None, component=None, relation=None, **meta):
        m = dict(element.get("meta") or {})
        if region is not None:
            m["region_id"] = region
        if component is not None:
            m["component_id"] = component
        if relation is not None:
            m["relation_id"] = relation
        m.update(meta)
        element["meta"] = m
        return element

    # -- primitives -----------------------------------------------------------
    def text(self, id, x, y, text, *, size=None, color="#111111", weight="normal",
             style="normal", anchor="start", line_height=1.25, region=None,
             component=None, meta=None, **kw):
        el = {"id": id, "type": "text", "x": float(x), "y": float(y), "text": str(text),
              "size": float(size if size is not None else self.base_pt),
              "font": self.family, "color": color, "weight": weight, "style": style,
              "anchor": anchor, "line_height": line_height}
        el.update(kw)
        if meta:
            el["meta"] = dict(meta)
        self.tag(el, region=region, component=component)
        return self._register(el)

    def box_text(self, id, box, text, *, size=None, align="center", valign="middle",
                 wrap=True, color="#111111", weight="normal", style="normal",
                 line_height=1.25, region=None, component=None, meta=None, **kw):
        el = {"id": id, "type": "text", "box": [float(v) for v in box], "text": str(text),
              "size": float(size if size is not None else self.base_pt),
              "font": self.family, "color": color, "weight": weight, "style": style,
              "align": align, "valign": valign, "wrap": bool(wrap),
              "line_height": line_height}
        el.update(kw)
        if meta:
            el["meta"] = dict(meta)
        self.tag(el, region=region, component=component)
        return self._register(el)

    def rect(self, id, box, *, fill="#FFFFFF", stroke="none", stroke_width=0.8,
             rx=0.0, dash=None, opacity=None, region=None, component=None,
             meta=None, **kw):
        el = {"id": id, "type": "rect", "x": float(box[0]), "y": float(box[1]),
              "w": float(box[2]), "h": float(box[3]), "fill": fill, "stroke": stroke,
              "stroke_width": stroke_width}
        if rx:
            el["rx"] = float(rx)
        if dash:
            el["dash"] = dash
        if opacity is not None:
            el["opacity"] = opacity
        el.update(kw)
        if meta:
            el["meta"] = dict(meta)
        self.tag(el, region=region, component=component)
        return self._register(el)

    def ellipse(self, id, cx, cy, rx, ry, *, fill="#FFFFFF", stroke="none",
                stroke_width=0.8, opacity=None, region=None, component=None,
                meta=None, **kw):
        el = {"id": id, "type": "ellipse", "cx": float(cx), "cy": float(cy),
              "rx": float(rx), "ry": float(ry), "fill": fill, "stroke": stroke,
              "stroke_width": stroke_width}
        if opacity is not None:
            el["opacity"] = opacity
        el.update(kw)
        if meta:
            el["meta"] = dict(meta)
        self.tag(el, region=region, component=component)
        return self._register(el)

    def circle(self, id, cx, cy, r, **kw):
        return self.ellipse(id, cx, cy, r, r, **kw)

    def polygon(self, id, points, *, fill="#FFFFFF", stroke="none", stroke_width=0.8,
                opacity=None, region=None, component=None, meta=None, **kw):
        el = {"id": id, "type": "polygon",
              "points": [[float(p[0]), float(p[1])] for p in points],
              "fill": fill, "stroke": stroke, "stroke_width": stroke_width}
        if opacity is not None:
            el["opacity"] = opacity
        el.update(kw)
        if meta:
            el["meta"] = dict(meta)
        self.tag(el, region=region, component=component)
        return self._register(el)

    def polyline(self, id, points, *, stroke="#444444", stroke_width=1.0, dash=None,
                 arrow_start=False, arrow_end=False, arrow_size=None, region=None,
                 component=None, relation=None, meta=None, **kw):
        el = {"id": id, "type": "polyline",
              "points": [[float(p[0]), float(p[1])] for p in points],
              "stroke": stroke, "stroke_width": stroke_width, "fill": "none"}
        if dash:
            el["dash"] = dash
        if arrow_start:
            el["arrow_start"] = True
        if arrow_end:
            el["arrow_end"] = True
        if arrow_size is not None:
            el["arrow_size"] = float(arrow_size)
        el.update(kw)
        if meta:
            el["meta"] = dict(meta)
        self.tag(el, region=region, component=component, relation=relation)
        return self._register(el)

    def image(self, id, box, href, *, opacity=None, region=None, component=None,
              meta=None, **kw):
        el = {"id": id, "type": "image", "x": float(box[0]), "y": float(box[1]),
              "w": float(box[2]), "h": float(box[3]), "href": str(href)}
        if opacity is not None:
            el["opacity"] = opacity
        el.update(kw)
        if meta:
            el["meta"] = dict(meta)
        self.tag(el, region=region, component=component)
        return self._register(el)

    # -- composite helpers ----------------------------------------------------
    def card(self, id, box, *, title=None, body=None, badge=None, fill="#F4F8FB",
             stroke="#0072B2", stroke_width=0.9, rx=4.0, pad=6.0,
             title_size=None, body_size=None, title_color="#111111",
             body_color="#222222", badge_fill="#FFFFFF", badge_color="#111111",
             badge_stroke=None, region=None, component=None, title_align="left",
             meta=None, **kw):
        """Rounded card: rect + optional badge circle + title + wrapped body text.

        Returns {"rect", "badge", "title", "body"}. All parts carry the same
        region/component tags. Title/body text boxes are placed inside the card.
        """
        x, y, w, h = (float(v) for v in box)
        title_size = float(title_size if title_size is not None else self.base_pt + 0.5)
        body_size = float(body_size if body_size is not None else self.base_pt - 1.0)
        base_meta = dict(meta or {})
        if "role" not in base_meta:
            base_meta["role"] = "card"
        parts = {}
        parts["rect"] = self.rect(
            id, box, fill=fill, stroke=stroke, stroke_width=stroke_width, rx=rx,
            region=region, component=component, meta=base_meta, **kw)
        text_left = x + pad
        header_h = 0.0
        if badge:
            r = 6.2
            cx, cy = x + pad + r, y + 5.5 + r
            badge_stroke = badge_stroke or stroke
            parts["badge"] = self.circle(
                id + "-badge", cx, cy, r, fill=badge_fill, stroke=badge_stroke,
                stroke_width=0.8, region=region, component=component,
                meta={"role": "badge"})
            parts["badge-text"] = self.box_text(
                id + "-badge-text", [cx - r, cy - r, 2 * r, 2 * r], str(badge),
                size=min(7.0, self.base_pt - 1.0), weight="bold", color=badge_color,
                align="center", valign="middle", wrap=False,
                region=region, component=component, meta={"role": "badge"})
            text_left = x + pad + 2 * r + 4.0
            header_h = 25.0
        if title:
            title_box = [text_left, y + 4.0, w - (text_left - x) - pad, 17.0]
            parts["title"] = self.box_text(
                id + "-title", title_box, str(title), size=title_size, weight="bold",
                color=title_color, align=title_align, valign="middle", wrap=False,
                region=region, component=component, meta={"role": "title"})
            header_h = max(header_h, 25.0)
        if body:
            top = y + (header_h or pad)
            body_box = [x + pad, top, w - 2 * pad, max(4.0, y + h - pad - top)]
            parts["body"] = self.box_text(
                id + "-body", body_box, str(body), size=body_size, color=body_color,
                align="left", valign="top", wrap=True, line_height=1.32,
                region=region, component=component, meta={"role": "body"})
        return parts

    def arrow_between(self, id, from_box, to_box, *, from_side="right", to_side="left",
                      stub=7.0, frac_from=0.5, frac_to=0.5, stroke="#333333",
                      stroke_width=1.1, arrow_end=True, arrow_start=False,
                      region=None, component=None, relation=None, meta=None, **kw):
        p_from = side_anchor(from_box, from_side, frac_from)
        p_to = side_anchor(to_box, to_side, frac_to)
        pts = route_ortho(p_from, from_side, p_to, to_side, stub=stub)
        return self.polyline(id, pts, stroke=stroke, stroke_width=stroke_width,
                             arrow_end=arrow_end, arrow_start=arrow_start,
                             region=region, component=component, relation=relation,
                             meta=meta, **kw)

    def bar_panel(self, id, box, labels, values, *, y_label="", y_max=None,
                  y_min=0.0, colors=None, value_fmt="{:.2f}", value_size=6.2,
                  label_size=6.6, tick_size=6.2, title=None, data_source="",
                  region=None, component=None, errors=None, error_meaning=None,
                  show_values=True, meta=None):
        """Native bar chart panel built from rect/line/text primitives.

        Every bar/value/error-bar element carries meta.chart_id, meta.data_source
        and meta.data_values so the checker can verify value provenance.
        """
        x, y, w, h = (float(v) for v in box)
        labels = [str(l) for l in labels]
        values = [float(v) for v in values]
        if len(labels) != len(values):
            raise ValueError("labels and values must have the same length")
        if not data_source:
            raise ValueError("bar_panel requires data_source (provenance of the plotted numbers)")
        if errors is not None and len(errors) != len(values):
            raise ValueError("errors must have the same length as values")
        colors = list(colors) if colors else [OKABE_ITO["blue"]]
        vmax = float(y_max) if y_max is not None else max(values) * 1.18
        vmin = float(y_min)
        if vmax <= vmin:
            vmax = vmin + 1.0
        top_pad = 8.0 + (11.0 if title else 0.0) + (8.0 if show_values else 0.0)
        bottom_pad = 17.0
        left_pad = 26.0
        right_pad = 5.0
        plot_x0 = x + left_pad
        plot_x1 = x + w - right_pad
        plot_y_top = y + top_pad
        plot_y0 = y + h - bottom_pad

        def ypos(v):
            v = max(vmin, min(vmax, float(v)))
            return plot_y0 - (v - vmin) / (vmax - vmin) * (plot_y0 - plot_y_top)

        base_meta = {"chart_id": id, "data_source": data_source,
                     "data_values": values, "data_labels": labels}
        if meta:
            base_meta.update(meta)
        created = []
        if title:
            created.append(self.box_text(
                id + "-title", [x, y, w, 11], title, size=self.base_pt, weight="bold",
                align="center", valign="middle", wrap=False,
                region=region, component=component, meta=dict(base_meta, role="chart-title")))
        axis_meta = dict(base_meta, role="chart-axis")
        if errors is not None and error_meaning:
            axis_meta["error_meaning"] = error_meaning
        created.append(self.polyline(
            id + "-axis", [(plot_x0, plot_y_top), (plot_x0, plot_y0), (plot_x1, plot_y0)],
            stroke="#333333", stroke_width=0.9, arrow_end=False,
            region=region, component=component, meta=axis_meta))
        # y tick labels (min and max)
        created.append(self.box_text(
            id + "-ymax", [x, plot_y_top - 4.0, left_pad - 3.0, 8.0],
            (value_fmt.format(vmax).rstrip("0").rstrip(".") if y_max is not None else "max"),
            size=tick_size, color="#333333", align="right", valign="middle",
            wrap=False, region=region, component=component,
            meta=dict(base_meta, role="tick", ignore_numbers=True)))
        created.append(self.box_text(
            id + "-ymin", [x, plot_y0 - 4.0, left_pad - 3.0, 8.0],
            value_fmt.format(vmin).rstrip("0").rstrip("."), size=tick_size, color="#333333",
            align="right", valign="middle", wrap=False, region=region, component=component,
            meta=dict(base_meta, role="tick", ignore_numbers=True)))
        if y_label:
            created.append(self.text(
                id + "-ylabel", plot_x0, plot_y_top - 3.0, y_label, size=tick_size,
                color="#333333", anchor="start", region=region, component=component,
                meta=dict(base_meta, role="axis-label", ignore_numbers=True)))
        slot = (plot_x1 - plot_x0) / max(1, len(values))
        bar_w = slot * 0.56
        for i, (label, value) in enumerate(zip(labels, values)):
            cx = plot_x0 + i * slot + slot / 2.0
            yv = ypos(value)
            bar_meta = dict(base_meta, role="bar", data_value=value, label=label)
            created.append(self.rect(
                f"{id}-bar{i + 1}", [cx - bar_w / 2.0, yv, bar_w, plot_y0 - yv],
                fill=colors[i % len(colors)], stroke="none", rx=1.0,
                region=region, component=component, meta=bar_meta))
            created.append(self.box_text(
                f"{id}-lab{i + 1}", [cx - slot / 2.0, plot_y0 + 2.0, slot, max(12.0, bottom_pad - 4.0)],
                label, size=label_size, color="#222222", align="center", valign="top",
                wrap=True, line_height=1.15, region=region, component=component,
                meta=dict(base_meta, role="category-label")))
            if show_values:
                created.append(self.box_text(
                    f"{id}-val{i + 1}", [cx - 18.0, max(y + 1.0, yv - 10.5), 36.0, 9.0],
                    value_fmt.format(value), size=value_size, color="#222222",
                    align="center", valign="bottom", wrap=False,
                    region=region, component=component,
                    meta=dict(base_meta, role="value", data_value=value)))
            if errors is not None and errors[i]:
                e = float(errors[i])
                y_hi, y_lo = ypos(value + e), ypos(value - e)
                eb_meta = dict(base_meta, role="error-bar", error_bar=True,
                               error_meaning=error_meaning or "")
                created.append(self.polyline(
                    f"{id}-err{i + 1}", [(cx, y_lo), (cx, y_hi)], stroke="#222222",
                    stroke_width=0.9, region=region, component=component, meta=eb_meta))
                for side, yy in (("hi", y_hi), ("lo", y_lo)):
                    created.append(self.polyline(
                        f"{id}-errcap{i + 1}-{side}", [(cx - 2.6, yy), (cx + 2.6, yy)],
                        stroke="#222222", stroke_width=0.9,
                        region=region, component=component, meta=eb_meta))
        return created

    def legend_h(self, id, x, y, items, *, size=6.6, gap=10.0, swatch=6.0,
                 region=None, component=None):
        """Horizontal legend: swatch + label per item. Returns the end x."""
        cursor = float(x)
        for i, item in enumerate(items):
            color = item.get("color", OKABE_ITO["blue"])
            label = str(item.get("label", ""))
            self.rect(f"{id}-sw{i + 1}", [cursor, y, swatch, swatch], fill=color,
                      stroke="none", rx=1.0, region=region, component=component,
                      meta={"role": "legend"})
            from fa_text import measure_line
            width = measure_line(label, size)
            self.text(f"{id}-lb{i + 1}", cursor + swatch + 3.0, y + swatch - 1.2, label,
                      size=size, color="#222222", anchor="start", region=region,
                      component=component, meta={"role": "legend"})
            cursor += swatch + 3.0 + width + gap
        return cursor

    # -- output ---------------------------------------------------------------
    def to_scene(self, *, revision=1):
        canvas = {"width_in": self.width_in, "height_in": self.height_in,
                  "background": self.background}
        scene = {"schema": "fig-scene/v1",
                 "revision": int(revision), "canvas": canvas, "elements": self.elements}
        if self.title:
            scene["title"] = self.title
        if self._contract:
            scene["contract"] = self._contract
        return scene

    def write(self, path):
        write_json(path, self.to_scene())
        return path
