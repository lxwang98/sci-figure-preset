#!/usr/bin/env python
"""Demo figure built with the figarchitect kit (original sci-figure implementation).

Pipeline: figure contract -> native scene -> SVG + PDF + PNG -> checks -> report.

Run:
  python demo_build.py [OUT_DIR]

The numbers in the bar chart come from the FigArchitect paper (arXiv:2612.16979):
relative Overall improvement of 11.7% (CraftBench) and 14.1% (FigureBench) over
direct SVG generation with Qwen3.8 Flash. This demo only uses the reported
numbers; it is not a reproduction of the authors' pipeline.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def _scripts_dir() -> Path:
    here = Path(__file__).resolve().parent
    cands = [Path(os.environ.get("FIGARCHITECT_SCRIPTS", "")) if os.environ.get("FIGARCHITECT_SCRIPTS") else None,
             here / "scripts", here.parent / "scripts"]
    for c in cands:
        if c is not None and (c / "fa_kit.py").is_file():
            return c
    raise SystemExit("cannot locate fa_kit.py; set FIGARCHITECT_SCRIPTS to the skill scripts dir")


sys.path.insert(0, str(_scripts_dir()))

from fa_checks import run_checks  # noqa: E402
from fa_common import OKABE_ITO, tint, write_json  # noqa: E402
from fa_drafts import make_contract  # noqa: E402
from fa_kit import Scene  # noqa: E402
from fa_render import render_files  # noqa: E402


def build(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    contract_path = out_dir / "figure_contract.json"

    contract = make_contract(
        title="FigArchitect-style native figure workflow",
        claim="A hierarchical contract, a native scene and a render-check loop keep every "
              "figure text- and shape-editable while the reported score improves over direct SVG.",
        width_in=7.0, height_in=3.2,
        regions=[
            {"id": "plan", "label": "Plan", "bbox": [10, 10, 160, 108], "role": "工作区"},
            {"id": "build", "label": "Build", "bbox": [184, 10, 164, 108], "role": "工作区"},
            {"id": "verify", "label": "Verify", "bbox": [360, 10, 134, 108], "role": "工作区"},
            {"id": "evidence", "label": "Evidence", "bbox": [10, 128, 240, 100], "role": "数据面板"},
            {"id": "revise", "label": "Revise", "bbox": [264, 128, 230, 100], "role": "工作区"},
        ],
        components=[
            {"id": "C-contract", "region_id": "plan", "label": "Contract",
             "representation": "native", "priority": "must"},
            {"id": "C-scene", "region_id": "build", "label": "Scene",
             "representation": "native", "priority": "must"},
            {"id": "C-check", "region_id": "verify", "label": "Render + check",
             "representation": "native", "priority": "must"},
            {"id": "C-revise", "region_id": "revise", "label": "Revise",
             "representation": "native", "priority": "must"},
            {"id": "C-evidence", "region_id": "evidence", "label": "Reported improvement",
             "representation": "native", "priority": "must",
             "data_source": "arXiv:2612.16979"},
        ],
        relations=[
            {"id": "L1", "source": "C-contract", "target": "C-scene", "kind": "flow",
             "label": "plan", "required": True},
            {"id": "L2", "source": "C-scene", "target": "C-check", "kind": "flow",
             "label": "render", "required": True},
            {"id": "L3", "source": "C-check", "target": "C-revise", "kind": "flow",
             "label": "diagnose", "required": True},
            {"id": "L4", "source": "C-revise", "target": "C-scene", "kind": "feedback",
             "label": "patch ops", "required": True},
        ],
        reading_order=["plan", "build", "verify", "evidence", "revise"],
        palette={"primary": OKABE_ITO["blue"], "secondary": OKABE_ITO["orange"],
                 "tertiary": OKABE_ITO["green"], "accent": OKABE_ITO["vermillion"],
                 "ink": "#222222", "muted": "#666666"},
        font_family="Arial", base_pt=8.0, min_pt=6.0,
        source="Demo figure, sci-figure preset figarchitect skill",
        verified_numbers=["11.7", "14.1"],
        required_labels=["Contract", "Scene", "Render + check", "Revise"],
        forbidden_labels=["TODO", "placeholder"],
    )
    write_json(str(contract_path), contract)

    s = Scene(7.0, 3.2, background="#FFFFFF", family="Arial", base_pt=8.0)
    s.attach_contract("figure_contract.json", str(contract_path))

    top = [16.0, 98.0]
    box_a = [14, top[0], 152, top[1]]
    box_b = [190, top[0], 152, top[1]]
    box_c = [366, top[0], 124, top[1]]
    box_d = [270, 132, 220, 92]
    box_e = [14, 132, 240, 92]

    s.card("card-contract", box_a, badge="A", title="Contract",
           body="claim · regions · components · relations\nfig-contract/v1 JSON",
           fill=tint(OKABE_ITO["blue"], 0.90), stroke=OKABE_ITO["blue"],
           region="plan", component="C-contract")
    s.card("card-scene", box_b, badge="B", title="Scene",
           body="native text, shapes and connectors\nfig-scene/v1 JSON",
           fill=tint(OKABE_ITO["orange"], 0.88), stroke=OKABE_ITO["orange"],
           region="build", component="C-scene")
    s.card("card-check", box_c, badge="C", title="Render + check",
           body="SVG preview, diagnostics, report\ncheck → patch → re-render",
           fill=tint(OKABE_ITO["green"], 0.88), stroke=OKABE_ITO["green"],
           region="verify", component="C-check")
    s.card("card-revise", box_d, badge="D", title="Revise",
           body="patch ops by element id, re-render\nstop when checks pass",
           fill=tint(OKABE_ITO["vermillion"], 0.90), stroke=OKABE_ITO["vermillion"],
           region="revise", component="C-revise")

    s.arrow_between("arrow-plan", box_a, box_b, from_side="right", to_side="left",
                    region="plan", component="C-contract", relation="L1",
                    meta={"role": "edge"})
    s.arrow_between("arrow-render", box_b, box_c, from_side="right", to_side="left",
                    region="build", component="C-scene", relation="L2",
                    meta={"role": "edge"})
    s.arrow_between("arrow-diagnose", box_c, box_d, from_side="bottom", to_side="top",
                    frac_from=0.52, frac_to=0.86,
                    region="verify", component="C-check", relation="L3",
                    meta={"role": "edge"})
    s.arrow_between("arrow-patch", box_d, box_b, from_side="top", to_side="bottom",
                    frac_from=0.14, frac_to=0.52,
                    region="revise", component="C-revise", relation="L4",
                    stroke=OKABE_ITO["vermillion"], meta={"role": "edge"})

    s.bar_panel(
        "chart-score", box_e,
        labels=["CraftBench", "FigureBench"],
        values=[11.7, 14.1],
        y_label="Overall improvement over direct SVG (%)",
        y_max=20.0, y_min=0.0,
        colors=[OKABE_ITO["blue"], OKABE_ITO["orange"]],
        value_fmt="{:.1f}",
        title="Reported improvement, Qwen3.8 Flash",
        data_source="arXiv:2612.16979, Overall: +11.7% CraftBench, +14.1% FigureBench",
        region="evidence", component="C-evidence",
    )

    scene_path = out_dir / "scene.json"
    s.write(str(scene_path))

    scene = s.to_scene()
    info = render_files(scene, str(out_dir), contract=contract,
                        contract_path=str(contract_path), base_dir=str(out_dir), dpi=300)
    report = run_checks(scene, contract, scene_path=str(scene_path),
                        contract_path=str(contract_path), svg_path=info["svg"])
    write_json(str(out_dir / "check_report.json"), report)
    print(f"scene:  {scene_path}")
    print(f"svg:    {info['svg']}")
    print(f"pdf:    {info['pdf']}")
    print(f"png:    {info['png']} ({info['width_px']}x{info['height_px']} px @ {info['dpi']} dpi)")
    for w in info.get("warnings", []):
        print(f"warning: {w}")
    print(f"checks: ok={report['ok']} errors={report['errors']} "
          f"warnings={report['warnings']}")
    for issue in report["issues"]:
        print(f"  [{issue['severity'].upper()}] {issue['code']}: {issue['message']} "
              f"{issue.get('ids', '')}")
    return report


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    build(out)
