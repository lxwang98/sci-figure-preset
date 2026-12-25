"""Text measurement, wrapping and layout shared by renderer and checks.

Uses Pillow truetype metrics when available; falls back to a conservative
per-character estimate so the toolkit still runs without Pillow.
"""
from __future__ import annotations

import importlib.util
import os
import re
from functools import lru_cache

try:
    from PIL import ImageFont
except Exception:  # pragma: no cover
    ImageFont = None

_FONT_DIRS = [
    os.environ.get("WINDIR", r"C:\Windows") + r"\Fonts",
    "/usr/share/fonts/truetype",
    "/usr/share/fonts",
    "/Library/Fonts",
    "/System/Library/Fonts",
    os.path.expanduser("~/.fonts"),
    os.path.expanduser("~/.local/share/fonts"),
]

_FAMILY_FILES = {
    "Arial": {"normal": ["arial.ttf"], "bold": ["arialbd.ttf"],
              "italic": ["ariali.ttf"], "bold-italic": ["arialbi.ttf"]},
    "Helvetica": {"normal": ["arial.ttf", "Helvetica.ttf"], "bold": ["arialbd.ttf", "Helvetica-Bold.ttf"],
                  "italic": ["ariali.ttf"], "bold-italic": ["arialbi.ttf"]},
    "Times New Roman": {"normal": ["times.ttf"], "bold": ["timesbd.ttf"],
                        "italic": ["timesi.ttf"], "bold-italic": ["timesbi.ttf"]},
    "Calibri": {"normal": ["calibri.ttf"], "bold": ["calibrib.ttf"],
                "italic": ["calibrii.ttf"], "bold-italic": ["calibriz.ttf"]},
    "Noto Sans SC": {"normal": ["NotoSansSC-Regular.otf"], "bold": ["NotoSansSC-Bold.otf"],
                     "italic": ["NotoSansSC-Regular.otf"], "bold-italic": ["NotoSansSC-Bold.otf"]},
    "Noto Serif SC": {"normal": ["NotoSerifSC-Regular.otf"], "bold": ["NotoSerifSC-Bold.otf"],
                      "italic": ["NotoSerifSC-Regular.otf"], "bold-italic": ["NotoSerifSC-Bold.otf"]},
    "Microsoft YaHei": {"normal": ["msyh.ttc"], "bold": ["msyhbd.ttc"],
                        "italic": ["msyh.ttc"], "bold-italic": ["msyhbd.ttc"]},
    "SimHei": {"normal": ["simhei.ttf"], "bold": ["simhei.ttf"],
               "italic": ["simhei.ttf"], "bold-italic": ["simhei.ttf"]},
    "DejaVu Sans": {"normal": ["DejaVuSans.ttf"], "bold": ["DejaVuSans-Bold.ttf"],
                    "italic": ["DejaVuSans-Oblique.ttf"], "bold-italic": ["DejaVuSans-BoldOblique.ttf"]},
}


def _dejavu_dir():
    try:
        spec = importlib.util.find_spec("matplotlib")
    except Exception:
        return None
    if spec is None or not spec.origin:
        return None
    path = os.path.join(os.path.dirname(spec.origin), "mpl-data", "fonts", "ttf")
    return path if os.path.isdir(path) else None


@lru_cache(maxsize=256)
def font_path(family: str, weight: str = "normal", style: str = "normal"):
    family = (family or "Arial").strip()
    weight = "bold" if str(weight).lower() in ("bold", "600", "700", "800", "900") else "normal"
    style = "italic" if str(style).lower() in ("italic", "oblique") else "normal"
    key = "bold-italic" if (weight == "bold" and style == "italic") else (
        "bold" if weight == "bold" else ("italic" if style == "italic" else "normal"))
    names = _FAMILY_FILES.get(family, {}).get(key) or _FAMILY_FILES.get(family, {}).get("normal") or []
    candidates = []
    for d in _FONT_DIRS:
        for n in names:
            candidates.append(os.path.join(d, n))
    if family in ("DejaVu Sans", "DejaVu Serif", "DejaVu Sans Mono") or not candidates:
        dd = _dejavu_dir()
        if dd:
            dnames = {"normal": "DejaVuSans.ttf", "bold": "DejaVuSans-Bold.ttf",
                      "italic": "DejaVuSans-Oblique.ttf", "bold-italic": "DejaVuSans-BoldOblique.ttf"}
            candidates.append(os.path.join(dd, dnames[key]))
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


@lru_cache(maxsize=4096)
def _pil_font(path: str, ten_size: int):
    try:
        return ImageFont.truetype(path, ten_size)
    except Exception:
        return None


@lru_cache(maxsize=32768)
def measure_line(text: str, size: float, weight: str = "normal",
                 style: str = "normal", family: str = "Arial") -> float:
    """Width in paper units (pt) of a single line; conservative safety factor."""
    if not text:
        return 0.0
    path = font_path(family, weight, style)
    if ImageFont is not None and path:
        ten = max(10, int(round(float(size) * 10)))
        font = _pil_font(path, ten)
        if font is not None:
            try:
                w = font.getlength(text)
                return float(w) / 10.0 * 1.015 + 0.35
            except Exception:
                pass
    bold = 1.06 if str(weight).lower() == "bold" else 1.0
    return len(text) * float(size) * 0.56 * bold + 0.35


_CJK = re.compile(r"[\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef\u3000-\u303f]")


def _tokens(paragraph: str):
    tokens, buf = [], ""
    for ch in paragraph:
        if ch == " ":
            if buf:
                tokens.append(buf)
                buf = ""
            tokens.append(" ")
        elif _CJK.match(ch):
            if buf:
                tokens.append(buf)
                buf = ""
            tokens.append(ch)
        else:
            buf += ch
    if buf:
        tokens.append(buf)
    return tokens


def wrap_text(text: str, max_width: float, size: float, weight: str = "normal",
              style: str = "normal", family: str = "Arial"):
    """Wrap text to max_width. Returns (lines, forced_tokens)."""
    lines, forced = [], []
    for para in str(text).split("\n"):
        tokens = _tokens(para)
        cur = ""
        for tok in tokens:
            if tok == " ":
                if not cur:
                    continue
                if measure_line(cur + " ", size, weight, style, family) <= max_width:
                    cur += " "
                else:
                    lines.append(cur.rstrip())
                    cur = ""
                continue
            cand = cur + tok
            if measure_line(cand, size, weight, style, family) <= max_width + 1e-6:
                cur = cand
                continue
            if cur.strip():
                lines.append(cur.rstrip())
                cur = ""
            if measure_line(tok, size, weight, style, family) <= max_width + 1e-6:
                cur = tok
            else:
                forced.append(tok)
                piece = ""
                for ch in tok:
                    if not piece or measure_line(piece + ch, size, weight, style, family) <= max_width + 1e-6:
                        piece += ch
                    else:
                        lines.append(piece)
                        piece = ch
                cur = piece
        lines.append(cur.rstrip())
    return (lines or [""]), forced


def text_layout(el: dict, default_family: str = "Arial", default_size: float = 8.0) -> dict:
    """Compute line breaks, baselines and visual bbox of a text element.

    Two modes:
    * box mode (el has 'box' = [x, y, w, h]): wraps to box width, aligns inside.
    * point mode: 'x','y' is the first baseline; 'anchor' in start|middle|end.
    """
    size = float(el.get("size", default_size) or default_size)
    family = str(el.get("font") or el.get("font_family") or default_family)
    weight = str(el.get("weight", "normal") or "normal")
    style = str(el.get("style", "normal") or "normal")
    lh = float(el.get("line_height", 1.25) or 1.25)
    color = el.get("color") or el.get("fill") or "#111111"
    raw = str(el.get("text", ""))
    layout = {
        "size": size, "font_family": family, "weight": weight, "style": style,
        "line_height": lh, "color": color, "mode": "point", "anchor": "start",
        "tx": 0.0, "baselines": [], "lines": [], "max_width": 0.0,
        "block_height": 0.0, "bbox": [0.0, 0.0, 0.0, 0.0], "issues": [],
    }
    box = el.get("box")
    if isinstance(box, list) and len(box) == 4:
        bx, by, bw, bh = (float(v) for v in box)
        wrap = bool(el.get("wrap", True))
        if wrap:
            lines, forced = wrap_text(raw, max(0.5, bw), size, weight, style, family)
        else:
            lines, forced = raw.split("\n"), []
        maxw = max((measure_line(l, size, weight, style, family) for l in lines), default=0.0)
        n = len(lines)
        block_h = size * ((n - 1) * lh + 1.0)
        align = str(el.get("align", "center") or "center")
        valign = str(el.get("valign", "middle") or "middle")
        if align == "left":
            tx = bx
            x0, x1 = bx, bx + maxw
        elif align == "right":
            tx = bx + bw
            x0, x1 = bx + bw - maxw, bx + bw
        else:
            tx = bx + bw / 2.0
            x0, x1 = bx + bw / 2.0 - maxw / 2.0, bx + bw / 2.0 + maxw / 2.0
        if valign == "top":
            first = by + 0.75 * size
        elif valign == "bottom":
            first = by + bh - block_h + 0.75 * size
        else:
            first = by + (bh - block_h) / 2.0 + 0.75 * size
        baselines = [first + i * size * lh for i in range(n)]
        y0 = baselines[0] - 0.75 * size
        y1 = baselines[-1] + 0.25 * size
        bbox = [x0, y0, x1, y1]
        layout.update({"mode": "box", "lines": lines, "max_width": maxw, "tx": tx,
                       "anchor": {"left": "start", "right": "end"}.get(align, "middle"),
                       "baselines": baselines, "block_height": block_h, "bbox": bbox})
        if maxw > bw + 0.6:
            layout["issues"].append(("text.overflow_width",
                                     f"text width {maxw:.1f}pt exceeds box width {bw:.1f}pt"))
        if block_h > bh + 0.6:
            layout["issues"].append(("text.overflow_height",
                                     f"text block height {block_h:.1f}pt exceeds box height {bh:.1f}pt"))
        if forced:
            layout["issues"].append(("text.unbreakable_token",
                                     "word longer than box width: " + ", ".join(forced[:3])))
    else:
        x = float(el.get("x", 0.0) or 0.0)
        y = float(el.get("y", 0.0) or 0.0)
        anchor = str(el.get("anchor", "start") or "start")
        lines = raw.split("\n")
        maxw = max((measure_line(l, size, weight, style, family) for l in lines), default=0.0)
        n = len(lines)
        block_h = size * ((n - 1) * lh + 1.0)
        baselines = [y + i * size * lh for i in range(n)]
        x0 = x - maxw * (0.5 if anchor == "middle" else (1.0 if anchor == "end" else 0.0))
        x1 = x0 + maxw
        y0 = baselines[0] - 0.75 * size
        y1 = baselines[-1] + 0.25 * size
        layout.update({"mode": "point", "lines": lines, "max_width": maxw, "tx": x,
                       "anchor": anchor, "baselines": baselines, "block_height": block_h,
                       "bbox": [x0, y0, x1, y1]})
    return layout
