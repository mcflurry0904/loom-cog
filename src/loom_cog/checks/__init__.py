"""Fail-closed B-Rep gates. Measurements are taken from the finished solid."""

from dataclasses import dataclass
from itertools import combinations
from math import dist, isfinite

import build123d as b
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector

from loom_cog.model import Axis, Hole, PartArtifact, Wall
from loom_cog.primitives import Point, at, cylinder
from loom_cog.specs import ProcessSpec, Specs

MAX_INTERSECTION = 1e-6
MAX_ERROR = 0.05
MAX_BORE_ERROR = 0.1
DIRECTIONS: dict[Axis, Point] = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}


class Rejected(ValueError):
    """Invalid configuration, broken solid or manufacturing limit exceeded."""


def require_solid(s: object) -> None:
    if not isinstance(s, b.Solid) or s.wrapped is None or not s.is_valid():
        raise Rejected("expected one valid B-Rep solid")
    if (
        not isfinite(s.volume)
        or s.volume <= 0
        or len(s.solids()) != 1
        or not s.shells()
        or not all(shell.wrapped is not None and shell.wrapped.Closed() for shell in s.shells())
    ):
        raise Rejected("non-positive volume or open shell")


def common_volume(a: b.Solid | b.Compound, b_: b.Solid | b.Compound) -> float:
    operation = BRepAlgoAPI_Common(a.wrapped, b_.wrapped)
    if not operation.IsDone() or operation.Shape().IsNull():
        raise Rejected("OCCT common failed")
    result = b.Compound(operation.Shape())
    volumes = [abs(s.volume) for s in result.solids()]
    volume = sum(volumes, 0.0)
    if not isfinite(volume) or (volumes and not result.is_valid()):
        raise Rejected("invalid Boolean intersection")
    return volume


def clearance(a: b.Solid | b.Compound, b_: b.Solid | b.Compound, label: str) -> float:
    value = common_volume(a, b_)
    if value > MAX_INTERSECTION:
        raise Rejected(f"{label}: collision {value:.9g} mm3")
    return value


def aligned(actual: list[Point], expected: list[Point], label: str) -> float:
    if not actual or len(actual) != len(expected):
        raise Rejected(f"{label}: missing hole(s)")
    errors = [dist(a, b_) for a, b_ in zip(actual, expected, strict=True)]
    if any(not isfinite(e) or e > MAX_ERROR for e in errors):
        raise Rejected(f"{label}: misalignment {max(errors):.6f} mm")
    return max(errors)


class Probes:
    def __init__(self, solid: b.Solid):
        self.solid = solid
        self.ray = IntCurvesFace_ShapeIntersector()
        self.ray.Load(solid.wrapped, 1e-7)
        self.limit = solid.bounding_box().diagonal + 1

    def sides(self, point: Point, axis: Axis) -> tuple[float, float]:
        line = gp_Lin(gp_Pnt(*point), gp_Dir(*DIRECTIONS[axis]))
        self.ray.Perform(line, -self.limit, self.limit)
        if not self.ray.IsDone():
            raise Rejected("measurement failed")
        hits = [self.ray.WParameter(i + 1) for i in range(self.ray.NbPnt())]
        try:
            return max(v for v in hits if v < 0), min(v for v in hits if v > 0)
        except ValueError as exc:
            raise Rejected(f"unbounded probe {point}, {axis}") from exc

    def wall(self, wall: Wall, p: ProcessSpec) -> float:
        if not self.solid.is_inside(wall.point):
            raise Rejected(f"{wall.name}: wall probe outside material {wall.point}")
        lo, hi = self.sides(wall.point, wall.axis)
        limit = p.structural_wall_mm if wall.structural else p.min_wall_mm
        if hi - lo < limit - 1e-6:
            raise Rejected(f"{wall.name}: {hi - lo:.3f} mm wall < {limit} mm")
        return hi - lo

    def hole(self, hole: Hole) -> float:
        # Opposite wall intercepts measure the real centre even for obround slots.
        if not isfinite(hole.target_mm) or not hole.target_mm > hole.diameter_mm > 0:
            raise Rejected(f"{hole.name}: invalid clearance gauge")
        actual = list(hole.point)
        widths = []
        for i, axis in enumerate(DIRECTIONS):
            if axis != hole.axis:
                lo, hi = self.sides(hole.point, axis)
                widths.append(hi - lo)
                actual[i] += (lo + hi) / 2
        point = (actual[0], actual[1], actual[2])
        error = aligned([point], [hole.point], hole.name)
        measured = [min(widths)] if hole.slotted else widths
        for width in measured:
            if not isfinite(width) or abs(width - hole.target_mm) > MAX_BORE_ERROR + 1e-7:
                raise Rejected(f"{hole.name}: bore {width:g} mm, expected {hole.target_mm:g} mm")
        # Through the entire grip, including steps or partial-depth obstructions.
        pin = at(cylinder(hole.target_mm, hole.length_mm), z=-hole.length_mm / 2)
        if hole.axis == "X":
            pin = pin.rotate(b.Axis.Y, 90)
        elif hole.axis == "Y":
            pin = pin.rotate(b.Axis.X, 90)
        clearance(self.solid, at(pin, *hole.point), f"{hole.name} gauge")
        return error


@dataclass(frozen=True)
class Inspection:
    volume_mm3: float
    bbox_size_mm: Point
    mass_g: float
    unit_price_cny: float
    walls_mm: dict[str, float]
    max_hole_error_mm: float
    intersections_mm3: dict[str, float]


def estimate(p: ProcessSpec, volume: float, dimensions: Point) -> tuple[float, float]:
    if not all(isfinite(v) and v > 0 for v in (*dimensions, volume)):
        raise Rejected("invalid volume or dimensions")
    if any(v > limit + 1e-6 for v, limit in zip(dimensions, p.bed_max_mm, strict=True)):
        raise Rejected(f"outside process bed {dimensions}")
    w, d, h = dimensions
    mass = volume * p.density_g_per_cm3 / 1000
    if p.category == "3d_print":
        if (
            max(w, d) > 250 + 1e-6
            or min(dimensions) < p.min_wall_mm - 1e-6
            or not p.price_cny_per_g
        ):
            raise Rejected("print size, wall or material rate")
        price = mass * p.price_cny_per_g
    else:
        if (
            not p.sheet_thickness_mm
            or abs(h - p.sheet_thickness_mm) > 1e-6
            or not p.price_cny_per_cm2
        ):
            raise Rejected("sheet thickness or material rate")
        price = w * d / 100 * p.price_cny_per_cm2
    # Retain unrounded unit costs for batch-priced prints.
    if p.min_order_price_cny == 0:
        return mass, price
    return mass, round(max(price, p.min_order_price_cny), 2)


def minimum_ligament(face: b.Face, limit: float) -> float:
    """OCCT wire distance including the outer border, arcs and oblique shoulders."""
    outlines = [(wire, wire.bounding_box()) for wire in face.wires()]
    best = float("inf")
    for (a, box), (other, peer) in combinations(outlines, 2):
        # This lower bound can only discard pairs that cannot improve best.
        if (
            max(
                box.min.X - peer.max.X,
                peer.min.X - box.max.X,
                box.min.Y - peer.max.Y,
                peer.min.Y - box.max.Y,
            )
            >= best
        ):
            continue
        gap = a.distance_to(other)
        if not isfinite(gap) or gap < limit - 1e-7:
            raise Rejected(f"sheet ligament {gap:g} mm at {box} / {peer}")
        best = min(best, gap)
    if not isfinite(best):
        raise Rejected("missing sheet apertures")
    return best


def inspect(part: PartArtifact, cfg: Specs) -> Inspection:
    p = cfg.processes[part.process]
    solid = part.solid
    require_solid(solid)
    size = solid.bounding_box().size
    dimensions = (size.X, size.Y, size.Z)
    volume = solid.volume
    mass, cost = estimate(p, volume, dimensions)
    if not part.walls or not part.holes or len({w.name for w in part.walls}) != len(part.walls):
        raise Rejected(f"{part.part_id}: missing or ambiguous inspection probes")
    probes = Probes(solid)
    walls = {w.name: probes.wall(w, p) for w in part.walls}
    if part.min_ligament_mm is not None or part.expected_inner_wires is not None:
        top = solid.faces().sort_by(b.Axis.Z)[-1]
        count = part.expected_inner_wires
        if count is not None and len(top.inner_wires()) != count:
            raise Rejected(f"{part.part_id}: expected {count} inner wires")
        if part.min_ligament_mm is not None:
            walls["minimum ligament"] = minimum_ligament(top, part.min_ligament_mm)
    error = max(probes.hole(h) for h in part.holes)
    intersections = {}
    for name, zone in part.keepouts.items():
        require_solid(zone)
        intersections[name] = clearance(solid, zone, f"{part.part_id}/{name}")
    return Inspection(volume, dimensions, mass, cost, walls, error, intersections)
