"""Exterior drive saddles, controller hangers and bolt-on cable eyes."""

import build123d as b

from loom_cog import cots
from loom_cog.model import PartArtifact, Wall
from loom_cog.primitives import Tools, at, cylinder, gusset, join, pattern, plate, slot, window
from loom_cog.specs import DEFAULT_PRINT, Specs

from .fixtures import Drill, round_root, slab, turn


def drive_levels(cfg: Specs) -> tuple[float, float]:
    m = cfg.frame.machine
    z = m.levels_z_mm
    delta = z.cross_beam_z - z.upper_gantry_rail_z - m.motion.pulley_height_mm
    return delta - m.motion.belt_half_pitch_mm, delta + m.motion.belt_half_pitch_mm


def _drive(cfg: Specs, process: str, motor: bool) -> PartArtifact:
    """Local mounting face x=0, outward +X. Use low/high hole rows on opposite motors."""
    c = cfg.cots
    p = cfg.processes[process]
    f = cfg.features
    d = Drill(cfg, process)
    motion = cfg.frame.machine.motion
    x = motion.motor_spindle_x_mm
    t = f.heavy_plate_mm
    low, high = drive_levels(cfg)
    drop = high + c.extrusion_2020.height_mm / 2
    span = 72
    width = x + 28
    shelf = at(plate(width, span, t, f.fillet_mm), width / 2)
    flange = slab(span - 2 * t, drop, t, (t / 2, 0, -drop / 2), 0, "X")
    stock = round_root(join(shelf, flange), b.Axis.Y, (t, 0, 0), 2 * f.fillet_mm)
    for y in (-30, 30):
        rib = gusset(width - t - 4, drop - 5, f.lug_mm, 2 * f.fillet_mm).rotate(b.Axis.X, 180)
        stock = join(stock, at(rib, t, y - f.lug_mm / 2))
    zones = {}
    for level in (low, high):
        for sign in (-1, 1):
            d.add(
                f"rail {level:g}", (t / 2, sign * 20, -level), "X", "m5", t, travel=f.adjustment_mm
            )
        beam = cots.extrusion_2020(c, span).rotate(b.Axis.X, -90)
        zones[f"rail {level:g}"] = at(beam, -c.extrusion_2020.width_mm / 2, -span / 2, -level)
    d.bores.append(slab(23, drop - 4 * t, t, (t / 2, 0, -drop / 2), 2 * f.fillet_mm, "X"))
    hardware = {"M5x16 + 2020 M5 T 母": 2, "6 mm 铝隔套 Ø12 / Ø5.3": 2}
    walls = [Wall("flange", (t / 2, 18, -15), "X"), Wall("shelf", (x + 25, 0, t / 2), "Z")]
    if motor:
        m = c.stepper_nema17
        for dx, dy in pattern(m.mounting_pitch_mm, m.mounting_pitch_mm):
            d.add("NEMA17", (x + dx, dy, t / 2), "Z", m.thread_size, t)
        pilot = m.pilot_boss_diameter_mm + 2 * p.clearance_loose_mm
        d.bores.append(at(cylinder(pilot, t), x))
        zones["motor"] = at(cots.nema17(c), x)
        hardware["M3x10 + 平垫（电机）"] = 4
        title = "nema17_corner_mount", "42 步进电机双层定位角座"
        note = f"NEMA17   /   {m.mounting_pitch_mm:g} square   /   pilot DIA {pilot:g}"
    else:
        travel = f.tensioner_travel_mm
        d.add("tensioner", (x, 0, t / 2), "Z", "m5", t, travel=travel, angle=90)
        # Check both working flanges at either extreme of belt adjustment.
        for z in (motion.pulley_height_mm, motion.pulley_height_mm + high - low):
            for sign in (-1, 1):
                pulley = c.gt2_idler_pulley
                zones[f"idler {z:g} {sign}"] = at(
                    cots.idler(c), x, sign * travel / 2, z - pulley.total_height_mm / 2
                )
        for side in (-1, 1):
            d.bores.append(at(window(10, 36, t, 2 * f.fillet_mm), x + side * 17))
        stack = cots.IdlerStack(cfg)
        idler = c.gt2_idler_pulley
        hardware[f"M5x{idler.axle_length_mm:g} 双层惰轮轴 + 锁母"] = 1
        hardware[f"惰轮底平垫 Ø{idler.washer_outer_mm:g} × {idler.washer_thickness_mm:g}"] = 1
        for length in (stack.base, stack.between, idler.top_shim_mm):
            hardware[
                f"惰轮内圈隔套 Ø{idler.sleeve_outer_mm:g} / Ø{c.fasteners['m5'].clearance_hole_mm:g} × {length:g}（可叠配）"
            ] = 1
        title = "idler_corner_mount", "GT2 双层惰轮张紧角座"
        note = f"M5 tensioner   /   Y travel {travel:g}"
    return PartArtifact(
        *title,
        d.finish(stock),
        process,
        "frame",
        tuple(walls),
        tuple(d.holes),
        (
            note,
            f"Rail rows {low:g} / {high:g} below flange",
            f"Spindle offset {x:g} from outside rail",
        ),
        hardware,
        zones,
    )


def box_thickness(cfg: Specs) -> float:
    return cfg.features.heavy_plate_mm + cfg.features.lug_mm


def box_rail_pitch(cfg: Specs) -> float:
    z = cfg.frame.machine.levels_z_mm
    return z.mid_rail_center_z - z.lower_rail_center_z


def _hanger(cfg: Specs, process: str) -> PartArtifact:
    c = cfg.cots
    f = cfg.features
    t = box_thickness(cfg)
    p = cfg.processes[process]
    tools = Tools(cfg, p)
    d = Drill(cfg, process)
    pitch = box_rail_pitch(cfg)
    box = c.control_box
    stock = slab(50, pitch + 24, t, (t / 2, 0, 0), 2 * f.fillet_mm, "X")
    head = c.fasteners["m5"]
    recess = head.head_height_mm + p.clearance_tight_mm
    if t - recess < max(f.clamp_floor_mm, p.structural_wall_mm):
        raise ValueError("controller mounting floor too thin")
    zones = {"controller": at(cots.control_box(c), t, box.mounting_hole_pitch_x_mm / 2)}
    for sign in (-1, 1):
        z = sign * pitch / 2
        zones[f"rail {sign}"] = at(
            cots.extrusion_2020(c, 60).rotate(b.Axis.X, -90), -c.extrusion_2020.width_mm / 2, -30, z
        )
        for y in (-14, 14):
            d.add("rail", (t / 2, y, z), "X", "m5", t, travel=f.adjustment_mm, angle=90)
            seat = slot(
                head.head_diameter_mm + 2 * p.clearance_normal_mm, f.adjustment_mm, recess, 90
            )
            d.bores.append(at(turn(seat, "X"), t - recess, y, z))
        z = sign * box.mounting_hole_pitch_z_mm / 2
        d.add("controller", (t / 2, 0, z), "X", "m4", t)
        d.bores.append(at(turn(tools.nut_trap("m4"), "X"), z=z))
    d.bores.append(slab(32, 44, t, (t / 2, 0, 0), 3 * f.fillet_mm, "X"))
    return PartArtifact(
        "control_box_bracket",
        "电控箱双梁侧挂板",
        d.finish(stock),
        process,
        "frame",
        (
            Wall("counterbore floor", (2, 17.5, pitch / 2), "X"),
            Wall("side web", (t / 2, 20, 0), "Y"),
        ),
        tuple(d.holes),
        (
            f"Rails {pitch:g}   /   4 x recessed M5",
            f"Box pitch {box.mounting_hole_pitch_x_mm:g} x {box.mounting_hole_pitch_z_mm:g}",
            "Insert M4 nuts before tightening to frame",
        ),
        {"M5x10 + 2020 M5 T 母": 4, "M4x12 + 平垫 + 六角螺母（箱内装入）": 2},
        zones,
    )


def _clip(cfg: Specs, process: str) -> PartArtifact:
    f = cfg.features
    p = cfg.processes[process]
    c = cfg.cots
    t = f.lug_mm
    width = c.extrusion_2020.width_mm - 2 * p.clearance_loose_mm
    tools = Tools(cfg, p)
    d = Drill(cfg, process)
    base = plate(42, width, t, f.fillet_mm)
    # A closed eye carries a replaceable cable tie. No flexure is printed.
    eye = slab(
        18, f.tie_width_mm + 2 * t, width - 2 * t, (9, 0, t + f.tie_width_mm / 2), 2 * f.fillet_mm
    )
    stock = join(base, at(tools.key(16), -11), eye)
    d.add("2020", (-11, 0, (t - f.boss_height_mm) / 2), "Z", "m5", t + f.boss_height_mm)
    tunnel = slot(f.tie_width_mm, f.tie_length_mm - f.tie_width_mm, width)
    d.bores.append(at(turn(tunnel, "Y"), 9, width / 2, t + f.tie_width_mm / 2))
    rail = at(
        cots.extrusion_2020(c, 50).rotate(b.Axis.Y, 90), -25, 0, -c.extrusion_2020.height_mm / 2
    )
    return PartArtifact(
        "cable_clip_2020",
        "2020 防转穿带理线扣",
        d.finish(stock),
        process,
        "frame",
        (
            Wall("tie roof", (9, 0, 2 * t + f.tie_width_mm / 2), "Z"),
            Wall("foot", (-5, 7, t / 2), "Z"),
        ),
        tuple(d.holes),
        (
            f"Single M5   /   keyed {f.boss_height_mm:g} deep",
            f"Closed tie tunnel {f.tie_length_mm:g} x {f.tie_width_mm:g}",
            "Insert tie across profile",
        ),
        {"M5x8 + 平垫 + 2020 M5 T 母": 1, "2.5 mm 尼龙扎带": 1},
        {"2020": rail},
    )


def gantry_and_enclosure_kit(cfg: Specs, process: str = DEFAULT_PRINT) -> list[PartArtifact]:
    return [
        _drive(cfg, process, True),
        _drive(cfg, process, False),
        _hanger(cfg, process),
        _clip(cfg, process),
    ]
