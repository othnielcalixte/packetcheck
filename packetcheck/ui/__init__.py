"""UI helpers for app.py: the emblem images and the shatter-intro component."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import streamlit.components.v1 as components

UI_DIR = Path(__file__).resolve().parent
ASSETS = UI_DIR.parents[1] / "assets"

# a plain-HTML component (packetcheck/ui/intro/index.html): no Node / npm needed
_intro = components.declare_component("packetcheck_intro", path=str(UI_DIR / "intro"))


def emblem_src(name: str) -> str:
    """Data URL for an emblem piece: eye | arrow_left | arrow_right.
    A file in assets/custom/ (png, jpg or svg with the same name) replaces the default."""
    for folder in (ASSETS / "custom", ASSETS):
        for ext, mime in ((".png", "image/png"), (".jpg", "image/jpeg"), (".svg", "image/svg+xml")):
            p = folder / f"{name}{ext}"
            if p.exists():
                return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()
    return ""


def emblem_path(name: str) -> str:
    """File path of an emblem piece (same lookup as emblem_src), e.g. for a chat avatar."""
    for folder in (ASSETS / "custom", ASSETS):
        for ext in (".png", ".jpg", ".svg"):
            p = folder / f"{name}{ext}"
            if p.exists():
                return str(p)
    return ""


def stylesheet() -> str:
    """The app's CSS (packetcheck/ui/style.css): colours, hatches, cards, chips."""
    return (UI_DIR / "style.css").read_text(encoding="utf-8")


def crack_center() -> list[float]:
    """Where the hover cracks start on the eye (fractions of its width/height).
    A custom emblem can set it in assets/custom/emblem.json: {"crack_center": [x, y]}."""
    cfg = ASSETS / "custom" / "emblem.json"
    if (ASSETS / "custom" / "eye.png").exists() or (ASSETS / "custom" / "eye.svg").exists():
        try:
            x, y = json.loads(cfg.read_text(encoding="utf-8"))["crack_center"]
            return [float(x), float(y)]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return [0.5, 0.5]


def intro():
    """Shows the emblem; returns {"entered": True, ...} once it has been clicked and shattered."""
    return _intro(left=emblem_src("arrow_left"), center=emblem_src("eye"),
                  right=emblem_src("arrow_right"), crack_center=crack_center(),
                  key="pc_intro", default=None)
