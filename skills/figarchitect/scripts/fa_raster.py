"""Rasterization/PDF export through a local Chromium (Edge/Chrome) headless
browser, plus PNG rendering from the PDF via PyMuPDF.

No network access is needed; everything is local. If no browser is found the
caller still keeps the editable SVG.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BROWSER_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/microsoft-edge",
    "/usr/bin/microsoft-edge-stable",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
]


class RasterError(RuntimeError):
    pass


def find_browser():
    env = os.environ.get("FIGARCHITECT_BROWSER")
    if env and os.path.isfile(env):
        return env
    for cand in BROWSER_CANDIDATES:
        if os.path.isfile(cand):
            return cand
    for name in ("msedge", "microsoft-edge", "chrome", "google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    return None


def _wrapper_html(svg_text: str, width_in: float, height_in: float) -> str:
    svg = svg_text
    if svg.lstrip().startswith("<?xml"):
        svg = svg.split("?>", 1)[1].lstrip()
    return (
        "<!doctype html><html><head><meta charset=\"utf-8\"><style>\n"
        f"@page {{ size: {width_in}in {height_in}in; margin: 0; }}\n"
        "html, body { margin: 0; padding: 0; background: #ffffff; "
        "-webkit-print-color-adjust: exact; print-color-adjust: exact; }\n"
        f"svg {{ display: block; width: {width_in}in; height: {height_in}in; }}\n"
        "</style></head><body>" + svg + "</body></html>"
    )


def svg_to_pdf(svg_text: str, pdf_path: str, width_in: float, height_in: float, *, timeout: int = 180):
    browser = find_browser()
    if not browser:
        raise RasterError("no local Chromium browser (Edge/Chrome) found; set FIGARCHITECT_BROWSER to its executable path")
    pdf_path = str(Path(pdf_path).resolve())
    Path(pdf_path).parent.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="figarchitect_")
    try:
        html_path = os.path.join(tmp, "wrapper.html")
        with open(html_path, "w", encoding="utf-8") as fh:
            fh.write(_wrapper_html(svg_text, width_in, height_in))
        profile = os.path.join(tmp, "profile")
        cmd = [
            browser, "--headless=new", "--disable-gpu", "--no-first-run",
            "--no-default-browser-check", "--disable-extensions", "--hide-scrollbars",
            "--no-pdf-header-footer", f"--user-data-dir={profile}",
            f"--print-to-pdf={pdf_path}", Path(html_path).resolve().as_uri(),
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            raise RasterError(f"headless browser timed out after {timeout}s") from exc
        if not os.path.isfile(pdf_path) or os.path.getsize(pdf_path) < 500:
            tail = (proc.stderr or b"").decode("utf-8", "replace")[-600:]
            raise RasterError(f"headless browser did not produce a PDF (exit {proc.returncode}): {tail}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return {"browser": browser, "pdf": pdf_path}


def pdf_to_png(pdf_path: str, png_path: str, dpi: float = 300):
    try:
        try:
            import pymupdf as fitz  # PyMuPDF >= 1.24
        except ImportError:
            import fitz  # PyMuPDF
    except Exception as exc:  # pragma: no cover
        raise RasterError("PyMuPDF is required to render the preview PNG; pip install pymupdf") from exc
    doc = fitz.open(pdf_path)
    try:
        if doc.page_count < 1:
            raise RasterError("PDF has no pages")
        page = doc[0]
        pix = page.get_pixmap(dpi=int(round(dpi)), alpha=False)
        Path(png_path).parent.mkdir(parents=True, exist_ok=True)
        pix.save(str(png_path))
        return {"width_px": pix.width, "height_px": pix.height}
    finally:
        doc.close()
