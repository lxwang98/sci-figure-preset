"""Draft scaffolding helpers for the FigArchitect-style native figure workflow.

The helpers emit starter contract / scene JSON so the agent never has to write
large JSON literals by hand. They are deliberately conservative: the output is
a scaffold to be edited, not a finished figure.
"""
from __future__ import annotations

from fa_common import OKABE_ITO, write_json
from fa_contract import CONTRACT_SCHEMA

SCENE_SCHEMA = "fig-scene/v1"


def make_contract(title="Figure title", claim="", width_in=7.0, height_in=3.2,
                  regions=None, components=None, relations=None, reading_order=None,
                  palette=None, font_family="Arial", base_pt=8.0, min_pt=6.0,
                  source="", verified_numbers=None, required_labels=None,
                  forbidden_labels=None, min_contrast=4.5, figure_type="framework",
                  venue="target journal / conference (or internal)"):
    """Build a plain-dict fig-contract/v1 scaffold."""
    regions = [dict(r) for r in (regions or [])]
    components = [dict(c) for c in (components or [])]
    relations = [dict(r) for r in (relations or [])]
    reading_order = list(reading_order or [r["id"] for r in regions])
    if isinstance(source, dict):
        source_obj = dict(source)
    else:
        source_obj = {"kind": "note", "citation": str(source or ""), "grounded_facts": []}
    colors = {
        "primary": OKABE_ITO["blue"], "secondary": OKABE_ITO["orange"],
        "tertiary": OKABE_ITO["green"], "accent": OKABE_ITO["vermillion"],
        "purple": OKABE_ITO["purple"], "sky": OKABE_ITO["sky"],
        "ink": "#222222", "muted": "#666666",
    }
    if palette:
        if isinstance(palette, dict):
            colors.update(palette)
        else:
            colors = {f"c{i + 1}": str(v) for i, v in enumerate(palette)}
    contract = {
        "schema": CONTRACT_SCHEMA,
        "title": str(title),
        "claim": str(claim),
        "figure_type": figure_type,
        "venue": venue,
        "canvas": {"width_in": float(width_in), "height_in": float(height_in),
                   "background": "#FFFFFF"},
        "regions": regions,
        "components": components,
        "relations": relations,
        "reading_order": reading_order,
        "required_labels": list(required_labels or []),
        "forbidden_labels": list(forbidden_labels or []),
        "verified_numbers": [str(v) for v in (verified_numbers or [])],
        "palette": {"name": "okabe-ito", "colorblind": True, "colors": colors},
        "typography": {"font_family": font_family, "base_pt": float(base_pt),
                       "min_pt": float(min_pt), "allowed_fonts": [font_family]},
        "constraints": {"editable_text": True, "no_whole_image": True,
                        "min_contrast": float(min_contrast), "strict_palette": False,
                        "colorblind_safe": True},
        "source": source_obj,
    }
    return contract


def make_scene(width_in=7.0, height_in=3.2, background="#FFFFFF", elements=None,
               contract_path=None, contract_sha=None, revision=1, title=None):
    """Build a plain-dict fig-scene/v1 scaffold."""
    scene = {
        "schema": SCENE_SCHEMA,
        "revision": int(revision),
        "canvas": {"width_in": float(width_in), "height_in": float(height_in),
                   "background": background},
        "elements": list(elements or []),
    }
    if title:
        scene["title"] = str(title)
    if contract_path:
        scene["contract"] = {"path": str(contract_path), "sha256": str(contract_sha or "")}
    return scene


def write_contract(path, **kw):
    write_json(path, make_contract(**kw))
    return path


def write_scene(path, **kw):
    write_json(path, make_scene(**kw))
    return path
