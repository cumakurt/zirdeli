"""Static, self-contained versions of the packaged portal logo."""

from base64 import b64encode
from functools import cache
from pathlib import Path
from xml.etree import ElementTree

from reportlab.graphics.shapes import Circle, Drawing, Group, Rect
from reportlab.graphics.svgpath import SvgPath
from reportlab.lib.colors import HexColor


@cache
def _logo() -> str:
    return (Path(__file__).resolve().parents[1] / "portal" / "logo.svg").read_text(encoding="utf-8")


@cache
def logo_uri() -> str:
    # Show the complete mark immediately, including when printing during page load.
    static = ".back,.left,.right,.draw{animation:none}.draw{stroke-dasharray:none}"
    svg = _logo().replace("</style>", static + "</style>")
    return "data:image/svg+xml;base64," + b64encode(svg.encode()).decode("ascii")


def pdf_logo(height: float) -> Drawing:
    """Render the portal's paths, buckles and eyes as native PDF vectors."""
    svg = ElementTree.fromstring(_logo())
    _, _, w, h = map(float, svg.attrib["viewBox"].split())
    scale = height / h
    drawing = Drawing(w * scale, height)
    group = Group(transform=(scale, 0, 0, -scale, 0, height))
    ink = HexColor("#111111")
    for node in svg.iter():
        tag = node.tag.split("}")[-1]
        attrs = node.attrib
        stroke = {
            "fillColor": None,
            "strokeColor": ink,
            "strokeWidth": 2.2 if "fine" in attrs.get("class", "") else 3.2,
            "strokeLineJoin": 1,
            "strokeLineCap": 1,
        }
        if tag == "path":
            group.add(SvgPath(attrs["d"], **stroke))
        elif tag == "rect":
            box = [float(attrs[k]) for k in ("x", "y", "width", "height")]
            radius = float(attrs.get("rx", 0))
            group.add(Rect(*box, rx=radius, ry=radius, **stroke))
        elif tag == "circle":
            dot = [float(attrs[k]) for k in ("cx", "cy", "r")]
            group.add(Circle(*dot, fillColor=ink, strokeColor=None))
    drawing.add(group)
    return drawing
