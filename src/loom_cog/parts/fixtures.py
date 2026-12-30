"""Mounting faces and matching nominal pin probes on principal planes."""

from dataclasses import dataclass, field

import build123d as b

from loom_cog.model import Axis, Hole
from loom_cog.primitives import Point, Tools, at, cut, plate
from loom_cog.specs import Screw, Specs


def turn(solid: b.Solid, axis: Axis) -> b.Solid:
    if axis == "Y":
        return solid.rotate(b.Axis.X, 90)
    if axis == "X":
        return solid.rotate(b.Axis.X, 90).rotate(b.Axis.Z, 90)
    return solid


def slab(
    width: float, height: float, depth: float, centre: Point, r: float, axis: Axis = "Y"
) -> b.Solid:
    """Width runs along X on a Y face, Y on an X face. Height always runs along Z."""
    return at(turn(at(plate(width, height, depth, r), z=-depth / 2), axis), *centre)


def round_root(solid: b.Solid, axis: b.Axis, point: Point, radius: float) -> b.Solid:
    edges = [
        e for e in solid.edges().filter_by(axis) if (e.center() - b.Vector(point)).length < 1e-5
    ]
    if len(edges) != 1:
        raise ValueError(f"expected a single root edge at {point}, found {len(edges)}")
    return solid.fillet(radius, edges)


@dataclass
class Drill:
    cfg: Specs
    process: str
    bores: list[b.Solid] = field(default_factory=list)
    holes: list[Hole] = field(default_factory=list)

    def add(
        self,
        name: str,
        point: Point,
        axis: Axis,
        size: Screw,
        t: float,
        *,
        travel: float = 0,
        angle: float = 0,
    ) -> None:
        tools = Tools(self.cfg, self.cfg.processes[self.process])
        bit = tools.adjust(size, t, angle, travel) if travel else tools.bore(size, t)
        self.bores.append(at(turn(at(bit, z=-t / 2), axis), *point))
        self.holes.append(
            Hole(
                name,
                point,
                axis,
                self.cfg.cots.fasteners[size].nominal_diameter_mm,
                t,
                tools.diameter(size, slotted=bool(travel)),
                slotted=bool(travel),
            )
        )

    def finish(self, stock: b.Solid) -> b.Solid:
        return cut(stock, *self.bores)
