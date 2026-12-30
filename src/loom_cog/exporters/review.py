"""Off-line assembly review. These files never go into a vendor order.

Render the same located solids as the reference STEP. A small orthographic
depth buffer keeps thin, crossing rails correctly occluded without OpenGL.
"""

from copy import deepcopy
from pathlib import Path

import build123d as b
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from numpy.typing import NDArray
from OCP.BRepTools import BRepTools

from loom_cog.build import Build
from loom_cog.checks import Rejected
from loom_cog.parts import GROUPS
from loom_cog.primitives import Point

from .drawing import DIM, FAINT, INK

Array = NDArray[np.float64]
RGB = tuple[int, int, int]
CUSTOM: RGB = (21, 137, 141)
STOCK: RGB = (173, 189, 201)
DARK: RGB = (73, 92, 111)
PHONE: RGB = (170, 207, 227)
ACCENT: RGB = (233, 152, 65)


def _color(key: str, job: Build) -> RGB:
    if key.startswith("deck_plate"):
        return DARK
    if key.startswith("phone_") and key.endswith("_body"):
        return PHONE
    if key.endswith("_knob"):
        return ACCENT
    if key in ("coil", "stroke", "hand", "sentry"):
        return ACCENT
    if key in job.parts or any(key == m.name for mounts in job.placements.values() for m in mounts):
        return CUSTOM
    if key.startswith(
        ("psu", "switch", "perfboard", "motor", "drive", "GT2", "MGN", "guide", "shoe")
    ) or (key.startswith("idler_") and key.endswith(("_lower", "_upper"))):
        return DARK
    return STOCK


def _raster(triangles: Array, colors: Array, eye: Point, size: int) -> Array:
    front = np.array(eye, dtype=float)
    length = np.linalg.norm(front)
    if not np.isfinite(length) or not length:
        raise Rejected("invalid view direction")
    front /= length
    up = [0, 1, 0] if abs(front[2]) > 0.999 else [0, 0, 1]
    right = np.cross(up, front)
    right /= np.linalg.norm(right)
    top = np.cross(front, right)
    points = triangles @ np.stack((right, top, front), axis=1)
    coords = points.reshape(-1, 3)
    scale = (size - 6) / np.ptp(coords[:, :2], axis=0).max()
    coords[:, :2] -= (coords[:, :2].min(axis=0) + coords[:, :2].max(axis=0)) / 2
    coords[:, :2] *= scale
    coords[:, :2] += size / 2
    norm = np.cross(points[:, 1] - points[:, 0], points[:, 2] - points[:, 0])
    lower = np.maximum(0, np.ceil(points[:, :, :2].min(axis=1)).astype(int))
    upper = np.minimum(size - 1, np.floor(points[:, :, :2].max(axis=1)).astype(int))
    visible = np.flatnonzero((norm[:, 2] > 1e-8) & (lower <= upper).all(axis=1))
    unit = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    unit /= np.maximum(1e-12, np.linalg.norm(unit, axis=1, keepdims=True))
    levels = 0.65 + 0.42 * np.maximum(0, unit @ np.array([-0.3, -0.45, 0.84]))
    rgb = np.minimum(255, colors * levels[:, None])
    depth = np.full((size, size), -1e4)
    view: Array = np.full((size, size, 3), 255.0, dtype=np.float64)
    indices = np.arange(size)
    # Barycentric z interpolation inside each projected triangle.
    for idx in visible:
        x0, y0 = lower[idx]
        x1, y1 = upper[idx] + 1
        a, u, v = points[idx]
        u = u - a
        v = v - a
        dx = indices[x0:x1] - a[0]
        dy = indices[y0:y1, None] - a[1]
        area = norm[idx, 2]
        r = (v[1] * dx - v[0] * dy) / area
        s = (u[0] * dy - u[1] * dx) / area
        z = a[2] + u[2] * r + v[2] * s
        block = depth[y0:y1, x0:x1]
        closer = (z > block) & (r >= -1e-8) & (s >= -1e-8) & (r + s <= 1.00000001)
        block[closer] = z[closer]
        view[y0:y1, x0:x1][closer] = rgb[idx]
    edge = (np.abs(np.diff(depth, axis=0, prepend=-1e4)) > 4 / scale) | (
        np.abs(np.diff(depth, axis=1, prepend=-1e4)) > 4 / scale
    )
    view[edge & (depth > -1e4)] *= 0.65
    view /= 255
    return view[::-1]


def review(folder: Path, job: Build) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    solids = []
    triangles = {}
    palette = {}
    for key, original in job.scene.items():
        solid = deepcopy(original)
        color = _color(key, job)
        solid.label = key
        solid.color = b.Color(color[0] / 255, color[1] / 255, color[2] / 255)
        solids.append(solid)
        BRepTools.Clean_s(solid.wrapped)
        vertices, faces = solid.tessellate(0.1, 0.5)
        triangles[key] = np.array([(v.X, v.Y, v.Z) for v in vertices])[faces]
        palette[key] = np.tile(color, (len(faces), 1))
    assembly = b.Compound(children=solids, label="Loom Cog - reference only")
    if not b.export_step(assembly, folder / "assembly_reference.step"):
        raise Rejected("review assembly export failed")
    fig = Figure(figsize=(14, 10), dpi=150, facecolor="white")
    FigureCanvasAgg(fig)
    fig.text(0.035, 0.94, "LOOM   /   COG", color=DIM, weight="bold", size=13)
    fig.text(0.213, 0.94, "Assembly reference", color=INK, weight="bold", size=18)
    fig.text(0.965, 0.94, "DECK  Z = 0     /     mm     /     NTS", ha="right", color=DIM, size=10)
    for y in (0.915, 0.092):
        fig.add_artist(
            Line2D([0.035, 0.965], [y, y], lw=0.7, color=FAINT, transform=fig.transFigure)
        )

    def panel(
        keys: list[str], rect: tuple[float, float, float, float], eye: Point, pixels: int
    ) -> None:
        axis = fig.add_axes(rect)
        image = _raster(
            np.concatenate([triangles[k] for k in keys]),
            np.concatenate([palette[k] for k in keys]),
            eye,
            pixels,
        )
        axis.imshow(image, interpolation="lanczos")
        axis.axis("off")

    panel(list(job.scene), (0.025, 0.102, 0.62, 0.80), (0.85, -1.32, 0.85), 2100)
    head = [*GROUPS["z_head_carriage"], "hand", "coil", "stroke", "MGN12H", "GT2 -1", "GT2 1"]
    panel(head, (0.655, 0.525, 0.31, 0.35), (0.84, -1.2, 0.4), 1000)
    cell = [k for k in job.scene if "phone_01" in k]
    panel(cell, (0.655, 0.11, 0.31, 0.34), (1.6, -0.72, 0.95), 1000)
    for n, y, text in (
        ("01", 0.88, "FRAME  /  NEUTRAL POSITION"),
        ("02", 0.88, "CARRIAGE  /  RETRACTED"),
        ("03", 0.464, "SLOT  /  PHONE 01"),
    ):
        fig.text(0.04 if n == "01" else 0.66, y, f"{n}    {text}", size=9, weight="bold", color=DIM)
    fig.text(0.04, 0.047, "TEAL    Fabricated brackets", weight="bold", color=DIM, size=10)
    fig.text(0.29, 0.047, "GREY    Stock & deck", weight="bold", color=INK, size=10)
    fig.text(
        0.50, 0.047, "AMBER    Optics, actuator & locks", weight="bold", color="#9C5608", size=10
    )
    fig.text(
        0.965,
        0.047,
        "Envelope study   /   Belts & most screws omitted",
        ha="right",
        size=9,
        color=INK,
    )
    fig.savefig(folder / "assembly.png", format="png")
    fig.clear()
