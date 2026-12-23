"""Perforated one-piece sheet. Derive the solid and DXF from the same planar loops."""

from math import cos, radians, sin

import build123d as b

from loom_cog import cots
from loom_cog.model import Hole, PartArtifact, Wall
from loom_cog.primitives import XY, Tools, at, plate
from loom_cog.specs import DEFAULT_SHEET, Slot, Specs

from .phone_vise import guide_points, lock_point, mount_points, offsets


def slot_xy(slot: Slot, point: XY) -> XY:
    angle = radians(-slot.yaw_deg)
    x, y = point
    x0, y0 = slot.xy
    return x0 + x * cos(angle) - y * sin(angle), y0 + x * sin(angle) + y * cos(angle)


def _outline(s: b.Solid) -> b.Wire:
    return s.faces().sort_by(b.Axis.Z)[0].outer_wire()


def supports(cfg: Specs) -> list[XY]:
    area = cfg.frame.machine.work_area_mm
    width = cfg.cots.extrusion_2020.width_mm
    return [
        (x, y)
        for x in (area.x_min - width, area.x_max + width)
        for y in (-area.y_min + width, area.center[1], -area.y_max - width)
    ]


def stiffener_points(cfg: Specs) -> list[XY]:
    d = cfg.frame.deck_plate
    return [(x, -d.stiffener_y_mm) for x in d.stiffener_x_mm]


def deck_plate(cfg: Specs, process: str = DEFAULT_SHEET) -> PartArtifact:
    d = cfg.frame.deck_plate
    c = cfg.cots
    f = cfg.features
    p = cfg.processes[process]
    tool = Tools(cfg, p)
    t = p.sheet_thickness_mm
    if t is None:
        raise ValueError("deck requires a sheet process")
    w, l = d.width_x_mm, d.depth_y_mm
    area = cfg.frame.machine.work_area_mm
    cx, cy = area.center
    outer = _outline(at(plate(w, l, t, 2 * f.fillet_mm), cx, cy))
    loops = []
    holes = []
    keepouts = {}
    reserved: list[tuple[float, float, float, float]] = []

    def aperture(shape: b.Solid) -> None:
        bb = shape.bounding_box()
        box = (bb.min.X, bb.min.Y, bb.max.X, bb.max.Y)
        if max(abs(box[0] - cx), abs(box[2] - cx)) + p.min_wall_mm > w / 2 or (
            max(abs(box[1] - cy), abs(box[3] - cy)) + p.min_wall_mm > l / 2
        ):
            raise ValueError("deck aperture too near edge")
        if not free(*box):
            raise ValueError(f"insufficient ligament at {box}")
        reserved.append(box)
        loops.append(_outline(shape))

    def free(x0: float, y0: float, x1: float, y1: float) -> bool:
        return all(
            max(a - x1, b0 - y1, x0 - e, y0 - g) >= p.min_wall_mm for a, b0, e, g in reserved
        )

    v = cfg.vise
    bolt = c.fasteners["m4"]
    hw = c.vise_hardware
    nut_width = hw.neck_width_mm + 2 * p.clearance_normal_mm
    key_width = v.key_width_mm + 2 * p.clearance_normal_mm
    if not nut_width < min(hw.neck_width_mm * 2**0.5, hw.foot_width_mm) or hw.neck_height_mm > t:
        raise ValueError("T nut is not captured by deck")
    spare = f.fillet_mm + p.clearance_loose_mm
    # Fixed USB cut covers the whole 7 mm shift of the phone centre.
    usb_span = (v.max_width_mm - v.min_width_mm) / 2
    usb_x = v.left + (v.max_width_mm + v.min_width_mm) / 4

    def track(x: float, y: float, length: float, width: float, label: str, right: bool) -> None:
        w, h = (length, width) if right else (width, length)
        aperture(at(plate(w, h, t, f.fillet_mm), x, y))
        holes.append(Hole(label, (x, y, -t / 2), "Z", bolt.nominal_diameter_mm, t))

    for station in cfg.frame.phone_slots.layout:
        phone = cfg.phone_for(station)
        usb = phone.usb_port_keepout
        elbow = cots.phone_keepouts(phone, f.pad_lift_mm)["usb_c"]
        port = plate(
            usb.plug_width_mm + usb_span + 2 * spare,
            usb.plug_thickness_mm + 2 * spare,
            t,
            f.fillet_mm,
        )
        for i, point in enumerate(mount_points(cfg)):
            x, y = slot_xy(station, point)
            aperture(at(tool.bore("m4", t), x, y))
            holes.append(
                Hole(
                    f"{station.slot_id} base {i}", (x, y, -t / 2), "Z", bolt.nominal_diameter_mm, t
                )
            )
        for right in (True, False):
            if right:
                travel = v.open_x_mm - v.min_width_mm
                origin = (v.left + v.min_width_mm + travel / 2, v.bottom)
                length = v.x_key_length_mm
                label = station.slot_id + " X"
            else:
                travel = v.open_y_mm - v.min_height_mm
                origin = (v.left + v.top_offset_mm, v.bottom + v.min_height_mm + travel / 2)
                length = v.y_key_length_mm
                label = station.slot_id + " Y"
            x, y = slot_xy(station, origin)
            dx, dy = lock_point(cfg, right)
            track(
                x + dx,
                y + dy,
                travel + nut_width + 2 * f.fillet_mm,
                nut_width,
                label + " lock",
                right,
            )
            for i, (dx, dy) in enumerate(guide_points(cfg, right)):
                # Extra travel only at the closing end for pad preload.
                # The outer end of each key hits the specified full-open stop.
                play = p.clearance_normal_mm
                track(
                    x + dx - (play / 2 if right else 0),
                    y + dy - (0 if right else play / 2),
                    travel + length + play,
                    key_width,
                    f"{label} key {i}",
                    right,
                )
        x, y = slot_xy(
            station,
            (
                usb_x + usb.offset_from_center_x_mm,
                v.bottom - usb.elbow_reach_mm + usb.plug_thickness_mm / 2,
            ),
        )
        aperture(at(port, x, y))
        px, py, pz = offsets(cfg, phone)["phone"]
        keepouts[station.slot_id + " USB-C"] = at(elbow, *slot_xy(station, (px, py)), pz)
    for x, y in stiffener_points(cfg):
        aperture(at(tool.bore("m5", t), x, y))
        holes.append(
            Hole("stiffener M5", (x, y, -t / 2), "Z", c.fasteners["m5"].nominal_diameter_mm, t)
        )
    for x, y in supports(cfg):
        aperture(at(tool.adjust("m5", t, 90), x, y))
        holes.append(Hole("2020 M5", (x, y, -t / 2), "Z", c.fasteners["m5"].nominal_diameter_mm, t))

    diameter = d.vent_hole_diameter_mm
    r = diameter / 2
    pitch = d.vent_grid_pitch_mm
    if diameter < p.min_feature_mm or pitch - diameter < p.min_wall_mm:
        raise ValueError("vent size or ligament outside process limits")
    count = 0
    nx = int((area.x_max - area.x_min) / pitch)
    ny = int((area.y_max - area.y_min) / pitch)
    for i in range(nx):
        for j in range(ny):
            x, y = cx + (i - (nx - 1) / 2) * pitch, cy + (j - (ny - 1) / 2) * pitch
            if free(x - r, y - r, x + r, y + r):
                loops.append(b.Wire.make_circle(r, b.Plane((x, y, 0))))
                count += 1
    if not count:
        raise ValueError("missing vents")
    face = b.Face(outer, loops)
    solid = b.Solid.extrude(face, (0, 0, -t))
    return PartArtifact(
        "deck_plate",
        "八槽通风定位底板",
        solid,
        process,
        "frame",
        (Wall("margin", (cx, cy + l / 2 - p.structural_wall_mm, -t / 2), "Z"),),
        tuple(holes),
        (
            f"{count} x DIA {diameter:g} vents   /   grid {pitch:g}",
            "16 fixed M4 / 16 locks + 32 keys / 8 USB / 6+4 M5",
            f"Sheet {t:g}   /   cut DXF at 1:1",
        ),
        {"M5x12 + 平垫 + 2020 M5 T 母": len(supports(cfg)) + len(stiffener_points(cfg))},
        keepouts,
    )
