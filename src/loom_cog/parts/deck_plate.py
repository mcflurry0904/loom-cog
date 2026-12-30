"""Perforated one-piece sheet. Derive the solid and DXF from the same planar loops."""

from math import cos, radians, sin

import build123d as b

from loom_cog import cots
from loom_cog.model import Hole, PartArtifact, Wall
from loom_cog.primitives import XY, Tools, at, plate, slot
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


def vent_dimensions(cfg: Specs, process: str = DEFAULT_SHEET) -> XY:
    """A single symmetric inset about the smallest body in the fixed datum."""
    v, f = cfg.vise, cfg.features
    p = cfg.processes[process]
    reserve = f.acrylic_web_mm + p.clearance_loose_mm
    inset = max(
        f.vent_inset_mm,
        max(v.ear_mm, v.top_ear_mm) + p.clearance_loose_mm,
        v.x_key_length_mm / 2 - v.x_key_offset_mm + p.clearance_normal_mm + reserve,
    )
    return v.min_width_mm - 2 * inset, v.min_height_mm - 2 * inset


def vent_window(
    cfg: Specs, station: Slot, thickness: float, process: str = DEFAULT_SHEET
) -> b.Solid:
    """Local to the station. Never size a permanent cut from its current phone."""
    v = cfg.vise
    vent = plate(*vent_dimensions(cfg, process), thickness, cfg.features.vent_radius_mm)
    local = at(vent, v.left + v.min_width_mm / 2, v.bottom + v.min_height_mm / 2)
    return local.rotate(b.Axis.Z, -station.yaw_deg) if station.yaw_deg else local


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

    def aperture(shape: b.Solid) -> None:
        loops.append(_outline(shape))

    v = cfg.vise
    bolt = c.fasteners["m4"]
    hw = c.vise_hardware
    nut_width = hw.neck_width_mm + 2 * p.clearance_normal_mm
    key_width = v.key_width_mm + 2 * p.clearance_normal_mm
    if not nut_width < min(hw.neck_width_mm * 2**0.5, hw.foot_width_mm) or hw.neck_height_mm > t:
        raise ValueError("T nut is not captured by deck")
    # The full width range shifts the port +/-3.5 about this slot centre.
    usb_x = v.left + (v.max_width_mm + v.min_width_mm) / 4

    def track(x: float, y: float, length: float, width: float, label: str, right: bool) -> None:
        w, h = (length, width) if right else (width, length)
        aperture(at(plate(w, h, t, f.fillet_mm), x, y))
        holes.append(Hole(label, (x, y, -t / 2), "Z", bolt.nominal_diameter_mm, t, width, True))

    for station in cfg.frame.phone_slots.layout:
        phone = cfg.phone_for(station)
        usb = phone.usb_port_keepout
        elbow = cots.phone_keepouts(phone, f.pad_lift_mm)["usb_c"]
        port = slot(f.charge_width_mm, f.charge_span_mm - f.charge_width_mm, t)
        aperture(at(vent_window(cfg, station, t, process), *station.xy))
        for i, point in enumerate(mount_points(cfg)):
            x, y = slot_xy(station, point)
            aperture(at(tool.bore("m4", t), x, y))
            holes.append(
                Hole(
                    f"{station.slot_id} base {i}",
                    (x, y, -t / 2),
                    "Z",
                    bolt.nominal_diameter_mm,
                    t,
                    tool.diameter("m4"),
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
                v.bottom - f.charge_offset_mm,
            ),
        )
        aperture(at(port, x, y))
        px, py, pz = offsets(cfg, phone)["phone"]
        keepouts[station.slot_id + " USB-C"] = at(elbow, *slot_xy(station, (px, py)), pz)
    for x, y in stiffener_points(cfg):
        aperture(at(tool.bore("m5", t), x, y))
        holes.append(
            Hole(
                "stiffener M5",
                (x, y, -t / 2),
                "Z",
                c.fasteners["m5"].nominal_diameter_mm,
                t,
                tool.diameter("m5"),
            )
        )
    for x, y in supports(cfg):
        aperture(at(tool.adjust("m5", t, 90, f.edge_slot_travel_mm), x, y))
        holes.append(
            Hole(
                "2020 M5",
                (x, y, -t / 2),
                "Z",
                c.fasteners["m5"].nominal_diameter_mm,
                t,
                tool.diameter("m5", slotted=True),
                True,
            )
        )

    face = b.Face(outer, loops)
    solid = b.Solid.extrude(face, (0, 0, -t))
    vent_w, vent_h = vent_dimensions(cfg, process)
    return PartArtifact(
        "deck_plate",
        "八槽磨砂通风定位底板",
        solid,
        process,
        "frame",
        (Wall("margin", (cx, cy + l / 2 - p.structural_wall_mm, -t / 2), "Z"),),
        tuple(holes),
        (
            (
                f"8 windows {vent_w:g} x {vent_h:g} R{f.vent_radius_mm:g} / 8 drops "
                f"{f.charge_span_mm:g} x {f.charge_width_mm:g}"
            ),
            "16 fixed M4 / 16 locks + 32 keys / 8 USB / 6+4 M5",
            f"Sheet {t:g}   /   cut DXF at 1:1",
        ),
        {"M5x12 + 平垫 + 2020 M5 T 母": len(supports(cfg)) + len(stiffener_points(cfg))},
        keepouts,
        min_ligament_mm=f.acrylic_web_mm,
        # Per station: base pair, two groups of (lock + two keys), vent, USB.
        expected_inner_wires=10 * len(cfg.frame.phone_slots.layout)
        + len(supports(cfg))
        + len(stiffener_points(cfg)),
    )
