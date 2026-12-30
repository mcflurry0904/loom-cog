"""Permanent L datum and two independently guided, top-locked sliders.

Slot origin is the centre of the largest footprint on the deck. All stop
dimensions refer to the uncompressed face of the replaceable silicone.
"""

from math import cos, pi, sin, sqrt

import build123d as b

from loom_cog import cots
from loom_cog.model import Hole, PartArtifact, Wall
from loom_cog.primitives import XY, Point, Tools, at, cut, cylinder, join, plate, prism, slot
from loom_cog.specs import DEFAULT_PRINT, PhoneSpec, Specs

from .fixtures import Drill

BASE, JAW_X, JAW_Y = "phone_vise_base", "phone_vise_jaw_x", "phone_vise_jaw_y"
SHELF_Y = (18.0, 72.0, 112.0)


def offsets(cfg: Specs, phone: PhoneSpec, *, opened: bool = False) -> dict[str, Point]:
    v = cfg.vise
    v.check_size(phone)
    w, h = phone.body.width_mm, phone.body.height_mm
    return {
        BASE: (0, 0, 0),
        JAW_X: (v.left + (v.open_x_mm if opened else w), v.bottom, 0),
        JAW_Y: (v.left + v.top_offset_mm, v.bottom + (v.open_y_mm if opened else h), 0),
        "phone": (v.left + w / 2, v.bottom + h / 2, cfg.features.pad_lift_mm),
    }


def mount_points(cfg: Specs) -> list[XY]:
    v = cfg.vise
    return [(v.left - v.boss_offset_mm, v.bottom + y) for y in (4, 96)]


def lock_point(cfg: Specs, right: bool) -> XY:
    v = cfg.vise
    return (-v.x_lock_offset_mm, -v.x_lock_depth_mm) if right else (0, v.y_lock_mm)


def guide_points(cfg: Specs, right: bool) -> list[XY]:
    v = cfg.vise
    if right:
        return [(v.x_key_offset_mm, y) for y in v.x_key_positions_mm]
    return [(s * v.y_key_pitch_mm / 2, v.y_lock_mm) for s in (-1, 1)]


def _guides(cfg: Specs, right: bool) -> list[b.Solid]:
    v = cfg.vise
    height = cfg.features.boss_height_mm
    length = v.x_key_length_mm if right else v.y_key_length_mm
    key = slot(v.key_width_mm, length - v.key_width_mm, height, 0 if right else 90)
    return [at(key, x, y, -height) for x, y in guide_points(cfg, right)]


def _washer(cfg: Specs) -> b.Solid:
    hw = cfg.cots.vise_hardware
    bore = cfg.cots.fasteners["m4"].clearance_hole_mm
    if not bore < hw.knob_diameter_mm < hw.washer_outer_mm:
        raise ValueError("M4 washer must spread head load")
    return cots.sleeve(hw.washer_outer_mm, bore, hw.washer_thickness_mm)


def released_engagement(cfg: Specs) -> float:
    """Effective tapped overlap, bounded by the actual metal even for an overlong bolt."""
    hw = cfg.cots.vise_hardware
    head = cfg.vise.lock_floor_mm + hw.washer_thickness_mm + hw.thread_pitch_mm
    reach = hw.lock_length_mm - head - cfg.frame.deck_plate.thickness_mm + hw.neck_height_mm
    return min(reach, hw.neck_height_mm + hw.foot_thickness_mm) - hw.thread_loss_mm


def _lock(d: Drill, right: bool) -> dict[str, b.Solid]:
    """A square neck takes torque in the sheet. The flange bridges the slot below."""
    cfg = d.cfg
    hw = cfg.cots.vise_hardware
    deck = cfg.frame.deck_plate.thickness_mm
    diameter = cfg.cots.fasteners["m4"].nominal_diameter_mm
    floor = cfg.vise.lock_floor_mm
    x, y = lock_point(cfg, right)
    d.add("top M4", (x, y, floor / 2), "Z", "m4", floor)
    shaft = hw.lock_length_mm
    if released_engagement(cfg) < diameter:
        raise ValueError("M4 lock lacks one diameter of engagement after release")
    head = floor + hw.washer_thickness_mm
    if head + hw.knob_depth_mm + hw.thread_pitch_mm > cfg.vise.ceiling_mm:
        raise ValueError("released M4 head exceeds vise height")
    wheel = join(
        cylinder(hw.knob_diameter_mm, hw.knob_depth_mm), at(cylinder(diameter, shaft), z=-shaft)
    )
    flange = hw.foot_thickness_mm
    neck = hw.neck_height_mm
    nut = join(
        plate(hw.foot_length_mm, hw.foot_width_mm, flange),
        at(plate(hw.neck_width_mm, hw.neck_width_mm, neck), z=flange),
    )
    nut = cut(nut, cylinder(diameter, flange + neck))
    if not right:
        nut = nut.rotate(b.Axis.Z, 90)
    return {
        "knob": at(wheel, x, y, head),
        "washer": at(_washer(cfg), x, y, floor),
        "nut": at(nut, x, y, -deck - flange),
    }


def _anchors(
    cfg: Specs, process: str, bores: list[b.Solid], holes: list[Hole]
) -> dict[str, b.Solid]:
    """90 degree M4 countersinks keep both fixed heads below the button plane."""
    v = cfg.vise
    hw = cfg.cots.vise_hardware
    fast = cfg.cots.fasteners["m4"]
    p = cfg.processes[process]
    tool = Tools(cfg, p)
    bore = tool.diameter("m4")
    nominal = fast.nominal_diameter_mm
    relief = p.hole_diameter_offset_mm
    head = hw.flat_head_mm
    # The widened bosses project under the handset. Even at the full allowed
    # pad compression the back must still bear on silicone on all six toes.
    loaded_z = cfg.features.pad_lift_mm - cfg.cots.silicone_pad.compression_allowance_mm
    if cfg.features.countersink_angle_deg != 90 or v.boss_height_mm >= loaded_z:
        raise ValueError("fixed M4 requires 90 degree seat below the compressed pad plane")
    pocket = tool.recessed("m4", v.boss_height_mm, head)
    taper = (head - nominal) / 2
    washer_z = -cfg.frame.deck_plate.thickness_mm - hw.washer_thickness_mm
    nut_z = washer_z - fast.nut_thickness_mm
    tip_z = v.boss_height_mm - relief / 2 - hw.mount_length_mm
    if tip_z > nut_z:
        raise ValueError("fixed M4 screw does not reach through nut and washer")
    screw = join(
        cylinder(nominal, hw.mount_length_mm - taper),
        at(b.Solid.make_cone(nominal / 2, head / 2, taper), z=hw.mount_length_mm - taper),
    )
    r = fast.nut_across_flats_mm / sqrt(3)
    nut = cut(
        prism(
            [(r * cos(i * pi / 3), r * sin(i * pi / 3)) for i in range(6)], fast.nut_thickness_mm
        ),
        cylinder(nominal, fast.nut_thickness_mm),
    )
    result = {}
    for i, (x, y) in enumerate(mount_points(cfg)):
        bores.append(at(pocket, x, y))
        holes.append(
            Hole(f"base M4 {i}", (x, y, v.boss_height_mm / 2), "Z", nominal, v.boss_height_mm, bore)
        )
        result[f"mount_{i}_screw"] = at(screw, x, y, tip_z)
        result[f"mount_{i}_washer"] = at(_washer(cfg), x, y, washer_z)
        result[f"mount_{i}_nut"] = at(nut, x, y, nut_z)
    return result


def _lock_bom(cfg: Specs) -> dict[str, int]:
    hw = cfg.cots.vise_hardware
    return {
        f"M4×{hw.lock_length_mm:g} 内六角螺钉 + 方颈 T 母": 1,
        f"M4 平垫圈（Ø{hw.washer_outer_mm:g} × {hw.washer_thickness_mm:g} mm，压块顶置）": 1,
    }


def _side(cfg: Specs, process: str, right: bool) -> PartArtifact:
    v, f, pad = cfg.vise, cfg.features, cfg.cots.silicone_pad
    side = 1 if right else -1
    rail, web = v.rail_mm, v.web_mm
    t, proud = pad.thickness_mm, pad.compression_allowance_mm
    lift = f.pad_lift_mm
    zpad = v.pad_center_z_mm - v.pad_height_mm / 2
    d = Drill(cfg, process)
    material = [at(plate(rail, 126 + web, web), side * rail / 2, (126 - web) / 2)]
    pads = {}
    # No wall at button height between the two end fingers.
    for i, y in enumerate((18.0, 120.0)):
        material.append(at(plate(rail - proud, 12, v.ceiling_mm), side * (proud + rail) / 2, y))
        pads[f"pad_side_{i}"] = at(plate(t, 8, v.pad_height_mm), side * t / 2, y, zpad)
    for i, y in enumerate(SHELF_Y):
        width = v.top_ear_mm if i == 2 else v.ear_mm
        centre = -side * width / 2
        material.append(at(plate(width, v.ear_length_mm, lift - proud), centre, y))
        pads[f"pad_back_{i}"] = at(
            plate(width - 2 * cfg.processes[process].min_feature_mm, v.ear_length_mm - 2 * t, t),
            centre,
            y,
            lift - t,
        )
    # Two separate toe stops leave the entire elbow route open as width changes.
    toe = -side * v.stop_offset_mm
    material.append(at(plate(v.stop_width_mm, f.lug_mm, v.ceiling_mm), toe, -proud - f.lug_mm / 2))
    pads["pad_stop"] = at(plate(v.stop_width_mm - 4 * t, t, v.pad_height_mm), toe, -t / 2, zpad)
    if right:
        # Keep the full swept tracks away from all three bearing footprints.
        # Back the inward overhang of each key with a separate short web.
        for x, y in guide_points(cfg, True):
            material.append(at(plate(v.x_key_length_mm, 2 * web, web), x, y))
        material.extend(
            [
                at(
                    plate(v.shoe_inside_mm + rail, v.shoe_depth_mm, v.lock_floor_mm, f.fillet_mm),
                    (rail - v.shoe_inside_mm) / 2,
                    -v.shoe_depth_mm / 2,
                ),
                *_guides(cfg, True),
            ]
        )
        inserts = _lock(d, True)
        hardware = _lock_bom(cfg)
        notes = (
            "X slide / two deck keys",
            f"Width {v.min_width_mm:g} .. {v.max_width_mm:g} / release {v.open_x_mm:g}",
            "Top lock M4 / button window 24 .. 114",
        )
        x0, y0 = 0.0, 0.0
    else:
        x0, y0 = v.left, v.bottom
        material.append(
            at(
                plate(rail + v.stop_offset_mm + v.stop_width_mm / 2, 2 * f.lug_mm, web),
                (v.stop_offset_mm + v.stop_width_mm / 2 - rail) / 2,
                -f.lug_mm,
            )
        )
        for x, y in mount_points(cfg):
            material.append(
                at(
                    plate(v.boss_width_mm, v.boss_width_mm, v.boss_height_mm, f.fillet_mm),
                    x - x0,
                    y - y0,
                )
            )
        inserts = _anchors(cfg, process, d.bores, d.holes)
        hw = cfg.cots.vise_hardware
        hardware = {
            f"M4×{hw.mount_length_mm:g} 90° 沉头螺钉 + 六角螺母（永久安装）": 2,
            f"M4 平垫圈（Ø{hw.washer_outer_mm:g} mm，垫于亚克力底面与螺母之间防压裂）": 2,
        }
        notes = (
            "Permanent datum / 2 x M4 countersunk",
            f"Back lift {lift:g} / open centre",
            "USB-C elbow exits down through deck",
        )
    stock = at(join(*material), x0, y0)
    pads = {k: at(p, x0, y0) for k, p in pads.items()}
    d.bores.extend(pads.values())
    walls = [
        Wall("spine", (x0 + side * rail / 2, y0 + 60, web / 2), "Z"),
        Wall("toe", (x0 + toe, y0 - f.lug_mm / 2, v.pad_center_z_mm), "Y"),
    ]
    for i, y in enumerate(SHELF_Y):
        width = v.top_ear_mm if i == 2 else v.ear_mm
        walls.append(Wall(f"pad floor {i}", (x0 - side * width / 2, y0 + y, web / 2), "Z"))
    for i, y in enumerate((18.0, 120.0)):
        walls.append(Wall(f"side pad {i}", (x0 + side * rail / 2, y0 + y, v.pad_center_z_mm), "X"))
    if not right:
        for i, (x, y) in enumerate(mount_points(cfg)):
            # Probe the rim at the top face of the installed flat head.
            z = v.boss_height_mm - cfg.processes[process].hole_diameter_offset_mm / 2
            walls.append(Wall(f"countersink rim {i}", (x - v.boss_width_mm / 3, y, z), "X"))
    else:
        lx, ly = lock_point(cfg, True)
        walls.append(Wall("X lock edge", (lx, (ly - v.shoe_depth_mm) / 2, web / 2), "Y"))
    return PartArtifact(
        JAW_X if right else BASE,
        "右侧双键滑移压块" if right else "固定式左下 L 形基准座",
        d.finish(stock),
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
    t = v.lock_floor_mm
    proud = pad.compression_allowance_mm
    base = at(
        plate(v.y_sole_width_mm, v.y_sole_depth_mm - proud, t, f.fillet_mm),
        0,
        (v.y_sole_depth_mm + proud) / 2,
    )
    stop = at(plate(20, f.lug_mm, v.ceiling_mm), 0, proud + f.lug_mm / 2)
    insert = at(
        plate(16, pad.thickness_mm, v.pad_height_mm),
        0,
        pad.thickness_mm / 2,
        v.pad_center_z_mm - v.pad_height_mm / 2,
    )
    d.bores.append(insert)
    hardware = _lock(d, False)
    return PartArtifact(
        JAW_Y,
        "顶部双键滑移压块",
        d.finish(join(base, stop, *_guides(cfg, False))),
        process,
        "slot",
        (
            Wall("floor", (6, v.y_lock_mm, t / 2), "Z"),
            Wall("top stop", (0, f.lug_mm / 2, v.pad_center_z_mm), "Y"),
            Wall("Y lock edge", (0, (v.y_lock_mm + v.y_sole_depth_mm) / 2, t / 2), "Y"),
        ),
        tuple(d.holes),
        (
            "Y slide / two deck keys",
            f"Top edge {v.min_height_mm:g} .. {v.open_y_mm:g}",
            "One top M4 lock with captive T nut",
        ),
        {**_lock_bom(cfg), f"{pad.thickness_mm:g} mm 自粘硅胶垫（按槽裁）": 1},
        inserts={"pad_top": insert, **hardware},
    )


def phone_vise(
    cfg: Specs, process: str = DEFAULT_PRINT
) -> tuple[PartArtifact, PartArtifact, PartArtifact]:
    kit = _side(cfg, process, False), _side(cfg, process, True), _top(cfg, process)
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
