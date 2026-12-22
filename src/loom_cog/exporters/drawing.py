"""Headless orthographic inspection sheet from OpenCascade hidden-line removal."""

from collections.abc import Iterable
from pathlib import Path

import build123d as b
from matplotlib.axes import Axes
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GCPnts import GCPnts_QuasiUniformDeflection

from loom_cog.checks import Inspection
from loom_cog.model import PartArtifact
from loom_cog.primitives import XY, Point

INK = "#172B3C"
DIM = "#006B73"
FAINT = "#A2B4BF"
VIEWS: tuple[tuple[str, Point, Point], ...] = (
    ("TOP  /  XY", (0, 0, 1), (0, 1, 0)),
    ("ISOMETRIC", (1, -1, 1), (0, 0, 1)),
    ("FRONT  /  XZ", (0, -1, 0), (0, 0, 1)),
    ("RIGHT  /  YZ", (1, 0, 0), (0, 0, 1)),
)


def _lines(edges: Iterable[b.Edge]) -> list[list[XY]]:
    lines = []
    for edge in edges:
        arc = GCPnts_QuasiUniformDeflection(BRepAdaptor_Curve(edge.wrapped), 0.025)
        if arc.IsDone():
            points = [arc.Value(i + 1) for i in range(arc.NbPoints())]
            lines.append([(v.X(), v.Y()) for v in points])
    return lines


def _view(ax: Axes, solid: b.Solid, name: str, eye: Point, up: Point) -> None:
    visible, hidden = solid.project_to_viewport(eye, up, (0, 0, 0))
    iso = name == "ISOMETRIC"
    ink = _lines(visible)
    if not iso:
        ax.add_collection(
            LineCollection(_lines(hidden), colors=FAINT, linewidths=0.42, linestyles=(0, (3, 3)))
        )
    ax.add_collection(LineCollection(ink, colors=INK, linewidths=0.78))
    xs = [x for line in ink for x, _ in line]
    ys = [y for line in ink for _, y in line]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    w, h = x1 - x0, y1 - y0
    gap = max(h, w / 1.45) / 7
    if not iso:
        for x in (x0, x1):
            ax.plot([x, x], [y0 - gap * 0.12, y0 - gap * 1.28], color=DIM, lw=0.55)
        for y in (y0, y1):
            ax.plot([x1 + gap * 0.12, x1 + gap * 1.28], [y, y], color=DIM, lw=0.55)
        for start, end, label, angle in (
            ((x0, y0 - gap), (x1, y0 - gap), w, 0),
            ((x1 + gap, y0), (x1 + gap, y1), h, 90),
        ):
            ax.annotate(
                "",
                xy=end,
                xytext=start,
                arrowprops={
                    "arrowstyle": "<->",
                    "color": DIM,
                    "lw": 0.8,
                    "shrinkA": 0,
                    "shrinkB": 0,
                },
            )
            ax.text(
                (start[0] + end[0]) / 2,
                (start[1] + end[1]) / 2,
                f"{label:.2f}",
                color=DIM,
                va="center",
                ha="center",
                size=9,
                rotation=angle,
                bbox={"fc": "white", "ec": "none", "pad": 1.2},
            )
    margin = 0.65 if iso else 2
    ax.set(
        xlim=(x0 - gap * 0.65, x1 + gap * margin),
        ylim=(y0 - gap * margin, y1 + gap * 0.65),
        aspect="equal",
    )
    ax.axis("off")


def draw(part: PartArtifact, report: Inspection, path: Path) -> None:
    fig = Figure(figsize=(13, 9), dpi=150, facecolor="white")
    FigureCanvasAgg(fig)

    def rule(y: float) -> None:
        fig.add_artist(
            Line2D([0.035, 0.965], [y, y], lw=0.7, color=FAINT, transform=fig.transFigure)
        )

    fig.text(0.035, 0.943, "LOOM   /   COG", color=DIM, weight="bold", size=13)
    fig.text(0.21, 0.942, part.part_id, weight="bold", size=18, color=INK)
    fig.text(0.965, 0.945, "INSPECTION     /     mm     /     NTS", ha="right", size=10, color=DIM)
    rule(0.916)
    rule(0.528)
    for i, (title, eye, up) in enumerate(VIEWS):
        x, y = 0.04 + 0.47 * (i % 2), 0.555 - 0.385 * (i // 2)
        fig.text(x, y + 0.318, f"0{i + 1}    {title}", size=9, color=DIM, weight="bold")
        _view(fig.add_axes((x, y - 0.015, 0.45, 0.316)), part.solid, title, eye, up)
    rule(0.139)
    for i, note in enumerate(part.notes):
        fig.text(0.04, 0.102 - i * 0.032, note, color=INK, size=10)
    w, d, h = report.bbox_size_mm
    for i, note in enumerate(
        (
            part.process,
            f"{w:.2f}  x  {d:.2f}  x  {h:.2f}    mm",
            f"{report.mass_g:.2f} g     /     CNY {report.unit_price_cny:.2f}",
        )
    ):
        fig.text(0.96, 0.102 - i * 0.032, note, ha="right", color=DIM, size=10)
    fig.savefig(path, format="png")
    fig.clear()
