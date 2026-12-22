"""Analytic solids, centred on XY and growing from z=0 unless specified.

A slot's travel is the distance *between* its semicircle centres. Feature
builders return tools, so the same geometry works on any installation face.
"""

from dataclasses import dataclass
from math import cos, pi, radians, sin, sqrt, tan

import build123d as b

from loom_cog.specs import ProcessSpec, Screw, Specs

Point = tuple[float, float, float]
XY = tuple[float, float]


def at(shape: b.Solid, x: float = 0, y: float = 0, z: float = 0) -> b.Solid:
    return shape.moved(b.Location((x, y, z)))


def _one(result: object) -> b.Solid:
    if isinstance(result, b.Solid):
        return result
    raise ValueError("Boolean did not yield one connected solid")


def join(stock: b.Solid, *pieces: b.Solid) -> b.Solid:
    return _one(stock.fuse(*pieces)).clean()


def cut(stock: b.Solid, *tools: b.Solid) -> b.Solid:
    return _one(stock.cut(*tools))


def plate(w: float, d: float, t: float, r: float = 0) -> b.Solid:
    if min(w, d, t) <= 0 or r < 0 or 2 * r >= min(w, d):
        raise ValueError("invalid plate dimensions")
    slab = at(b.Solid.make_box(w, d, t), -w / 2, -d / 2)
    return slab.fillet(r, slab.edges().filter_by(b.Axis.Z)) if r else slab


def cylinder(diameter: float, h: float) -> b.Solid:
    if min(diameter, h) <= 0:
        raise ValueError("nonpositive diameter or depth")
    return b.Solid.make_cylinder(diameter / 2, h)


def prism(points: list[XY], thickness: float) -> b.Solid:
    face = b.Face(b.Wire.make_polygon([(x, y, 0) for x, y in points]))
    return b.Solid.extrude(face, (0, 0, thickness))


def slot(width: float, travel: float, depth: float, angle: float = 0) -> b.Solid:
    if min(width, depth, travel) <= 0:
        raise ValueError("invalid slot dimensions")
    face = b.SlotOverall(width + travel, width, rotation=angle).faces()[0]
    return b.Solid.extrude(face, (0, 0, depth)).clean()


def pattern(dx: float, dy: float) -> list[XY]:
    return [(x, y) for x in (-dx / 2, dx / 2) for y in (-dy / 2, dy / 2)]


def gusset(run: float, rise: float, thickness: float, radius: float) -> b.Solid:
    """Right triangle in XZ, thickness towards -Y, eased long edges."""
    rib = prism([(0, 0), (run, 0), (0, rise)], thickness)
    return rib.fillet(radius, rib.edges().filter_by(b.Axis.Z)).rotate(b.Axis.X, 90)


def window(w: float, d: float, t: float, r: float) -> b.Solid:
    """Lightening aperture with stress-relief corners."""
    return plate(w, d, t, r)


@dataclass(frozen=True)
class Tools:
    specs: Specs
    process: ProcessSpec

    def diameter(self, size: Screw, *, slotted: bool = False) -> float:
        p = self.process
        offset = p.slot_width_offset_mm if slotted else p.hole_diameter_offset_mm
        return self.specs.cots.fasteners[size].nominal_diameter_mm + offset

    def bore(self, size: Screw, depth: float) -> b.Solid:
        return cylinder(self.diameter(size), depth)

    def adjust(
        self, size: Screw, depth: float, angle: float = 0, travel: float | None = None
    ) -> b.Solid:
        return slot(
            self.diameter(size, slotted=True),
            self.specs.features.adjustment_mm if travel is None else travel,
            depth,
            angle,
        )

    def recessed(self, size: Screw, depth: float, *, tapered: bool = False) -> b.Solid:
        bolt = self.specs.cots.fasteners[size]
        hole = self.diameter(size)
        head = bolt.head_diameter_mm + 2 * self.process.clearance_normal_mm
        half = radians(self.specs.features.countersink_angle_deg / 2)
        h = (
            (head - hole) / (2 * tan(half))
            if tapered
            else bolt.head_height_mm + self.process.clearance_tight_mm
        )
        if depth - h < max(self.process.structural_wall_mm, self.specs.features.clamp_floor_mm):
            raise ValueError("insufficient counterbore floor")
        recess = b.Solid.make_cone(hole / 2, head / 2, h) if tapered else cylinder(head, h)
        return join(cylinder(hole, depth - h), at(recess, z=depth - h))

    def nut_trap(self, size: Screw) -> b.Solid:
        nut = self.specs.cots.fasteners[size]
        r = (nut.nut_across_flats_mm + 2 * self.process.clearance_tight_mm) / sqrt(3)
        return prism(
            [(r * cos(i * pi / 3), r * sin(i * pi / 3)) for i in range(6)],
            nut.nut_thickness_mm + self.process.clearance_tight_mm,
        )

    def key(self, length: float) -> b.Solid:
        f = self.specs.features
        width = (
            min(self.specs.cots.extrusion_2020.slot_width_mm, f.nominal_key_mm)
            - self.process.extrusion_slot_boss_clearance_mm
        )
        return at(plate(length, width, f.boss_height_mm), z=-f.boss_height_mm)

    def pad_pocket(self, width: float, length: float) -> b.Solid:
        return plate(width, length, self.specs.cots.silicone_pad.recess)
