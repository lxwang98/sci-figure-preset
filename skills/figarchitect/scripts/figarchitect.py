#!/usr/bin/env python
"""FigArchitect-style native figure workflow CLI (original sci-figure implementation).

Subcommands
  new DIR              scaffold a figure project (contract template + starter build script)
  validate-contract F  validate a fig-contract/v1 JSON
  validate-scene F     validate a fig-scene/v1 JSON (schema level)
  render SCENE         render native SVG, then PDF and PNG (via headless Edge + PyMuPDF)
  check SCENE          run the native-figure checks (contract coverage, layout, data, editability)
  patch SCENE --ops F  apply declarative patch ops to a scene and bump its revision
  smoke [--out DIR]    end-to-end self test using the bundled demo figure

Examples
  python figarchitect.py new paper_fig
  python figarchitect.py render paper_fig/scene.json --out paper_fig/out
  python figarchitect.py check  paper_fig/scene.json --out paper_fig/out
  python figarchitect.py patch  paper_fig/scene.json --ops paper_fig/ops.json
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from fa_checks import run_checks  # noqa: E402
from fa_common import load_json, write_json  # noqa: E402
from fa_contract import CONTRACT_SCHEMA, dump_template, validate_contract  # noqa: E402
from fa_render import render_files  # noqa: E402
from fa_scene import (apply_patch_ops, attach_contract, load_contract_for,  # noqa: E402
                      validate_scene)


def _print_issues(issues, limit=40):
    shown = 0
    for issue in issues:
        sev = issue.get("severity", "error").upper()
        ids = issue.get("ids") or issue.get("id") or ""
        ids_txt = (" " + json.dumps(ids, ensure_ascii=False)) if ids else ""
        print(f"  [{sev}] {issue.get('code')}: {issue.get('message', '')}{ids_txt}")
        shown += 1
        if shown >= limit:
            remaining = len(issues) - shown
            if remaining > 0:
                print(f"  ... {remaining} more")
            break


def _counts(issues):
    errors = sum(1 for i in issues if i.get("severity") == "error")
    warnings = sum(1 for i in issues if i.get("severity") == "warning")
    return errors, warnings


def cmd_new(args):
    from fa_drafts import make_contract
    out = os.path.abspath(args.dir)
    if os.path.exists(out) and os.listdir(out) and not args.force:
        print(f"directory exists and is not empty: {out} (use --force to write anyway)")
        return 2
    os.makedirs(out, exist_ok=True)
    contract_path = os.path.join(out, "figure_contract.json")
    if not os.path.isfile(contract_path) or args.force:
        contract = make_contract(
            title=args.title,
            claim="One sentence scientific claim of this figure.",
            width_in=args.width, height_in=args.height,
            regions=[
                {"id": "R1", "role": "panel", "label": "Input", "bbox_hint": [0.03, 0.09, 0.4, 0.62]},
                {"id": "R2", "role": "panel", "label": "Result", "bbox_hint": [0.55, 0.09, 0.4, 0.62]},
            ],
            components=[
                {"id": "C1", "region_id": "R1", "label": "Input", "representation": "native",
                 "priority": "must", "must_show": []},
                {"id": "C2", "region_id": "R2", "label": "Result", "representation": "native",
                 "priority": "must", "must_show": []},
            ],
            relations=[
                {"id": "L1", "source": "C1", "target": "C2", "kind": "flow",
                 "label": "leads to", "required": True},
            ],
            reading_order=["R1", "R2"],
            required_labels=[],
            forbidden_labels=["TODO", "placeholder"],
            source={"kind": "manuscript", "citation": "", "figure_number": "",
                    "grounded_facts": []},
        )
        write_json(contract_path, contract)
    starter = os.path.join(out, "build_figure.py")
    src = os.path.join(SKILL_DIR, "templates", "starter_build.py")
    with open(src, "r", encoding="utf-8") as fh:
        text = fh.read()
    with open(starter, "w", encoding="utf-8") as fh:
        fh.write(text)
    print(f"created {out}")
    print(f"  contract: {contract_path}")
    print(f"  build:    {starter}")
    print("next: edit the contract and build_figure.py, then run")
    print(f"  python {os.path.join(HERE, 'figarchitect.py')} render {os.path.join(out, 'scene.json')}")
    return 0


def cmd_validate_contract(args):
    contract = load_json(args.file)
    issues = validate_contract(contract)
    errs, warns = _counts(issues)
    print(f"contract: {args.file}  (errors={errs}, warnings={warns})")
    _print_issues(issues)
    return 1 if errs else 0


def cmd_validate_scene(args):
    scene = load_json(args.file)
    issues = validate_scene(scene)
    errs, warns = _counts(issues)
    print(f"scene: {args.file}  (errors={errs}, warnings={warns})")
    _print_issues(issues)
    return 1 if errs else 0


def cmd_render(args):
    scene_path = os.path.abspath(args.scene)
    scene = load_json(scene_path)
    base_dir = os.path.dirname(scene_path)
    contract, cpath = load_contract_for(scene_path, args.contract)
    if contract is None:
        print("warning: no figure contract attached; rendering without contract checks")
    out_dir = os.path.abspath(args.out) if args.out else base_dir
    os.makedirs(out_dir, exist_ok=True)
    info = render_files(scene, out_dir, contract=contract,
                        contract_path=cpath,
                        base_dir=base_dir, dpi=args.dpi,
                        want_png=not args.no_png, want_pdf=not args.no_pdf)
    print("rendered:")
    print(f"  svg: {info['svg']}")
    if info.get("pdf"):
        print(f"  pdf: {info['pdf']}")
    if info.get("png"):
        print(f"  png: {info['png']}  ({info['width_px']}x{info['height_px']} px @ {info['dpi']} dpi)")
    for w in info.get("warnings", []):
        print(f"  warning: {w}")
    return 0


def cmd_check(args):
    scene_path = os.path.abspath(args.scene)
    scene = load_json(scene_path)
    base_dir = os.path.dirname(scene_path)
    contract, cpath = load_contract_for(scene_path, args.contract)
    svg_path = os.path.abspath(args.svg) if args.svg else os.path.join(base_dir, "final.svg")
    if not os.path.isfile(svg_path):
        svg_path = None
    report = run_checks(scene, contract, scene_path=scene_path,
                        contract_path=cpath, svg_path=svg_path)
    out_dir = os.path.abspath(args.out) if args.out else base_dir
    os.makedirs(out_dir, exist_ok=True)
    report_path = os.path.join(out_dir, "check_report.json")
    write_json(report_path, report)
    print(f"checks: ok={report['ok']} errors={report['errors']} "
          f"warnings={report['warnings']}  stats={json.dumps(report['stats'])}")
    _print_issues(report["issues"])
    print(f"report: {report_path}")
    if args.strict:
        return 1 if (report["errors"] or report["warnings"]) else 0
    return 1 if report["errors"] else 0


def cmd_patch(args):
    scene_path = os.path.abspath(args.scene)
    scene = load_json(scene_path)
    ops = load_json(args.ops)
    if isinstance(ops, dict):
        ops = ops.get("ops", [])
    try:
        new_scene, results = apply_patch_ops(scene, ops, note=args.note)
    except ValueError as exc:
        print(f"patch failed: {exc}")
        return 1
    out = os.path.abspath(args.out) if args.out else scene_path
    write_json(out, new_scene)
    print(f"patched: {out} (revision {new_scene['revision']})")
    for r in results:
        extra = f" fields={r['fields']}" if r.get("fields") else ""
        print(f"  {r.get('op')} {r.get('id')}{extra}")
    return 0


def cmd_smoke(args):
    out = os.path.abspath(args.out) if args.out else tempfile.mkdtemp(prefix="figarchitect_smoke_")
    os.makedirs(out, exist_ok=True)
    demo_src = os.path.join(SKILL_DIR, "templates", "demo_build.py")
    demo_dst = os.path.join(out, "demo_build.py")
    shutil.copyfile(demo_src, demo_dst)
    print(f"smoke dir: {out}")
    env = dict(os.environ)
    env["FIGARCHITECT_SCRIPTS"] = HERE
    proc = subprocess.run([sys.executable, demo_dst], cwd=out, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", env=env)
    print(proc.stdout)
    if proc.returncode != 0:
        print(proc.stderr)
        return 1
    report = load_json(os.path.join(out, "check_report.json"))
    errs, warns = _counts(report["issues"])
    ok = report["ok"] and not errs
    print(f"smoke result: ok={ok} errors={errs} warnings={warns}")
    for issue in report["issues"]:
        sev = issue.get("severity", "").upper()
        ids = issue.get("ids") or ""
        print(f"  [{sev}] {issue.get('code')}: {issue.get('message', '')} {ids}")
    return 0 if ok else 1


def build_parser():
    p = argparse.ArgumentParser(
        prog="figarchitect",
        description="FigArchitect-style native editable figure workflow "
                    "(contract -> scene -> SVG/PDF/PNG -> checks -> patch).")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("new", help="scaffold a figure project")
    sp.add_argument("dir")
    sp.add_argument("--width", type=float, default=7.0, help="figure width in inches")
    sp.add_argument("--height", type=float, default=3.2, help="figure height in inches")
    sp.add_argument("--title", default="Figure title")
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(func=cmd_new)

    sp = sub.add_parser("validate-contract", help="validate a figure contract JSON")
    sp.add_argument("file")
    sp.set_defaults(func=cmd_validate_contract)

    sp = sub.add_parser("validate-scene", help="validate a scene JSON (schema level)")
    sp.add_argument("file")
    sp.set_defaults(func=cmd_validate_scene)

    sp = sub.add_parser("render", help="render scene JSON to native SVG + PDF + PNG")
    sp.add_argument("scene")
    sp.add_argument("--contract", default=None)
    sp.add_argument("--out", default=None)
    sp.add_argument("--dpi", type=int, default=300)
    sp.add_argument("--no-png", action="store_true")
    sp.add_argument("--no-pdf", action="store_true")
    sp.set_defaults(func=cmd_render)

    sp = sub.add_parser("check", help="audit contract coverage, layout, data and editability")
    sp.add_argument("scene")
    sp.add_argument("--contract", default=None)
    sp.add_argument("--svg", default=None)
    sp.add_argument("--out", default=None)
    sp.add_argument("--strict", action="store_true", help="fail on warnings too")
    sp.set_defaults(func=cmd_check)

    sp = sub.add_parser("patch", help="apply declarative patch ops and bump scene revision")
    sp.add_argument("scene")
    sp.add_argument("--ops", required=True, help="JSON file with a list of patch ops")
    sp.add_argument("--out", default=None)
    sp.add_argument("--note", default=None)
    sp.set_defaults(func=cmd_patch)

    sp = sub.add_parser("smoke", help="end-to-end self test with the bundled demo")
    sp.add_argument("--out", default=None)
    sp.set_defaults(func=cmd_smoke)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
