"""Deterministic assembly checks against purchased geometry and machine datums."""

from dataclasses import dataclass, field
from itertools import combinations
from math import cos, radians, sin, tan

import build123d as b

from loom_cog import cots
from loom_cog.checks import Rejected, aligned, clearance, require_solid
from loom_cog.model import PartArtifact
from loom_cog.parts import GROUPS
from loom_cog.parts.deck_plate import slot_xy
from loom_cog.parts.gantry_and_enclosure_kit import box_rail_pitch
from loom_cog.parts.sentry_boom_kit import datums, optics
from loom_cog.parts.z_head_carriage import Head
from loom_cog.primitives import Point, at, cylinder, pattern, plate
from loom_cog.specs import Specs

from .layout import Layout, Mount, fans, guide_height, layout, stations
from .stock import cross_beam, static_stock


@dataclass
class AssemblyReport:
    pair_count: int = 0
    booleans_mm3: dict[str, float] = field(default_factory=dict)
    alignment_mm: dict[str, float] = field(default_factory=dict)
    seats_mm: dict[str, float] = field(default_factory=dict)
    travel_mm: dict[str, float] = field(default_factory=dict)

    def test(self, a: b.Solid, b_: b.Solid, label: str) -> None:
        self.booleans_mm3[label] = clearance(a, b_, label)

    def seat(self, a: b.Solid, b_: b.Solid, label: str) -> None:
        gap = a.distance_to(b_)
        if not 0 <= gap <= 1e-5:
            raise Rejected(f"{label}: floating {gap:.4f} mm")
        self.seats_mm[label] = gap


def pairs(solids: dict[str, b.Solid], report: AssemblyReport) -> None:
    """Broad phase excludes disjoint boxes or boundary-only contact, never a positive overlap."""
    boxes = {k: v.bounding_box() for k, v in solids.items()}
    for (left, a), (right, bx) in combinations(boxes.items(), 2):
        report.pair_count += 1
        if (
            a.max.X <= bx.min.X
            or bx.max.X <= a.min.X
            or a.max.Y <= bx.min.Y
            or bx.max.Y <= a.min.Y
            or a.max.Z <= bx.min.Z
            or bx.max.Z <= a.min.Z
        ):
            continue
        report.test(solids[left], solids[right], f"{left} / {right}")


def _xy(points: list[Point]) -> list[Point]:
    return sorted((x, y, 0.0) for x, y, z in points)


def slot_assembly(
    cfg: Specs, parts: dict[str, PartArtifact], fixed: dict[str, b.Solid], report: AssemblyReport
) -> None:
    deck = parts["deck_plate"]
    clamp = GROUPS["phone_clamp"]
    zones = cots.phone_keepouts(cfg.phone, cfg.features.pad_lift_mm)
    # Physical features only. Optical and airflow exclusions are checked on each rail.
    zones.pop("screen")
    zones.pop("air")
    zones["body"] = cots.phone_body(cfg.phone)
    for station in cfg.frame.phone_slots.layout:
        root = stations(cfg)[station.slot_id]
        for label, obj in zones.items():
            fixed[f"{station.slot_id}_{label}"] = root.apply(obj)
        expected = [
            (*slot_xy(station, (h.point[0], h.point[1])), 0.0)
            for name in clamp
            for h in parts[name].holes
        ]
        actual = [h.point for h in deck.holes if h.name.startswith(station.slot_id)]
        report.alignment_mm[station.slot_id] = aligned(_xy(actual), _xy(expected), station.slot_id)


def head_assembly(
    cfg: Specs, parts: dict[str, PartArtifact], process: str, report: AssemblyReport
) -> dict[str, b.Solid]:
    h = Head(cfg, process)
    zones = h.envelopes()
    solids = {name: parts[name].solid for name in GROUPS["z_head_carriage"]}
    bracket = "hand_cam_bracket"
    for key, insert in parts[bracket].inserts.items():
        name = f"{bracket}_{key}"
        require_solid(insert)
        report.seat(solids[bracket], insert, name + " / tray")
        report.seat(zones["hand"], insert, name + " / PCB")
        solids[name] = insert
    for name, zone in zones.items():
        if name != "hand_fov":
            report.test(zone, zones["hand_fov"], f"{name} / hand FOV")
    for name, solid in solids.items():
        for label, zone in zones.items():
            report.test(solid, zone, f"{name} / {label}")
    zones.pop("hand_fov")
    solids.update(zones)
    pairs(solids, report)
    plate_id = "z_carriage_plate"
    report.seat(solids[plate_id], solids["MGN12H"], "carriage on slide")
    report.seat(solids["solenoid_mount"], solids["coil"], "coil on saddle")
    for side in ("-1", "1"):
        report.seat(solids[plate_id], solids[f"GT2 {side}"], f"belt clamp {side}")
    for name, label in zip(
        GROUPS["z_head_carriage"][1:], ("coil carrier", "camera root", "strain relief"), strict=True
    ):
        report.seat(solids[name], solids[plate_id], name)
        expected = sorted(
            (x, 0.0, z)
            for h1 in parts[plate_id].holes
            if h1.name == label
            for x, y, z in [h1.point]
        )
        actual = sorted(
            (x, 0.0, z)
            for h2 in parts[name].holes
            if h2.name == "backplate"
            for x, y, z in [h2.point]
        )
        report.alignment_mm[name] = aligned(actual, expected, label)
    aligned([(0, 0, zones["stroke"].bounding_box().min.Z)], [(0, 0, h.screen_z)], "stroke end")
    return solids


def sentry_assembly(
    cfg: Specs, placements: Layout, fixed: dict[str, b.Solid], report: AssemblyReport
) -> None:
    fov = optics(cfg)["sentry_fov"]
    for key in GROUPS["sentry_boom_kit"]:
        for mount in placements[key]:
            report.test(fixed[mount.name], fov, mount.name + " / sentry FOV")
            for seat in {
                "mast_base_gusset": ("mast", "rear"),
                "boom_corner_brace": ("mast", "boom"),
                "sentry_cam_mount": ("sentry", "boom"),
            }[key]:
                report.seat(fixed[mount.name], fixed[seat], mount.name + " / " + seat)
    stage = datums(cfg)[2]
    cam = cfg.cots.sentry_camera_4k
    clearance_z = fov.bounding_box().max.Z - cfg.features.pad_lift_mm - cfg.phone.body.thickness_mm
    limit = clearance_z * tan(radians(cam.fov_half_angle_deg))
    body = cfg.phone.body
    for pos in cfg.frame.phone_slots.layout:
        for corner_xy in pattern(body.width_mm, body.height_mm):
            x, y = slot_xy(pos, corner_xy)
            if abs(x - stage[0]) > limit or abs(y - stage[1]) > limit / cam.sensor_aspect:
                raise Rejected(f"sentry coverage misses {pos.slot_id}")


def _travel(
    cfg: Specs,
    process: str,
    head: dict[str, b.Solid],
    fixed: dict[str, b.Solid],
    report: AssemblyReport,
) -> dict[str, b.Solid]:
    # A conservative continuous swept box for each component over the full XY rectangle.
    # The active tip may touch the glass. Camera cones are optical, not mechanical solids.
    m = cfg.frame.machine
    a = m.work_area_mm
    x, y = a.center
    h = Head(cfg, process)
    moving = {k: at(s, z=guide_height(cfg)) for k, s in head.items() if k != "guide"}
    beam = cross_beam(cfg, h.beam_y)
    moving["X beam"] = beam.shape(cfg)
    rail = cfg.cots.linear_rail_mgn12h
    moving["guide"] = at(
        plate(beam.length, rail.rail_height_mm, rail.rail_width_mm),
        (m.rails_mm.left + m.rails_mm.right) / 2,
        h.beam_y - cfg.cots.extrusion_2020.width_mm / 2 - rail.rail_height_mm / 2,
        guide_height(cfg) - rail.rail_width_mm / 2,
    )
    report.seat(moving["guide"], moving["X beam"], "X guide on beam")
    report.seat(at(moving["MGN12H"], x), moving["guide"], "X slide on guide")
    guide_x = moving["guide"].bounding_box()
    block = moving["MGN12H"].bounding_box()
    margin_x = min(a.x_min + block.min.X - guide_x.min.X, guide_x.max.X - a.x_max - block.max.X)
    if margin_x < 0:
        raise Rejected("X slide overtravel")
    report.travel_mm["X guide end margin"] = margin_x
    y_only = {"X beam", "guide"}
    bridge = cfg.cots.y_bridge
    yz = (
        m.levels_z_mm.upper_gantry_rail_z
        - m.levels_z_mm.deck_top_z
        + cfg.cots.extrusion_2020.height_mm / 2
        + rail.rail_height_mm
    )
    for i, rail_x in enumerate((m.rails_mm.left, m.rails_mm.right)):
        shoe = at(cots.mgn12h(cfg.cots).rotate(b.Axis.Z, 90), rail_x, h.beam_y, yz)
        adapter = at(
            plate(bridge.width_mm, bridge.depth_mm, bridge.height_mm),
            rail_x + (1 - 2 * i) * bridge.inboard_mm,
            h.beam_y,
            yz + rail.carriage_height_mm,
        )
        report.seat(at(shoe, y=y), fixed[f"Y guide {i}"], f"Y slide {i}")
        report.seat(fixed[f"Y guide {i}"], fixed[f"upper_{i}"], f"Y guide on rail {i}")
        report.seat(adapter, shoe, f"bridge on slide {i}")
        report.seat(moving["X beam"], adapter, f"beam on bridge {i}")
        guide = fixed[f"Y guide {i}"].bounding_box()
        carriage = shoe.bounding_box()
        margin_y = min(
            carriage.min.Y - a.y_max - guide.min.Y, guide.max.Y - carriage.max.Y + a.y_min
        )
        if margin_y < 0:
            raise Rejected("Y slide overtravel")
        report.travel_mm[f"Y guide {i} end margin"] = margin_y
        for name, obj in ((f"shoe {i}", shoe), (f"bridge {i}", adapter)):
            moving[name] = obj
            y_only.add(name)
    gantry = {k: v for k, v in moving.items() if k in y_only}
    pairs(gantry, report)
    boxes = {name: s.bounding_box() for name, s in fixed.items()}
    for key, shape in moving.items():
        bb = shape.bounding_box()
        centre = bb.center()
        dx = 0.0 if key in y_only else a.x_max - a.x_min
        # In the beam's frame the head only moves in X. A world XY sweep
        # against another XY sweep would compare poses from different times.
        if dx:
            sweep = at(
                plate(bb.size.X + dx, bb.size.Y, bb.size.Z), centre.X + x, centre.Y, bb.min.Z
            )
            for member, stock in gantry.items():
                report.pair_count += 1
                report.test(sweep, stock, f"X travel {key} / {member}")
                if member.startswith("bridge ") and key == "z_carriage_plate":
                    gap = sweep.distance_to(stock)
                    report.travel_mm[f"plate to {member}"] = gap
                    if gap < cfg.processes[process].clearance_loose_mm:
                        raise Rejected("insufficient end clearance")
        env = at(
            plate(bb.size.X + dx, bb.size.Y + a.y_max - a.y_min, bb.size.Z),
            centre.X + (x if dx else 0),
            centre.Y + y,
            bb.min.Z,
        )
        box = env.bounding_box()
        report.travel_mm[key + " min Z"] = bb.min.Z
        for name, obstacle in boxes.items():
            report.pair_count += 1
            if (
                box.max.X <= obstacle.min.X
                or box.min.X >= obstacle.max.X
                or box.max.Y <= obstacle.min.Y
                or box.min.Y >= obstacle.max.Y
                or box.max.Z <= obstacle.min.Z
                or box.min.Z >= obstacle.max.Z
            ):
                continue
            report.test(env, fixed[name], f"sweep {key} / {name}")
    back_limit = h.beam_y + cfg.cots.extrusion_2020.width_mm / 2 - a.y_min
    report.travel_mm["beam to mast"] = (
        -m.rails_mm.back - cfg.cots.extrusion_2020.width_mm / 2 - back_limit
    )
    if report.travel_mm["beam to mast"] < cfg.processes[process].clearance_loose_mm:
        raise Rejected("insufficient beam-to-mast clearance")
    # A neutral pose for the assembly drawing. Replace the swept keep-out
    # with the retracted nominal tip before publishing the reference STEP.
    actuator = cfg.cots.solenoid_actuator
    extension = actuator.stylus_total_extension_mm
    moving["stroke"] = at(
        cylinder(actuator.stylus_tip_diameter_mm, extension),
        z=guide_height(cfg) + h.screen_z + actuator.stroke_mm,
    )
    return {key: at(s, 0 if key in y_only else x, y) for key, s in moving.items()}


def _release(
    cfg: Specs, process: str, mounts: list[Mount], fixed: dict[str, b.Solid], report: AssemblyReport
) -> None:
    """Bound the complete unlock motion against all other phone stations.

    Distance between two solids cannot decrease by more than the length
    translated. Prune distant neighbours using a lower bound from their boxes.
    """
    opening = cfg.features.clamp_travel_mm / 2
    cells = {name: body.bounding_box() for name, body in fixed.items() if name.startswith("phone_")}
    roots = stations(cfg)
    for mount in mounts:
        if not mount.slot:
            raise Rejected("slider has no phone station")
        moving = fixed[mount.name]
        a = cells[mount.name]
        candidates = []
        for key, bx in cells.items():
            if mount.slot in key:
                continue
            bound = max(
                0.0,
                a.min.X - bx.max.X,
                bx.min.X - a.max.X,
                a.min.Y - bx.max.Y,
                bx.min.Y - a.max.Y,
                a.min.Z - bx.max.Z,
                bx.min.Z - a.max.Z,
            )
            candidates.append((bound, key))
        distance = float("inf")
        closest = ""
        for lower, other in sorted(candidates):
            if lower >= distance:
                break
            gap = moving.distance_to(fixed[other])
            if gap < distance:
                distance, closest = gap, other
        yaw = radians(roots[mount.slot].yaw + mount.yaw)
        released = at(moving, opening * cos(yaw), opening * sin(yaw))
        report.test(released, fixed[closest], f"release {mount.slot} / {closest}")
        report.travel_mm[f"{mount.slot} release margin"] = distance - opening
        if distance - opening < cfg.processes[process].clearance_loose_mm:
            raise Rejected(f"{mount.name}: insufficient space to release near {closest}")


def _frame_joints(
    cfg: Specs,
    parts: dict[str, PartArtifact],
    placements: Layout,
    fixed: dict[str, b.Solid],
    report: AssemblyReport,
) -> None:
    floor = -cfg.frame.machine.levels_z_mm.deck_top_z
    for ix in (0, 1):
        for iy in (0, 1):
            name = f"foot_{ix}_{iy}"
            report.seat(fixed[name], fixed[f"post_{ix}_{iy}"], name + " / post")
            if abs(fixed[name].bounding_box().min.Z - floor) > 1e-5:
                raise Rejected(f"{name} is not on the bench")
    for name, obj in fixed.items():
        if not name.startswith("foot_") and obj.bounding_box().min.Z <= floor:
            raise Rejected(f"{name} fouls bench")
    report.travel_mm["controller to bench"] = fixed["controller"].bounding_box().min.Z - floor
    deck = fixed["deck_plate_1"]
    for i in range(6):
        report.seat(deck, fixed[f"spacer_{i}"], f"deck support {i}")
        report.seat(fixed[f"spacer_{i}"], fixed[f"ledge_{i // 3}"], f"deck spacer on ledge {i}")
    for name in GROUPS["phone_clamp"]:
        for mount in placements[name]:
            # Prove contact on each ear next to its own fastener. This also detects
            # accidental mounting over a vent, which global minimum distance misses.
            rail_part = fixed[mount.name]
            gap = abs(rail_part.bounding_box().min.Z - deck.bounding_box().max.Z)
            if gap > 1e-5:
                raise Rejected(f"floating clamp {mount.name}")
            station = next(s for s in cfg.frame.phone_slots.layout if s.slot_id == mount.slot)
            for i, hole in enumerate(parts[name].holes):
                x, y, _ = hole.point
                samples = [slot_xy(station, (x + dx, y + dy)) for dx, dy in pattern(8, 8)]
                if not any(
                    rail_part.is_inside((u, v, 0.1)) and deck.is_inside((u, v, -0.1))
                    for u, v in samples
                ):
                    raise Rejected(f"unsupported ear {mount.name}")
                report.seats_mm[f"{mount.name} ear {i}"] = gap
    fan = cfg.cots.cooling_fan_120
    for i, (x, y) in enumerate(fans(cfg)):
        bars = placements["fan_mount"][2 * i : 2 * i + 2]
        holes = []
        for bar in bars:
            for h in parts["fan_mount"].holes:
                if h.name.startswith("fan"):
                    holes.append((bar.offset[0] + h.point[0], bar.offset[1] + h.point[1], 0.0))
            rail = min(
                (k for k in fixed if k.startswith("fan_rail_")),
                key=lambda k: abs(fixed[k].bounding_box().center().Y - bar.offset[1]),
            )
            report.seat(fixed[bar.name], fixed[rail], bar.name)
        target = [(x + dx, y + dy, 0.0) for dx, dy in pattern(fan.hole_pitch_mm, fan.hole_pitch_mm)]
        report.alignment_mm[f"fan {i}"] = aligned(sorted(holes), sorted(target), "fan pattern")
    for i in (0, 1):
        drive = placements["nema17_corner_mount"][i].name
        report.seat(fixed[drive], fixed[f"motor_{i}"], f"motor flange {i}")
        report.seat(fixed[f"drive_{i}"], fixed[f"motor_{i}"], f"drive shaft {i}")
        prefix = f"idler_{i}_"
        support = placements["idler_corner_mount"][i].name
        report.seat(fixed[support], fixed[prefix + "axle"], f"axle head {i}")
        for label in ("washer", "base", "lower", "spacer", "upper", "shim", "nut"):
            report.seat(fixed[support], fixed[prefix + label], prefix + label)
            support = prefix + label
        for j, label in enumerate(("lower", "upper")):
            belt = fixed[prefix + label].bounding_box().center().Z
            expected = guide_height(cfg) + (2 * j - 1) * cfg.frame.machine.motion.belt_half_pitch_mm
            report.alignment_mm[prefix + label] = aligned(
                [(0, 0, belt)], [(0, 0, expected)], "belt plane"
            )
            if j == i:
                hub = fixed[f"drive_{i}"].bounding_box().min.Z
                track = hub + cfg.cots.gt2_drive_pulley.belt_centre_from_base_mm
                report.alignment_mm[f"drive_{i}"] = aligned(
                    [(0, 0, track)], [(0, 0, belt)], "belt plane"
                )
        for name in ("nema17_corner_mount", "idler_corner_mount"):
            mount = placements[name][i]
            for j in range(2):
                pillar = f"{mount.name}_pillar_{j}"
                report.seat(fixed[mount.name], fixed[pillar], pillar)
                report.seat(fixed[pillar], fixed[f"upper_{i}"], pillar + " / rail")
        bracket = placements["control_box_bracket"][i]
        for seat in ("controller", "lower_1", "middle_1"):
            report.seat(fixed[bracket.name], fixed[seat], bracket.name + " / " + seat)
        for clip in placements["cable_clip_2020"][i * 3 : i * 3 + 3]:
            report.seat(fixed[clip.name], fixed[f"lower_{i}"], clip.name)
    pitch = box_rail_pitch(cfg)
    z = [h.point[2] for h in parts["control_box_bracket"].holes if h.name == "rail"]
    aligned([(0, 0, max(z) - min(z))], [(0, 0, pitch)], "controller rail pitch")


def verify_machine(
    cfg: Specs,
    parts: dict[str, PartArtifact],
    placements: Layout,
    process: str,
    *,
    scene: dict[str, b.Solid] | None = None,
) -> AssemblyReport:
    report = AssemblyReport()
    installed = {k for k, p in parts.items() if p.anchor}
    if installed != set(placements) or any(not mounts for mounts in placements.values()):
        raise Rejected("missing or orphaned mount")
    required = layout(cfg)
    for key in installed:
        expected = [(m.name, m.slot) for m in required[key]]
        if [(m.name, m.slot) for m in placements[key]] != expected:
            raise Rejected(f"missing or duplicate {key} instance")
        if parts[key].anchor == "carriage" and placements[key] != required[key]:
            raise Rejected(f"unexpected carriage offset for {key}")
    roots = stations(cfg)
    fixed = static_stock(cfg, placements)
    slot_assembly(cfg, parts, fixed, report)
    for key, mounts in placements.items():
        if parts[key].anchor == "carriage":
            continue
        for index, mount in enumerate(mounts):
            if mount.name in fixed:
                raise Rejected(f"duplicate instance {mount.name}")
            root = roots[mount.slot] if mount.slot else Mount("frame")
            fixed[mount.name] = root.apply(mount.apply(parts[key].solid))
            for label, insert in parts[key].inserts.items():
                name = f"{mount.name}_{label}"
                fixed[name] = root.apply(mount.apply(insert))
                other = f"{mount.slot}_body" if mount.slot else f"fan_{index // 2}"
                report.seat(fixed[mount.name], fixed[name], name + " / pocket")
                report.seat(fixed[other], fixed[name], name + " / " + other)
    for solid in fixed.values():
        require_solid(solid)
    pairs(fixed, report)
    _release(cfg, process, placements["phone_clamp_slider"], fixed, report)
    _frame_joints(cfg, parts, placements, fixed, report)
    sentry_assembly(cfg, placements, fixed, report)
    head = head_assembly(cfg, parts, process, report)
    neutral = _travel(cfg, process, head, fixed, report)
    if scene is not None:
        scene.update(fixed)
        scene.update(neutral)
    return report
