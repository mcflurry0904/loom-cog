"""Mounting transforms shared by physical verification, quantities and GLB instances.

Static coordinates are relative to the deck surface. A slot is centred on the largest
phone footprint, on the deck. The moving head is expressed at X-guide height on the stylus axis.
"""

from dataclasses import dataclass

import build123d as b

from loom_cog.parts.gantry_and_enclosure_kit import drive_levels
from loom_cog.parts.phone_vise import offsets
from loom_cog.parts.sentry_boom_kit import datums
from loom_cog.parts.wiring_kit import clip_position, rack_position
from loom_cog.primitives import Point, at
from loom_cog.specs import DEFAULT_PRINT, Specs

ZERO: Point = (0, 0, 0)


@dataclass(frozen=True)
class Mount:
    name: str
    offset: Point = ZERO
    yaw: float = 0
    slot: str | None = None

    def apply(self, solid: b.Solid) -> b.Solid:
        if self.yaw:
            solid = solid.rotate(b.Axis.Z, self.yaw)
        return at(solid, *self.offset)


Layout = dict[str, list[Mount]]


def stations(cfg: Specs) -> dict[str, Mount]:
    return {
        s.slot_id: Mount(s.slot_id, (*s.xy, 0), -s.yaw_deg) for s in cfg.frame.phone_slots.layout
    }


def guide_height(cfg: Specs) -> float:
    z = cfg.frame.machine.levels_z_mm
    return z.cross_beam_z - z.deck_top_z


def layout(cfg: Specs, process: str = DEFAULT_PRINT) -> Layout:
    m = cfg.frame.machine
    z = m.levels_z_mm
    r = m.rails_mm
    c = cfg.cots
    half = c.extrusion_2020.width_mm / 2
    upper = z.upper_gantry_rail_z - z.deck_top_z
    low, high = drive_levels(cfg)
    base, corner, stage = datums(cfg)
    t = cfg.features.heavy_plate_mm
    mounts: Layout = {}

    def add(key: str, offset: Point = ZERO, yaw: float = 0, slot: str | None = None) -> None:
        group = mounts.setdefault(key, [])
        group.append(Mount(f"{key}_{slot or len(group) + 1}", offset, yaw, slot))

    add("deck_plate")
    for station in cfg.frame.phone_slots.layout:
        for name, point in offsets(cfg, cfg.phone_for(station)).items():
            if name != "phone":
                add(name, point, slot=station.slot_id)
    for key in ("z_carriage_plate", "solenoid_mount", "hand_cam_bracket", "umbilical_anchor"):
        add(key)
    add("mast_base_gusset", base)
    for dx in (-half - t, half):
        add("boom_corner_brace", (corner[0] + dx, *corner[1:]))
    add("sentry_cam_mount", stage)
    for side, x, angle in ((-1, r.left, 180.0), (1, r.right, 0.0)):
        outside = x + side * (half + c.y_bridge.spacer_mm)
        add(
            "nema17_corner_mount",
            (
                outside,
                -r.back - m.motion.rear_station_from_post_mm,
                upper + (low if side < 0 else high),
            ),
            angle,
        )
        add(
            "idler_corner_mount",
            (outside, -r.front + m.motion.front_station_from_post_mm, upper + low),
            angle,
        )
    add("open_electronics_mount", rack_position(cfg))
    add("y_rail_harness_clip", clip_position(cfg, process, m.work_area_mm.center[1]))
    return mounts
