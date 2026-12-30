"""Stationary stock and cut lengths in the deck frame (millimetres)."""

from dataclasses import dataclass
from typing import Literal

import build123d as b

from loom_cog import cots
from loom_cog.parts.deck_plate import stiffener_points, supports
from loom_cog.parts.sentry_boom_kit import datums, optics
from loom_cog.parts.wiring_kit import devices
from loom_cog.primitives import Point, at, cut, cylinder, join, plate
from loom_cog.specs import Specs

from .layout import Layout, guide_height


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


def corner_joints() -> list[tuple[str, str, str, int, int]]:
    """Inside corner envelopes. Signs point from the two rails into free space."""
    return [
        (f"angle_{side}_{i}_{j}", f"{side}_{i}", f"{end}_{j}", 1 - 2 * i, 1 - 2 * j)
        for side, end in (("lower", "bottom"), ("ledge", "cross"))
        for i in (0, 1)
        for j in (0, 1)
    ]


def static_stock(cfg: Specs, layout: Layout) -> dict[str, b.Solid]:
    m = cfg.frame.machine
    c = cfg.cots
    z = m.levels_z_mm
    solids = {beam.name: beam.shape(cfg) for beam in beams(cfg)}
    # Reserve one full profile-width cube for each metal angle and its fasteners.
    side = c.extrusion_2020.width_mm
    block = plate(side, side, side)
    for label, side_rail, end, sx, sy in corner_joints():
        x = solids[side_rail].bounding_box().center().X + sx * side
        box = solids[end].bounding_box()
        solids[label] = at(block, x, box.center().Y + sy * side, box.min.Z)
    foot = c.frame_foot
    pad = plate(foot.width_mm, foot.width_mm, foot.installed_height_mm)
    for ix, x in enumerate((m.rails_mm.left, m.rails_mm.right)):
        for iy, y in enumerate((-m.rails_mm.back, -m.rails_mm.front)):
            solids[f"foot_{ix}_{iy}"] = at(pad, x, y, -z.deck_top_z)
    solids["sentry"] = optics(cfg)["sentry"]
    h = c.extrusion_2020.width_mm / 2
    top = z.mid_rail_center_z + h - z.deck_top_z
    depth = -top - cfg.frame.deck_plate.thickness_mm
    # A square strip of firm self-adhesive rubber sits on the innermost
    # flange of each cross rail. Keep it within the actual deck overlap.
    cx, cy = m.work_area_mm.center
    half_sheet = cfg.frame.deck_plate.depth_y_mm / 2
    length = solids["stiffener"].bounding_box().size.X
    flange = h - c.extrusion_2020.slot_width_mm / 2
    for i, sign in enumerate((-1, 1)):
        rail_y = solids[f"cross_{i}"].bounding_box().center().Y
        overlap = min(flange, half_sheet - abs(rail_y - cy) + h)
        if depth > overlap:
            raise ValueError("deck support strip exceeds cross rail overlap")
        y = rail_y - sign * (h - overlap / 2)
        solids[f"cross_pad_{i}"] = at(plate(length, depth, depth), cx, y, top)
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
    for label, points in (("stiffener", stiffener_points(cfg)), ("edge", supports(cfg))):
        for i, (x, y) in enumerate(points):
            solids[f"{label}_bolt_{i}"] = at(screw, x, y, washer_t)
            solids[f"{label}_washer_{i}"] = at(washer, x, y)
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
            plate(rail.rail_width_mm, rail.guide_length_mm, rail.rail_height_mm),
            x,
            -m.rails_mm.back + h / 2 - rail.guide_length_mm / 2,
            upper + h,
        )
        for key in ("nema17_corner_mount", "idler_corner_mount"):
            saddle = layout[key][i]
            for j, dy in enumerate((-20, 20)):
                solids[f"{saddle.name}_pillar_{j}"] = saddle.apply(
                    at(support, -bridge.spacer_mm, dy, upper - saddle.offset[2])
                )
    rack = layout["open_electronics_mount"][0]
    solids.update({name: rack.apply(obj) for name, obj in devices(cfg).items()})
    return solids
