"""Three printable bodies. Local X datums are the two padded edges and top centre.

The X wheel stays on the fixed post. Its screw pulls a travelling steel nut.
Two headed pins stop the jaw before the nut can disengage. The deck itself
acts as the anti-rotation pocket for three base fasteners and the Y lock.
"""

from math import cos, pi, sin, sqrt

import build123d as b

from loom_cog import cots
from loom_cog.model import Hole, PartArtifact, Wall
from loom_cog.primitives import XY, Point, at, cut, cylinder, join, plate, prism, slot
from loom_cog.specs import DEFAULT_PRINT, PhoneSpec, Specs

from .fixtures import Drill, turn

BASE, JAW_X, JAW_Y = "phone_vise_base", "phone_vise_jaw_x", "phone_vise_jaw_y"


def offsets(cfg: Specs, phone: PhoneSpec, *, opened: bool = False) -> dict[str, Point]:
    v = cfg.vise
    v.check_size(phone)
    w, h = phone.body.width_mm, phone.body.height_mm
    return {
        BASE: (-w / 2, v.bottom, 0),
        JAW_X: ((v.open_x_mm if opened else w) - w / 2, v.bottom, 0),
        JAW_Y: (0, v.bottom + (v.open_y_mm if opened else h), 0),
        "phone": (0, v.bottom + h / 2, cfg.features.pad_lift_mm),
    }


def mount_points(cfg: Specs) -> list[XY]:
    v = cfg.vise
    return [(-v.left_rail_mm / 2, y) for y in (4, 44)] + [(14, -v.drive_from_edge_mm)]


def _hex(across: float, height: float) -> b.Solid:
    r = across / sqrt(3)
    return prism([(r * cos(i * pi / 3), r * sin(i * pi / 3)) for i in range(6)], height)


def _lock(cfg: Specs, x: float, y: float, *, top: bool) -> dict[str, b.Solid]:
    """The nut enters from below. Hex flats run parallel to travel."""
    hw = cfg.cots.vise_hardware
    bolt = cfg.cots.fasteners["m4"]
    t = cfg.frame.deck_plate.thickness_mm
    level = cfg.vise.y_floor_mm if top else cfg.vise.web_mm
    length = hw.lock_length_mm if top else hw.mount_length_mm
    diameter = hw.lock_diameter_mm if top else hw.knob_diameter_mm
    wheel = join(
        cylinder(diameter, hw.knob_depth_mm),
        at(cylinder(bolt.nominal_diameter_mm, length), z=-length),
    )
    flange = hw.flange_thickness_mm
    nut = join(
        cylinder(hw.flange_diameter_mm, flange),
        at(_hex(bolt.nut_across_flats_mm, hw.hex_height_mm), z=flange),
    )
    nut = cut(nut, cylinder(bolt.nominal_diameter_mm, flange + hw.hex_height_mm))
    if top:
        nut = nut.rotate(b.Axis.Z, 90)
    return {"knob": at(wheel, x, y, level), "nut": at(nut, x, y, -t - flange)}


def _drive(cfg: Specs, process: str, d: Drill, right: bool) -> dict[str, b.Solid]:
    v, hw, bolt = cfg.vise, cfg.cots.vise_hardware, cfg.cots.fasteners["m4"]
    p = cfg.processes[process]
    x0 = -v.shoe_width_mm / 2 if right else v.post_x_mm
    width = v.shoe_width_mm if right else v.post_mm
    y, z = -v.drive_from_edge_mm, v.ceiling_mm / 2
    parts = {}
    d.add("lead M4", (x0 + width / 2, y, z), "X", "m4", width)
    for sign in (-1, 1):
        py = y + sign * v.guide_spacing_mm / 2
        dia = hw.pin_diameter_mm
        play = p.clearance_normal_mm if right else p.clearance_tight_mm
        d.bores.append(at(turn(cylinder(dia + play, width), "X"), x0, py, z))
        d.holes.append(Hole(f"guide {sign}", (x0 + width / 2, py, z), "X", dia, width))
        if not right:
            end = v.open_x_mm + v.shoe_width_mm / 2
            rod = join(
                cylinder(hw.pin_cap_mm, hw.pin_head_mm),
                at(cylinder(dia, hw.pin_length_mm), z=-hw.pin_length_mm),
            )
            parts[f"pin_{sign}"] = at(turn(rod, "X"), end, py, z)
    if right:
        # Hand-finish this compact AF pocket. Flats horizontal in Z.
        af = bolt.nut_across_flats_mm
        depth = bolt.nut_thickness_mm + p.clearance_tight_mm
        seat = x0 + width - depth
        d.bores.append(at(turn(_hex(af + p.clearance_tight_mm / 2, depth), "X"), seat, y, z))
        nut = cut(
            _hex(af, bolt.nut_thickness_mm),
            cylinder(bolt.nominal_diameter_mm, bolt.nut_thickness_mm),
        )
        parts["travelling_nut"] = at(turn(nut, "X"), seat, y, z)
        if (
            v.open_x_mm + seat + bolt.nut_thickness_mm
            > v.post_x_mm - hw.washer_mm + hw.lead_length_mm - p.clearance_normal_mm
        ):
            raise ValueError("insufficient engagement at full release")
    else:
        start = x0 - hw.washer_mm
        shaft = join(
            cylinder(bolt.nominal_diameter_mm, hw.lead_length_mm),
            at(cylinder(hw.knob_diameter_mm, hw.knob_depth_mm), z=-hw.knob_depth_mm),
        )
        washer = cut(
            cylinder(2 * bolt.nominal_diameter_mm, hw.washer_mm),
            cylinder(bolt.clearance_hole_mm, hw.washer_mm),
        )
        parts["lead_knob"] = at(turn(shaft, "X"), start, y, z)
        parts["washer"] = at(turn(washer, "X"), start, y, z)
        # A push-on M4 retaining washer limits axial play while backing out,
        # so the wheel cannot walk into the elbow when opening the jaw.
        ring = cut(
            cylinder(hw.retainer_diameter_mm, hw.retainer_thickness_mm),
            cylinder(bolt.nominal_diameter_mm, hw.retainer_thickness_mm),
        )
        parts["retainer"] = at(turn(ring, "X"), x0 + width + p.clearance_normal_mm, y, z)
    return parts


def _rail(cfg: Specs, process: str, right: bool) -> PartArtifact:
    v, f, pad = cfg.vise, cfg.features, cfg.cots.silicone_pad
    d = Drill(cfg, process)
    side = 1 if right else -1
    rail = v.rail_mm if right else v.left_rail_mm
    web = v.web_mm
    t = pad.thickness_mm
    proud = pad.compression_allowance_mm
    lift = f.pad_lift_mm
    land = lift - proud
    zpad = (lift + v.ceiling_mm - v.pad_height_mm) / 2
    # All high material is outside the button window. Keep the centre open.
    material = [at(plate(rail, 126 + web, web), side * rail / 2, (126 - web) / 2)]
    pads = {}
    walls = [Wall("web", (side * rail / 2, 60, web / 2), "Z")]
    for i, y in enumerate((18.0, 120.0)):
        centre = side * (proud + rail) / 2
        material.append(at(plate(rail - proud, 3 * web, v.ceiling_mm), centre, y))
        pads[f"pad_side_{i}"] = at(plate(t, 2 * web, v.pad_height_mm), side * t / 2, y, zpad)
        walls.append(Wall(f"finger {i}", (centre, y, zpad + 1), "X"))
    # Keep the support polygon beyond the centre of even a 172 mm handset.
    # The upper pair only uses the outer rim clear of the camera island.
    for i, y in enumerate((18.0, 72.0, 112.0)):
        width = v.top_ear_mm if i == 2 else v.ear_mm
        x = -side * width / 2
        material.append(at(plate(width, v.ear_length_mm, land), x, y))
        pads[f"pad_back_{i}"] = at(
            plate(width - 2 * cfg.processes[process].min_feature_mm, v.ear_length_mm - 2 * t, t),
            x,
            y,
            lift - t,
        )
        walls.append(Wall(f"ear {i}", (x, y, web / 2), "Z"))
    inserts = _drive(cfg, process, d, right)
    if right:
        # Wide spine below the glass, extending to the second bearing ear.
        material.extend(
            [
                at(plate(v.ear_mm, 78, web), -v.ear_mm / 2, 39),
                at(
                    plate(v.shoe_width_mm, v.bridge_depth_mm - proud, v.ceiling_mm),
                    0,
                    -(v.bridge_depth_mm + proud) / 2,
                ),
            ]
        )
        walls.extend(
            [
                Wall("nut seat", (0, -v.drive_from_edge_mm, v.ceiling_mm - 1), "Z"),
                Wall(
                    "nut roof",
                    (v.shoe_width_mm / 2 - 1, -v.drive_from_edge_mm, v.ceiling_mm - 1),
                    "Z",
                    False,
                ),
            ]
        )
        hardware = {"M4 六角螺母（压板外侧装入）": 1}
        notes = (
            "X twin guides / M4 nut on outboard face",
            f"Opening {v.min_width_mm:g} .. {v.open_x_mm:g}",
            "Button window Y 24 .. 114 above deck web",
        )
    else:
        end = v.post_x_mm + v.post_mm
        material.extend(
            [
                at(
                    plate(v.left_rail_mm + end, v.bridge_web_mm, web),
                    (end - v.left_rail_mm) / 2,
                    -v.bridge_depth_mm + v.bridge_web_mm / 2,
                ),
                at(
                    plate(v.left_rail_mm + 22, v.bridge_depth_mm, web),
                    (22 - v.left_rail_mm) / 2,
                    -v.bridge_depth_mm / 2,
                ),
                at(
                    plate(v.post_mm, v.bridge_depth_mm - proud, v.ceiling_mm),
                    v.post_x_mm + v.post_mm / 2,
                    -(v.bridge_depth_mm + proud) / 2,
                ),
            ]
        )
        for i, x in enumerate((14, v.post_x_mm + v.post_mm / 2)):
            if not i:
                material.append(at(plate(3 * web, web, v.ceiling_mm), x, -proud - web / 2))
            pads[f"pad_stop_{i}"] = at(
                plate(v.post_mm - 2 * t, t, v.pad_height_mm), x, -t / 2, zpad
            )
        for i, (x, y) in enumerate(mount_points(cfg)):
            d.add(f"base M4 {i}", (x, y, web / 2), "Z", "m4", web)
            inserts.update({f"mount_{i}_{k}": s for k, s in _lock(cfg, x, y, top=False).items()})
        walls.extend(
            [
                Wall("bridge", (35, -v.bridge_depth_mm + v.bridge_web_mm / 2, web / 2), "Z"),
                Wall("bearing", (end - v.post_mm / 2, -v.drive_from_edge_mm, 1), "Z"),
            ]
        )
        hardware = {
            "M4 推入式防脱挡圈 Ø8×0.5": 1,
            "M4×35 全牙金属滚花手拧 Ø10×4 + Ø8×1 推力垫片": 1,
            "Ø3×35 带头光销（头 Ø5.5×1.5，固定端胶固）": 2,
            "M4×10 手拧 Ø10×4 + 反装法兰六角母": 3,
        }
        notes = (
            "3 x M4 / horizontal datum adjustment",
            f"Back lift {lift:g} / open centre",
            "USB-C elbow exits down through deck",
        )
    d.bores.extend(pads.values())
    return PartArtifact(
        JAW_X if right else BASE,
        "双导销横向手拧压板" if right else "手拧虎钳 L 形基准座",
        d.finish(join(*material)),
        process,
        "slot",
        tuple(walls),
        tuple(d.holes),
        notes,
        {**hardware, f"{t:g} mm 自粘硅胶垫（按槽裁）": len(pads)},
        inserts={**pads, **inserts},
    )


def _top(cfg: Specs, process: str) -> PartArtifact:
    v, f, pad = cfg.vise, cfg.features, cfg.cots.silicone_pad
    d = Drill(cfg, process)
    t = v.y_floor_mm
    proud = pad.compression_allowance_mm
    depth = v.y_sole_depth_mm
    base = at(plate(v.y_sole_width_mm, depth - proud, t, f.fillet_mm), 0, (depth + proud) / 2)
    # Two obround keys in parallel deck tracks resist yaw during locking.
    key = slot(v.y_key_mm, f.adjustment_mm, f.boss_height_mm, 90)
    keys = [
        at(key, x, v.y_lock_mm, -f.boss_height_mm)
        for x in (-v.y_key_pitch_mm / 2, v.y_key_pitch_mm / 2)
    ]
    stop = at(plate(5 * v.web_mm, v.web_mm, v.ceiling_mm), 0, proud + v.web_mm / 2)
    insert = at(
        plate(4 * v.web_mm, pad.thickness_mm, v.pad_height_mm),
        0,
        pad.thickness_mm / 2,
        (f.pad_lift_mm + v.ceiling_mm - v.pad_height_mm) / 2,
    )
    d.bores.append(insert)
    d.add("Y lock", (0, v.y_lock_mm, t / 2), "Z", "m4", t)
    return PartArtifact(
        JAW_Y,
        "双键导向顶部锁紧压块",
        d.finish(join(base, stop, *keys)),
        process,
        "slot",
        (
            Wall("floor", (6, v.y_lock_mm, t / 2), "Z"),
            Wall("top stop", (0, v.web_mm / 2, v.ceiling_mm - 1.75), "Y"),
        ),
        tuple(d.holes),
        (
            "M4 knurled lock / inverted flange nut",
            f"Top edge {v.min_height_mm:g} .. {v.open_y_mm:g}",
            "Two integral keys below deck surface",
        ),
        {
            "M4×10 手拧 Ø14×4 + 反装法兰六角母": 1,
            f"{pad.thickness_mm:g} mm 自粘硅胶垫（按槽裁）": 1,
        },
        inserts={"pad_top": insert, **_lock(cfg, 0, v.y_lock_mm, top=True)},
    )


def phone_vise(
    cfg: Specs, process: str = DEFAULT_PRINT
) -> tuple[PartArtifact, PartArtifact, PartArtifact]:
    kit = _rail(cfg, process, False), _rail(cfg, process, True), _top(cfg, process)
    # Per-SKU manifests must also expose the closed-position zone measurements.
    profiles = {cfg.phone_for(s).model_id: cfg.phone_for(s) for s in cfg.frame.phone_slots.layout}
    for name, phone in profiles.items():
        pose = offsets(cfg, phone)
        zones = cots.phone_keepouts(phone, cfg.features.pad_lift_mm)
        zones["body"] = cots.phone_body(phone)
        for part in kit:
            delta = [a - b for a, b in zip(pose["phone"], pose[part.part_id], strict=True)]
            for label, zone in zones.items():
                part.keepouts[f"{name}/{label}"] = at(zone, *delta)
    return kit
