"""Exterior drive saddles and harness hardware."""

from math import sqrt

import build123d as b

from loom_cog import cots
from loom_cog.model import PartArtifact, Wall
from loom_cog.primitives import at, cut, cylinder, gusset, join, pattern, plate, prism, slot, window
from loom_cog.specs import DEFAULT_PRINT, Specs

from .fixtures import Drill, round_root, slab, turn
from .wiring_kit import open_electronics_mount, y_rail_harness_clip


def drive_levels(cfg: Specs) -> tuple[float, float]:
    m = cfg.frame.machine
    z = m.levels_z_mm
    delta = z.cross_beam_z - z.upper_gantry_rail_z - m.motion.pulley_height_mm
    return delta - m.motion.belt_half_pitch_mm, delta + m.motion.belt_half_pitch_mm


def _tensioner(
    d: Drill,
    x: float,
    span: float,
    walls: list[Wall],
    inserts: dict[str, b.Solid],
) -> b.Solid:
    """Two metal stops on the cylindrical axle head. Left and right saddles use opposite yaw."""
    cfg = d.cfg
    f, p = cfg.features, cfg.processes[d.process]
    axle, screw = cfg.cots.fasteners["m5"], cfg.cots.fasteners["m3"]
    length = cfg.cots.gt2_idler_pulley.tension_screw_length_mm
    radius, z = axle.head_diameter_mm / 2, -axle.head_height_mm / 2
    if -z < screw.nominal_diameter_mm / 2 + p.clearance_loose_mm:
        raise ValueError("M3 tip does not fit the M5 head")
    # Continuous cheeks from the print bed. Only the narrow head channel is bridged.
    depth = f.heavy_plate_mm + f.lug_mm
    half_width = radius + p.clearance_loose_mm
    half_travel = f.tensioner_travel_mm / 2
    end = half_width + half_travel
    width = 2 * (half_width + f.lug_mm)
    guide = at(plate(width, span, depth), x, 0, -depth)
    d.bores.append(at(plate(2 * half_width, 2 * end, depth), x, 0, -depth))
    # Load a hex nut from -Z. Flats guide it to a peaked roof, the outer shoulder
    # takes the thrust, and the screw through its centre prevents withdrawal.
    pocket = screw.nut_thickness_mm + p.clearance_tight_mm
    shoulder = end + f.lug_mm + pocket
    if (
        length + radius - half_travel < shoulder + p.clearance_loose_mm
        or length + radius + half_travel > span / 2
    ):
        raise ValueError("tension screw must span the nut and stay recessed throughout travel")
    w = screw.nut_across_flats_mm / 2
    r = 2 * w / sqrt(3)
    hexagon = prism(
        [(0, r), (w, r / 2), (w, -r / 2), (0, -r), (-w, -r / 2), (-w, r / 2)],
        screw.nut_thickness_mm,
    )
    nut = turn(cut(hexagon, cylinder(screw.nominal_diameter_mm, screw.nut_thickness_mm)), "Y")
    w += p.clearance_tight_mm
    r = 2 * w / sqrt(3)
    trap = turn(
        prism([(-w, -depth), (w, -depth), (w, r / 2), (0, r), (-w, r / 2)], pocket),
        "Y",
    )
    pin = turn(cylinder(screw.nominal_diameter_mm, length), "Y")
    for i, sign in enumerate((-1, 1)):
        centre = (x, sign * (span / 2 + end) / 2, z)
        d.add(f"tension screw {i}", centre, "Y", "m3", span / 2 - end)
        # Turned stock extends towards -Y. Mirror both stops about the axle.
        d.bores.append(at(trap, x, shoulder if sign > 0 else pocket - shoulder, z))
        inserts[f"tension_nut_{i}"] = at(
            nut, x, shoulder if sign > 0 else screw.nut_thickness_mm - shoulder, z
        )
        inserts[f"tension_screw_{i}"] = at(pin, x, radius + length if sign > 0 else -radius, z)
        walls.extend(
            (
                Wall(f"guide cheek {i}", (x + sign * (half_width + f.lug_mm / 2), 0, z), "X"),
                Wall(
                    f"nut roof {i}", (x, sign * (shoulder - pocket / 2), f.heavy_plate_mm / 2), "Z"
                ),
                Wall(f"nut land {i}", (x, sign * (end + f.lug_mm / 2), -depth / 2), "Y"),
            )
        )
    return guide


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
    shelf = at(plate(width, span, t), width / 2)
    flange = slab(span, drop, t, (t / 2, 0, -drop / 2), 0, "X")
    stock = round_root(join(shelf, flange), b.Axis.Y, (t, 0, 0), t + f.fillet_mm)
    # One flat cheek on the -Y print bed. A second full cheek at +Y would
    # require supporting the entire cantilever across the motor cavity.
    rib = gusset(width - t, drop, t, 2 * f.fillet_mm).rotate(b.Axis.X, 180)
    stock = join(stock, at(rib, t, -span / 2))
    inserts: dict[str, b.Solid] = {}
    zones = {}
    for level in (low, high):
        for sign in (-1, 1):
            d.add(
                f"rail {level:g}", (t / 2, sign * 20, -level), "X", "m5", t, travel=f.adjustment_mm
            )
        beam = cots.extrusion_2020(c, span).rotate(b.Axis.X, -90)
        zones[f"rail {level:g}"] = at(beam, -c.extrusion_2020.width_mm / 2, -span / 2, -level)
    # Short independent 45-degree roofs in place of a single long unsupported bridge.
    pitch = (drop - 4 * t + f.lug_mm) / 3
    a = (pitch - f.lug_mm) / 2
    opening = prism([(-a, -a), (0, -a), (a, 0), (0, a), (-a, a)], t)
    opening = opening.fillet(f.fillet_mm, opening.edges().filter_by(b.Axis.Z))
    for row in (-1, 0, 1):
        d.bores.append(at(turn(opening, "X"), z=row * pitch - drop / 2))
    hardware = {"M5x16 + 2020 M5 T 母": 2, "6 mm 铝隔套 Ø12 / Ø5.3": 2}
    walls = [
        Wall("flange", (t / 2, 18, -15), "X"),
        Wall("shelf", (x + 25, 0, t / 2), "Z"),
        Wall("bed rib", (x / 2, (t - span) / 2, -low), "Y"),
        Wall("rail slot to window", (t / 2, -13, -low), "Y"),
        Wall("window bridge", (t / 2, -a / 2, (pitch - drop) / 2), "Z"),
        Wall("lower slot to rim", (t / 2, 20, -(drop + high) / 2), "Z"),
    ]
    if motor:
        m = c.stepper_nema17
        for dx, dy in pattern(m.mounting_pitch_mm, m.mounting_pitch_mm):
            d.add("NEMA17", (x + dx, dy, t / 2), "Z", m.thread_size, t)
        pilot = m.pilot_boss_diameter_mm + 2 * p.clearance_loose_mm
        d.bores.append(at(cylinder(pilot, t), x))
        walls.append(Wall("M3 to rim", (x + 22, m.mounting_pitch_mm / 2, t / 2), "X"))
        zones["motor"] = at(cots.nema17(c), x)
        hardware["M3x10 + 平垫（电机）"] = 4
        title = "nema17_corner_mount", "42 步进电机双层定位角座"
        note = f"NEMA17   /   {m.mounting_pitch_mm:g} square   /   pilot DIA {pilot:g}"
    else:
        travel = f.tensioner_travel_mm
        d.add("tensioner", (x, 0, t / 2), "Z", "m5", t, travel=travel, angle=90)
        stock = join(stock, _tensioner(d, x, span, walls, inserts))
        bolt = c.fasteners["m5"]
        zones["axle head sweep"] = at(
            slot(bolt.head_diameter_mm, travel, bolt.head_height_mm, 90),
            x,
            0,
            -bolt.head_height_mm,
        )
        zones["axle sweep"] = at(slot(bolt.nominal_diameter_mm, travel, t, 90), x)
        # Check both working flanges at either extreme of belt adjustment.
        for z in (motion.pulley_height_mm, motion.pulley_height_mm + high - low):
            for sign in (-1, 1):
                pulley = c.gt2_idler_pulley
                zones[f"idler {z:g} {sign}"] = at(
                    cots.idler(c), x, sign * travel / 2, z - pulley.total_height_mm / 2
                )
        for side in (-1, 1):
            d.bores.append(at(window(2 * f.lug_mm, span / 2, t, 2 * f.fillet_mm), x + side * 16))
            walls.append(Wall(f"M5 slot to window {side}", (x + side * t, 0, t / 2), "X"))
        stack = cots.IdlerStack(cfg)
        idler = c.gt2_idler_pulley
        hardware[f"M3x{idler.tension_screw_length_mm:g} 内六角平端紧定螺钉 + M3 六角母"] = 2
        hardware[f"M5x{idler.axle_length_mm:g} 双层惰轮轴 + 锁母"] = 1
        hardware[f"惰轮底平垫 Ø{idler.washer_outer_mm:g} × {idler.washer_thickness_mm:g}"] = 1
        for length in (stack.base, stack.between, idler.top_shim_mm):
            hardware[
                f"惰轮内圈隔套 Ø{idler.sleeve_outer_mm:g} / Ø{c.fasteners['m5'].clearance_hole_mm:g} × {length:g}（可叠配）"
            ] = 1
        title = "idler_corner_mount", "GT2 双层惰轮张紧角座"
        note = f"M5 axle   /   Y travel {travel:g}   /   2 x M3 push screws"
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
        inserts,
    )


def gantry_and_enclosure_kit(cfg: Specs, process: str = DEFAULT_PRINT) -> list[PartArtifact]:
    return [
        _drive(cfg, process, True),
        _drive(cfg, process, False),
        open_electronics_mount(cfg, process),
        y_rail_harness_clip(cfg, process),
    ]
