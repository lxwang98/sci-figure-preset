#!/usr/bin/env python
"""Starter build script for a native, editable figure (figarchitect skill).

1. Edit figure_contract.json: claim, regions, components, relations, labels.
2. Edit the geometry and text below (everything is in points; 1 in = 72 pt).
3. Run:  python figarchitect.py render scene.json --out out
         python figarchitect.py check  scene.json --out out
4. Look at out/final.png (read_image), fix what the check report and the image show,
   re-render. Stop when check_report.json reports ok=true with no errors.

The bar_panel() helper is only for simple bar charts; for any other chart, draw
native primitives (rect/ellipse/polyline/text) or an SVG generated from a data
file by fa_kit/fa_svgkit, and keep data provenance in meta.data_source.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def _scripts_dir() -> Path:
    here = Path(__file__).resolve().parent
    env = os.environ.get("FIGARCHITECT_SCRIPTS", "")
    cands = ([Path(env)] if env else []) + [here / "scripts", here.parent / "scripts"]
    for c in cands:
        if (c / "fa_kit.py").is_file():
            return c
    raise SystemExit("cannot locate fa_kit.py; set FIGARCHITECT_SCRIPTS to the skill scripts dir")


sys.path.insert(0, str(_scripts_dir()))

from fa_checks import run_checks  # noqa: E402
from fa_common import OKABE_ITO, write_json  # noqa: E402
from fa_kit import Scene, inset, side_anchor  # noqa: E402
from fa_render import render_files  # noqa: E402

OUT_DIR = Path(__file__).resolve().parent
W, H = 7.0, 3.2  # inches; change to 3.5 for single column

# ── 1. contract (kept in sync with figure_contract.json) ─────────────────────
CONTRACT_REL = "figure_contract.json"


def main():
    contract_path = OUT_DIR / CONTRACT_REL
    contract = None
    if contract_path.is_file():
        from fa_common import load_json
        contract = load_json(str(contract_path))

    # ── 2. scene ─────────────────────────────────────────────────────────────
    s = Scene(W, H, background="#FFFFFF", family="Arial", base_pt=8.0)
    s.attach_contract(CONTRACT_REL, str(contract_path))

    # Replace the placeholder geometry below with your own layout.
    a_box = [20, 30, 200, 120]
    b_box = [280, 30, 200, 120]
    s.card("card-1", a_box, badge="A", title="Input",
           body="data or method description",
           fill="#EAF2F8", stroke=OKABE_ITO["blue"],
           region="R1", component="C1")
    s.card("card-2", b_box, badge="B", title="Result",
           body="what the reader should take away",
           fill="#FBEAE0", stroke=OKABE_ITO["vermillion"],
           region="R2", component="C2")
    s.arrow_between("arrow-1", a_box, b_box, region="R1", component="C1",
                    relation="L1", meta={"role": "edge"})

    # Caption line (keep it a native text element; the caption belongs to the
    # figure legend / check report, not only here).
    s.text("caption-note", 20, 175, "Native editable text · shapes · connectors",
           size=7.0, color="#333333", region="R1", component="C1")

    scene_path = OUT_DIR / "scene.json"
    s.write(str(scene_path))

    # ── 3. render + check ────────────────────────────────────────────────────
    scene = s.to_scene()
    info = render_files(scene, str(OUT_DIR), contract=contract,
                        contract_path=(str(contract_path) if contract else None),
                        base_dir=str(OUT_DIR), dpi=300)
    report = run_checks(scene, contract, scene_path=str(scene_path),
                        contract_path=(str(contract_path) if contract else None),
                        svg_path=info["svg"])
    write_json(str(OUT_DIR / "check_report.json"), report)
    for w in info.get("warnings", []):
        print(f"warning: {w}")
    print(f"png: {info['png']} ({info['width_px']}x{info['height_px']} px)")
    print(f"checks: ok={report['ok']} errors={report['errors']} "
          f"warnings={report['warnings']}")
    for issue in report["issues"]:
        print(f"  [{issue['severity'].upper()}] {issue['code']}: {issue['message']} "
              f"{issue.get('ids', '')}")


if __name__ == "__main__":
    main()
