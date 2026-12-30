"""Centreline references in the deck CAD frame, shared by OCCT and the v2 exporter."""

from dataclasses import dataclass
from math import dist

import build123d as b

from loom_cog.parts.phone_vise import offsets
from loom_cog.parts.sentry_boom_kit import datums
from loom_cog.parts.wiring_kit import clip_position, nose, rack_position
from loom_cog.parts.z_head_carriage import Head, cable_exit
from loom_cog.primitives import Point, at, cut, cylinder, plate
from loom_cog.specs import Specs

from .layout import Layout, guide_height


@dataclass(frozen=True)
class Route:
    label: str
    points: list[Point]
    width: float
    thickness: float
    # Coefficients of machine X and Y in the projected X/Z coordinates.
    motion: tuple[tuple[float, float], ...] = ()
    # Index of the first tangent, radius, outward direction on X or Y.
    folds: tuple[tuple[int, float, int], ...] = ()

    @property
    def strip_spans(self) -> list[tuple[int, int]]:
        """Independent steel leaves, each between two flexible jacket breakouts."""
        return [(i - 1, i + 2) for i, _, _ in self.folds]

    def envelope(self, skip: int = 0) -> b.Solid:
        # Unite adjacent rectangular gauges into a single continuous jacket.
        from loom_cog.primitives import join

        taps = list(self.solids().values())[skip:]
        return join(*taps)

    @property
    def length(self) -> float:
        from math import pi

        return sum(dist(a, b) for a, b in zip(self.points, self.points[1:])) + sum(
            (pi - 2) * radius for _, radius, _ in self.folds
        )

    def solids(self) -> dict[str, b.Solid]:
        """Rectangular clearance gauges, with analytic semicircular returns."""
        pieces = {}
        turns = {index: (radius, side) for index, radius, side in self.folds}
        w, t = self.width, self.thickness
        for i, (p, q) in enumerate(zip(self.points, self.points[1:])):
            x, y, z = ((a + b) / 2 for a, b in zip(p, q, strict=True))
            dx, dy, dz = (abs(a - b) for a, b in zip(p, q, strict=True))
            if sum(d > 0 for d in (dx, dy, dz)) != 1:
                raise ValueError(f"{self.label} non-axial segment {i}")
            if i in turns:
                radius, side = turns[i]
                outer = radius + t / 2
                half = cut(
                    cylinder(2 * outer, w),
                    cylinder(2 * radius - t, w),
                    at(plate(2 * outer, 2 * outer, w), outer),
                )
                gauge = at(half.rotate(b.Axis.X, 90), y=w / 2)
                if side > 0:
                    gauge = gauge.rotate(b.Axis.Z, -90)
                gauge = at(gauge, x, y, z)
            else:
                # Only the flexible jacket turns or twists at a breakout.
                if dz and any(start <= i < end for start, end in self.strip_spans):
                    raise ValueError("steel strip cannot follow a vertical drop")
                along_x = bool(self.folds and i >= self.folds[-1][0] - 2)
                a, b0 = (w, t) if dy or (dz and along_x) else (t, w)
                height = dz or t
                gauge = at(plate(dx or a, dy or b0, height), x, y, z - height / 2)
            pieces[f"{self.label}_{i:02d}"] = gauge
        return pieces


def flat(cfg: Specs, process: str, x: float, travel: float) -> Route:
    """Two constant-length returns. Positive travel here is toward the operator."""
    wire = cfg.cots.harness
    r = wire.fold_radius_mm
    h = Head(cfg, process)
    _, back, level = cable_exit(h)
    y = back - travel
    high = guide_height(cfg) + level
    low = high - 2 * r
    clip = clip_position(cfg, process, -travel)
    throat = clip[0] - 2.75 * cfg.features.lug_mm
    lock = nose(cfg)
    side = lock[0] + 8
    a = x / 2 - 8.5
    b = back + 16 - travel / 2
    out = 38.0
    turn = out - r
    points: list[Point] = [
        (x, y, high),
        (a, y, high),
        (a, y, low),
        (throat, y, low),
        (throat, y, clip[2] - 2 * r - 2.5 * cfg.features.lug_mm),
        (throat, y, out),
        (side, y, out),
        (side, y, turn),
        (side, b, turn),
        (side, b, turn - 2 * r),
        (side, lock[1], turn - 2 * r),
        (side, lock[1], lock[2] + wire.thickness_mm / 2),
        (
            lock[0] - cfg.features.rack_web_mm / 2 - cfg.features.tie_width_mm / 2,
            lock[1],
            lock[2] + wire.thickness_mm / 2,
        ),
    ]
    return Route(
        "umbilical_flat",
        points,
        wire.width_mm,
        wire.thickness_mm,
        ((1, 1), (0.5, 1), (0.5, 1), *((0, 1),) * 5, (0, 0.5), (0, 0.5), (0, 0), (0, 0), (0, 0)),
        ((1, r, -1), (8, r, 1)),
    )


def stationary(cfg: Specs, placements: Layout) -> list[Route]:
    wire = cfg.cots.harness
    f = cfg.features
    routes = []
    rx, ry, rz = rack_position(cfg)
    electronics = cfg.cots.electronics
    terminal = (
        rz + f.heavy_plate_mm + electronics.standoff_mm + f.clamp_floor_mm + electronics.spark_mm[2]
    )
    left, right = rx - f.rack_width_mm / 2, rx + f.rack_width_mm / 2
    for i, station in enumerate(cfg.frame.phone_slots.layout):
        phone = cfg.phone_for(station)
        usb = phone.usb_port_keepout
        x = station.xy[0] + offsets(cfg, phone)["phone"][0] + usb.offset_from_center_x_mm
        bottom = station.xy[1] + cfg.vise.bottom
        y = bottom - f.charge_offset_mm
        port = f.pad_lift_mm + phone.body.thickness_mm / 2
        tail = port - usb.plug_thickness_mm / 2 - usb.plug_and_bend_length_mm + usb.elbow_reach_mm
        col = i % 4
        dest = rx + 14 + col * 15
        pts: list[Point] = [(x, bottom, port), (x, y, port), (x, y, 0), (x, y, tail)]
        if i < 4:
            lane = -285 + col * 5
            pts.extend(
                [
                    (x, y, -36),
                    (x, lane, -36),
                    (dest, lane, -36),
                    (dest, lane, -17),
                    (dest, ry - 13, -17),
                    (dest, ry - 13, terminal),
                ]
            )
        else:
            # Stay inboard of the front-right ledge angle on the way to the PCB.
            dest = rx + 55 - col * 14
            lane = -422 + col * 5
            pts.extend(
                [
                    (x, y, -24),
                    (x, lane, -24),
                    (dest, lane, -24),
                    (dest, ry - 39, -24),
                    (dest, ry - 39, terminal),
                ]
            )
        routes.append(
            Route(station.slot_id + "_charge", pts, usb.cable_diameter_mm, usb.cable_diameter_mm)
        )
    d = wire.lead_diameter_mm
    m = cfg.frame.machine
    rail = m.rails_mm
    rail_z = m.levels_z_mm.lower_rail_center_z - m.levels_z_mm.deck_top_z
    for i, mount in enumerate(placements["nema17_corner_mount"]):
        sign = 2 * i - 1
        x, y, z = mount.offset
        sx = x + sign * (m.motion.motor_spindle_x_mm + cfg.cots.stepper_nema17.body_width_mm / 2)
        tx = (rail.left if i == 0 else rail.right) + sign * 7
        lead = sx + sign * 12
        path = [(sx, y, z - 30), (lead, y, z - 30), (lead, y, rail_z), (tx, y, rail_z)]
        if i == 0:
            path.extend(
                [
                    (tx, -430, rail_z),
                    (-66, -430, rail_z),
                    (-66, -466, rail_z),
                    (-34, -466, rail_z),
                    (-34, -457, rail_z),
                    (left - 15, -457, rail_z),
                    (left - 15, -466, rail_z),
                    (left - 15, -466, -55),
                    (left - 15, -344, -55),
                    (left, -344, -55),
                ]
            )
        else:
            path.extend(
                [
                    (tx, -285, rail_z),
                    (468, -285, rail_z),
                    (468, -285, -55),
                    (430, -285, -55),
                    (430, -352, -55),
                    (right, -352, -55),
                ]
            )
        routes.append(Route(f"motor_cable_{i}", path, d, d))
    mast, corner, stage = datums(cfg)
    x, back, _ = mast
    _, y, z = stage
    cam = cfg.cots.sentry_camera_4k
    top = corner[2] + 7
    rear = back + 7
    outer = back + 24
    link = z - cam.body_height_mm / 2
    path = [
        (x + cam.body_width_mm / 2, y, link),
        (x + 36, y, link),
        (x + 36, y, top + 12),
        (x, y, top + 12),
        (x, y, top),
        (x, outer, top),
        (x, outer, corner[2] - 28),
        (x, rear, corner[2] - 28),
        (x, rear, mast[2] + 130),
        (x, outer, mast[2] + 130),
        (x, outer, rail_z),
        (x, rear, rail_z),
        (426, rear, rail_z),
        (426, 102, rail_z),
        (469, 102, rail_z),
        (469, 54, rail_z),
        (469, 54, rail_z + 15),
        (rail.right, 54, rail_z + 15),
        (rail.right, 54, rail_z + 7),
        (rail.right, -298, rail_z + 7),
        (rail.right, -298, -49),
        (430, -298, -49),
        (430, -320, -49),
        (right, -320, -49),
    ]
    routes.append(Route("sentry_cable", path, d, d))
    return routes
