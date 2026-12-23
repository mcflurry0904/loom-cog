"""Stationary stock and cut lengths in the deck frame (millimetres)."""

from dataclasses import dataclass
from typing import Literal

import build123d as b

from loom_cog import cots
from loom_cog.parts.deck_plate import stiffener_points, supports
from loom_cog.parts.gantry_and_enclosure_kit import box_thickness
from loom_cog.parts.sentry_boom_kit import datums, optics
from loom_cog.primitives import Point, at, cut, cylinder, join, plate
from loom_cog.specs import Specs

from .layout import Layout, fans, guide_height


@dataclass(frozen=True)
class Beam:
    name: str
    axis: Literal["X", "Y", "Z"]
    start: Point
    length: float

    def shape(self, cfg: Specs) -> b.Solid:
        stock = cots.extrusion_2020(cfg.cots, self.length)
        if self.axis == "X":
            stock = stock.rotate(b.Axis.Y, 90)
        if self.axis == "Y":
            stock = stock.rotate(b.Axis.X, -90)
        return at(stock, *self.start)


def beams(cfg: Specs) -> list[Beam]:
    m = cfg.frame.machine
    r = m.rails_mm
    levels = m.levels_z_mm
    h = cfg.cots.extrusion_2020.width_mm / 2
    low = levels.lower_rail_center_z - levels.deck_top_z
    mid = levels.mid_rail_center_z - levels.deck_top_z
    top = levels.upper_gantry_rail_z - levels.deck_top_z
    left = r.left + h
    width = r.right - r.left - 2 * h
    back, front = -r.back, -r.front
    length = back - front - 2 * h
    rails = []
    for i, x in enumerate((r.left, r.right)):
        for j, y in enumerate((back, front)):
            rails.append(Beam(f"post_{i}_{j}", "Z", (x, y, low - h), top - low))
        rails.extend(
            [
                Beam(f"lower_{i}", "Y", (x, front + h, low), length),
                Beam(f"middle_{i}", "Y", (x, front + h, mid), length),
                Beam(f"upper_{i}", "Y", (x, front - h, top), length + 4 * h),
            ]
        )
    for i, y in enumerate((front, back)):
        rails.append(Beam(f"bottom_{i}", "X", (left, y, low), width))
    pad_points = supports(cfg)
    start = min(y for x, y in pad_points) - 1.6 * h
    end = max(y for x, y in pad_points) + 1.6 * h
    # Six 3 mm hard spacers bridge the gap from the side ledges to the sheet.
    for i, y in enumerate((start, end)):
        rails.append(Beam(f"cross_{i}", "X", (left, y, mid), width))
    for i, x in enumerate(sorted({x for x, y in pad_points})):
        rails.append(Beam(f"ledge_{i}", "Y", (x, start + h, mid), end - start - 2 * h))
    inner = min(x for x, y in pad_points) + h
    rails.append(
        Beam(
            "stiffener",
            "X",
            (inner, -cfg.frame.deck_plate.stiffener_y_mm, mid),
            max(x for x, y in pad_points) - h - inner,
        )
    )
    pitch = cfg.cots.cooling_fan_120.hole_pitch_mm
    for i, y in enumerate(sorted({y + dy for x, y in fans(cfg) for dy in (-pitch / 2, pitch / 2)})):
        rails.append(Beam(f"fan_rail_{i}", "X", (left, y, low), width))
    foot, corner, stage = datums(cfg)
    rails.extend(
        [
            Beam("rear", "X", (left, back, top), width),
            Beam("mast", "Z", (foot[0], back, top + h), corner[2] - top - 2 * h),
            Beam("boom", "Y", (foot[0], stage[1] - 40, corner[2]), back + h - stage[1] + 40),
        ]
    )
    return rails


def cross_beam(cfg: Specs, offset: float) -> Beam:
    r = cfg.frame.machine.rails_mm
    width = cfg.cots.extrusion_2020.width_mm
    return Beam(
        "X beam", "X", (r.left + width / 2, offset, guide_height(cfg)), r.right - r.left - width
    )


def static_stock(cfg: Specs, layout: Layout) -> dict[str, b.Solid]:
    m = cfg.frame.machine
    c = cfg.cots
    z = m.levels_z_mm
    solids = {beam.name: beam.shape(cfg) for beam in beams(cfg)}
    foot = c.frame_foot
    pad = plate(foot.width_mm, foot.width_mm, foot.installed_height_mm)
    for ix, x in enumerate((m.rails_mm.left, m.rails_mm.right)):
        for iy, y in enumerate((-m.rails_mm.back, -m.rails_mm.front)):
            solids[f"foot_{ix}_{iy}"] = at(pad, x, y, -z.deck_top_z)
    solids["sentry"] = optics(cfg)["sentry"]
    h = c.extrusion_2020.width_mm / 2
    top = z.mid_rail_center_z + h - z.deck_top_z
    depth = -top - cfg.frame.deck_plate.thickness_mm
    spacer = cut(cylinder(12, depth), cylinder(c.fasteners["m5"].clearance_hole_mm, depth))
    for i, (x, y) in enumerate(supports(cfg) + stiffener_points(cfg)):
        solids[f"spacer_{i}"] = at(spacer, x, y, top)
    fastener = c.fasteners["m5"]
    washer_t = cfg.frame.deck_plate.stiffener_washer_mm
    washer = cut(
        cylinder(2 * fastener.nominal_diameter_mm, washer_t),
        cylinder(fastener.clearance_hole_mm, washer_t),
    )
    screw = join(
        cylinder(fastener.head_diameter_mm, fastener.head_height_mm),
        at(cylinder(fastener.nominal_diameter_mm, 12), z=-12),
    )
    for i, (x, y) in enumerate(stiffener_points(cfg)):
        solids[f"stiffener_bolt_{i}"] = at(screw, x, y, washer_t)
        solids[f"stiffener_washer_{i}"] = at(washer, x, y)
    for i, (x, y) in enumerate(fans(cfg)):
        solids[f"fan_{i}"] = at(
            cots.fan_120(c), x, y, z.fan_top_z - c.cooling_fan_120.thickness_mm - z.deck_top_z
        )
    for i, mount in enumerate(layout["nema17_corner_mount"]):
        solids[f"motor_{i}"] = mount.apply(at(cots.nema17(c), m.motion.motor_spindle_x_mm))
        solids[f"drive_{i}"] = mount.apply(at(cots.drive_pulley(cfg), m.motion.motor_spindle_x_mm))
    idlers = cots.IdlerStack(cfg).bodies()
    for i, mount in enumerate(layout["idler_corner_mount"]):
        for label, body in idlers.items():
            solids[f"idler_{i}_{label}"] = mount.apply(at(body, m.motion.motor_spindle_x_mm))
    rail = c.linear_rail_mgn12h
    bridge = c.y_bridge
    upper = z.upper_gantry_rail_z - z.deck_top_z
    support = cut(
        cylinder(bridge.spacer_diameter_mm, bridge.spacer_mm),
        cylinder(c.fasteners["m5"].clearance_hole_mm, bridge.spacer_mm),
    ).rotate(b.Axis.Y, 90)
    for i, x in enumerate((m.rails_mm.left, m.rails_mm.right)):
        solids[f"Y guide {i}"] = at(
            plate(rail.rail_width_mm, bridge.guide_length_mm, rail.rail_height_mm),
            x,
            -(m.rails_mm.front + m.rails_mm.back) / 2,
            upper + h,
        )
        for key in ("nema17_corner_mount", "idler_corner_mount"):
            saddle = layout[key][i]
            for j, dy in enumerate((-20, 20)):
                solids[f"{saddle.name}_pillar_{j}"] = saddle.apply(
                    at(support, -bridge.spacer_mm, dy, upper - saddle.offset[2])
                )
    solids["controller"] = at(
        cots.control_box(c),
        m.rails_mm.right + h + box_thickness(cfg),
        -m.motion.controller_y_mm,
        (z.lower_rail_center_z + z.mid_rail_center_z) / 2 - z.deck_top_z,
    )
    return solids
