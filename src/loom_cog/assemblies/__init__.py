"""Deterministic assembly checks against purchased geometry and machine datums."""

from dataclasses import dataclass, field
from itertools import combinations
from math import radians, tan

import build123d as b

from loom_cog import cots
from loom_cog.checks import Rejected, aligned, clearance, require_solid
from loom_cog.model import PartArtifact
from loom_cog.parts import GROUPS
from loom_cog.parts.deck_plate import slot_xy, stiffener_points, supports
from loom_cog.parts.sentry_boom_kit import datums, optics
from loom_cog.parts.wiring_kit import CLIP, RACK
from loom_cog.parts.z_head_carriage import Head
from loom_cog.primitives import at, cylinder, pattern, plate
from loom_cog.specs import Specs

from .layout import Layout, Mount, guide_height, layout, stations
from .stock import corner_joints, cross_beam, static_stock
from .vise import check_seats, slot_assembly
from .wiring import flat, stationary


@dataclass
class AssemblyReport:
    pair_count: int = 0
    booleans_mm3: dict[str, float] = field(default_factory=dict)
    alignment_mm: dict[str, float] = field(default_factory=dict)
    seats_mm: dict[str, float] = field(default_factory=dict)
    travel_mm: dict[str, float] = field(default_factory=dict)

    def test(self, a: b.Solid | b.Compound, b_: b.Solid, label: str) -> None:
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


def _head_hardware(h: Head, solids: dict[str, b.Solid], report: AssemblyReport) -> None:
    cfg, c = h.specs, h.specs.cots
    cam, hw = c.hand_camera_uvc, c.head_hardware
    pcb = solids["hand"].bounding_box().max.Z
    tray = solids["hand_cam_bracket"]
    report.alignment_mm["hand mount face"] = aligned(
        [h.mount_face(tray)], [(*h.light[:2], pcb + cam.standoff_mm)], "hand PCB face"
    )
    pitch = cam.mounting_hole_pitch_mm
    centres = []
    for i, (x, dy) in enumerate(pattern(pitch, pitch)):
        spacer = solids[f"hand_cam_bracket_spacer_{i}"]
        report.seat(spacer, solids["hand"], f"hand spacer {i} on PCB")
        report.seat(spacer, tray, f"hand spacer {i} on tray")
        box = spacer.bounding_box()
        centres.append((box.center().X, box.center().Y, box.min.Z))
    report.alignment_mm["hand spacers"] = aligned(
        centres, [(x, h.light[1] + dy, pcb) for x, dy in pattern(pitch, pitch)], "hand spacers"
    )
    for name, gauge in h.actuator_access().items():
        report.test(gauge, solids["z_carriage_plate"], name + " / window")
    for i in (0, 1):
        pad = solids[f"solenoid_mount_washer_{i}"]
        report.seat(pad, solids["solenoid_mount"], f"coil washer {i} on carrier")
        report.seat(pad, solids[f"solenoid_mount_screw_{i}"], f"coil washer {i} on screw")

        screw = solids[f"umbilical_anchor_screw_{i}"]
        washer = solids[f"umbilical_anchor_washer_{i}"]
        nut = solids[f"umbilical_anchor_nut_{i}"]
        report.seat(screw, tray, f"camera root {i} on bracket")
        report.seat(washer, solids["umbilical_anchor"], f"root washer {i} on anchor")
        report.seat(washer, nut, f"root washer {i} on nut")
        if screw.bounding_box().max.Y < nut.bounding_box().max.Y:
            raise Rejected("camera root bolt too short")
        gap = min(s.distance_to(solids["GT2 -1"]) for s in (washer, nut))
        report.travel_mm[f"camera root {i} to GT2"] = gap
        if gap < cfg.features.camera_root_gt2_clearance_mm:
            raise Rejected("camera root hardware blocks GT2 clamp")
        # Approach along the screw axis from both sides, with the camera already in place.
        centre = nut.bounding_box().center()
        obstacles = {k: s for k, s in solids.items() if s is not screw and s is not nut}
        for name, diameter, start_y, angle in (
            ("driver", hw.driver_outer_mm, screw.bounding_box().min.Y, 90),
            ("socket", hw.socket_outer_mm, nut.bounding_box().min.Y, -90),
        ):
            gauge = cylinder(diameter, tray.bounding_box().size.Y).rotate(b.Axis.X, angle)
            tool = at(gauge, centre.X, start_y, centre.Z)
            check_obstacles(f"root {i} {name}", tool, obstacles, report)


def head_assembly(
    cfg: Specs, parts: dict[str, PartArtifact], process: str, report: AssemblyReport
) -> dict[str, b.Solid]:
    h = Head(cfg, process)
    zones = h.envelopes()
    solids = {name: parts[name].solid for name in GROUPS["z_head_carriage"]}
    for key in GROUPS["z_head_carriage"]:
        for label, insert in parts[key].inserts.items():
            require_solid(insert)
            solids[f"{key}_{label}"] = insert
    report.travel_mm["minimum stylus compliance"] = cfg.vise.min_stylus_compliance_mm
    if cfg.cots.solenoid_actuator.stylus_compliance_mm < cfg.vise.min_stylus_compliance_mm:
        raise Rejected("insufficient stylus compliance")
    for name, zone in zones.items():
        if name != "hand_fov":
            report.test(zone, zones["hand_fov"], f"{name} / hand FOV")
    for name, solid in solids.items():
        for label, zone in zones.items():
            report.test(solid, zone, f"{name} / {label}")
    zones.pop("hand_fov")
    solids.update(zones)
    pairs(solids, report)
    _head_hardware(h, solids, report)
    plate_id = "z_carriage_plate"
    report.seat(solids[plate_id], solids["MGN12H"], "carriage on slide")
    report.seat(solids["solenoid_mount"], solids["coil"], "coil on saddle")
    for side in ("-1", "1"):
        report.seat(solids[plate_id], solids[f"GT2 {side}"], f"belt clamp {side}")
    for name, label in zip(
        GROUPS["z_head_carriage"][1:], ("coil carrier", "camera root", "camera root"), strict=True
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
    clearance_z = fov.bounding_box().max.Z - cfg.features.pad_lift_mm - cfg.vise.max_thickness_mm
    limit = clearance_z * tan(radians(cam.fov_half_angle_deg))
    for pos in cfg.frame.phone_slots.layout:
        for corner_xy in pattern(cfg.vise.max_width_mm, cfg.vise.max_height_mm):
            x, y = slot_xy(pos, corner_xy)
            if abs(x - stage[0]) > limit or abs(y - stage[1]) > limit / cam.sensor_aspect:
                raise Rejected(f"sentry coverage misses {pos.slot_id}")


def _travel(
    cfg: Specs,
    parts: dict[str, PartArtifact],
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
    # XY travel is interlocked to a retracted tip. Limit the descent per station.
    actuator = cfg.cots.solenoid_actuator
    moving["stroke"] = at(
        cylinder(actuator.stylus_tip_diameter_mm, actuator.stylus_total_extension_mm),
        z=guide_height(cfg) + h.screen_z + actuator.stroke_mm,
    )
    beam = cross_beam(cfg, h.beam_y)
    moving["X beam"] = beam.shape(cfg)
    rail = cfg.cots.linear_rail_mgn12h
    moving["guide"] = at(
        plate(rail.guide_length_mm, rail.rail_height_mm, rail.rail_width_mm),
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
    clip = layout(cfg, process)[CLIP][0]
    moving[clip.name] = at(clip.apply(parts[CLIP].solid), y=-y)
    y_only.add(clip.name)
    report.seat(moving[clip.name], moving["bridge 1"], "clip to bridge")
    gantry = {k: v for k, v in moving.items() if k in y_only}
    pairs(gantry, report)
    boxes = {name: s.bounding_box() for name, s in fixed.items()}
    mast_gaps = []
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
        if key in ("guide", "MGN12H", "z_carriage_plate", "X beam", "hand_cam_bracket"):
            # Measure the extreme pose against actual mast and rear gusset.
            for obstacle_name in ("mast", "mast_base_gusset_1"):
                gap = env.distance_to(fixed[obstacle_name])
                mast_gaps.append(gap)
                report.travel_mm[f"{key} sweep to {obstacle_name}"] = gap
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
    report.travel_mm["beam to mast"] = at(moving["X beam"], y=-a.y_min).distance_to(fixed["mast"])
    report.travel_mm["rear clearance"] = min(mast_gaps)
    if min(*mast_gaps, report.travel_mm["beam to mast"]) < 12:
        raise Rejected("insufficient beam-to-mast clearance")
    if report.travel_mm["MGN12H sweep to mast"] < 40:
        raise Rejected("insufficient carriage-to-mast clearance")
    return {key: at(s, 0 if key in y_only else x, y) for key, s in moving.items()}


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
    rack = fixed[RACK + "_1"]
    report.travel_mm["rack to bench"] = rack.bounding_box().min.Z - floor
    gap = fixed["switch"].bounding_box().min.X - fixed["psu"].bounding_box().max.X
    if gap < cfg.features.rack_terminal_gap_mm - 1e-6:
        raise Rejected("insufficient horizontal terminal clearance")
    report.travel_mm["PSU to switch"] = gap
    for label, rail, end, _, _ in corner_joints():
        for mate in (rail, end):
            report.seat(fixed[label], fixed[mate], f"{label} / {mate}")
    for seat in ("lower_1", "bottom_0", "psu", "switch"):
        report.seat(rack, fixed[seat], "rack / " + seat)
    for i in range(4):
        post = fixed[f"rack_post_{i}"]
        report.seat(post, rack, f"post {i} / rack")
        report.seat(post, fixed["perfboard"], f"post {i} / board")
    for label in ("grbl", "buck", "spark", "gateway"):
        report.seat(fixed["perfboard"], fixed[label], label + " / board")
    deck = fixed["deck_plate_1"]
    for i in (0, 1):
        pad = fixed[f"cross_pad_{i}"]
        report.seat(pad, fixed[f"cross_{i}"], f"cross pad {i} / beam")
        report.seat(pad, deck, f"cross pad {i} / deck")
    for i in range(6):
        report.seat(deck, fixed[f"spacer_{i}"], f"deck support {i}")
        report.seat(fixed[f"spacer_{i}"], fixed[f"ledge_{i // 3}"], f"deck spacer on ledge {i}")
    probes = []
    for i, (x, y) in enumerate(stiffener_points(cfg), start=len(supports(cfg))):
        spacer = fixed[f"spacer_{i}"]
        report.seat(deck, spacer, f"deck support {i}")
        report.seat(spacer, fixed["stiffener"], f"spacer {i} on stiffener")
        probes.append((x, y, 0.0))
    report.alignment_mm["stiffener M5"] = aligned(
        [
            (h.point[0], h.point[1], 0.0)
            for h in parts["deck_plate"].holes
            if h.name == "stiffener M5"
        ],
        probes,
        "stiffener M5",
    )
    for i in (0, 1):
        report.seat(fixed["stiffener"], fixed[f"ledge_{i}"], f"stiffener end {i}")
    check_seats(cfg, fixed, report)
    for i in (0, 1):
        drive = placements["nema17_corner_mount"][i].name
        report.seat(fixed[drive], fixed[f"motor_{i}"], f"motor flange {i}")
        report.seat(fixed[f"drive_{i}"], fixed[f"motor_{i}"], f"drive shaft {i}")
        prefix = f"idler_{i}_"
        support = placements["idler_corner_mount"][i].name
        report.seat(fixed[support], fixed[prefix + "axle"], f"axle head {i}")
        for side in (0, 1):
            nut = f"{support}_tension_nut_{side}"
            screw = f"{support}_tension_screw_{side}"
            report.seat(fixed[nut], fixed[support], nut + " / trap")
            report.seat(fixed[nut], fixed[screw], screw + " / thread")
            report.seat(fixed[screw], fixed[prefix + "axle"], screw + " / axle")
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
    required = layout(cfg, process)
    for key in installed:
        expected = [(m.name, m.slot) for m in required[key]]
        if [(m.name, m.slot) for m in placements[key]] != expected:
            raise Rejected(f"missing or duplicate {key} instance")
        if len({(m.slot, m.offset, m.yaw) for m in placements[key]}) != len(placements[key]):
            raise Rejected(f"collision: duplicate placement of {key}")
        if key in {RACK, CLIP} and placements[key] != required[key]:
            raise Rejected(f"unexpected mounting location {key}")
        if parts[key].anchor == "slot" and placements[key] != required[key]:
            raise Rejected(f"incorrect vise offset for {key}")
        if parts[key].anchor == "carriage" and placements[key] != required[key]:
            raise Rejected(f"unexpected carriage offset for {key}")
    roots = stations(cfg)
    fixed = static_stock(cfg, placements)
    slot_assembly(cfg, parts, fixed, report)
    for key, mounts in placements.items():
        if parts[key].anchor == "carriage" or key == CLIP:
            continue
        for mount in mounts:
            if mount.name in fixed:
                raise Rejected(f"duplicate instance {mount.name}")
            root = roots[mount.slot] if mount.slot else Mount("frame")
            fixed[mount.name] = root.apply(mount.apply(parts[key].solid))
            for label, insert in parts[key].inserts.items():
                name = f"{mount.name}_{label}"
                fixed[name] = root.apply(mount.apply(insert))
                if not mount.slot or not label.startswith("pad_"):
                    continue
                other = f"{mount.slot}_body"
                report.seat(fixed[mount.name], fixed[name], name + " / pocket")
                report.seat(fixed[other], fixed[name], name + " / " + other)
    for route in stationary(cfg, placements):
        # At the phone the moulded elbow and round pendant already model
        # the first three centreline segments down through the acrylic.
        fixed[route.label] = route.envelope(3 if route.label.endswith("_charge") else 0)
        report.travel_mm[route.label + " length"] = route.length
    for solid in fixed.values():
        require_solid(solid)
    pairs(fixed, report)
    _frame_joints(cfg, parts, placements, fixed, report)
    sentry_assembly(cfg, placements, fixed, report)
    head = head_assembly(cfg, parts, process, report)
    neutral = _travel(cfg, parts, process, head, fixed, report)
    x, y = cfg.frame.machine.work_area_mm.center
    ribbon = flat(cfg, process, x, -y).envelope()
    require_solid(ribbon)
    check_obstacles("flat", ribbon, {**neutral, **fixed}, report)
    report.seat(ribbon, fixed[RACK + "_1"], "loom tied to rack")
    check_route(cfg, process, neutral, fixed, report)
    if scene is not None:
        scene["umbilical_flat"] = ribbon
        scene.update(fixed)
        scene.update(neutral)
    return report


def check_obstacles(
    name: str, shape: b.Solid, obstacles: dict[str, b.Solid], report: AssemblyReport
) -> None:
    bb = shape.bounding_box()
    for label, obj in obstacles.items():
        box = obj.bounding_box()
        report.pair_count += 1
        if (
            box.max.X < bb.min.X
            or box.min.X > bb.max.X
            or box.max.Y < bb.min.Y
            or box.min.Y > bb.max.Y
            or box.max.Z < bb.min.Z
            or box.min.Z > bb.max.Z
        ):
            continue
        report.test(shape, obj, name + " / " + label)


def belt_envelopes(cfg: Specs, process: str) -> dict[str, b.Solid]:
    """Both belt planes, including the whole moving X run and both Y returns."""
    m, c = cfg.frame.machine, cfg.cots
    r, a = m.rails_mm, m.work_area_mm
    width = c.gt2_idler_pulley.belt_width_mm
    bridge = c.y_bridge
    # Cover both tangents between each outboard shaft and the inboard bridge.
    outside = (
        c.extrusion_2020.width_mm / 2
        + bridge.spacer_mm
        + m.motion.motor_spindle_x_mm
        + max(c.gt2_drive_pulley.outer_diameter_mm, c.gt2_idler_pulley.outer_flange_diameter_mm) / 2
    )
    inside = bridge.inboard_mm + bridge.width_mm / 2
    _, cy = a.center
    margin = max(bridge.depth_mm / 2, 2 * c.extrusion_2020.width_mm)
    runs = {}
    for level, sign in (("lower", -1), ("upper", 1)):
        bottom = guide_height(cfg) + sign * m.motion.belt_half_pitch_mm - width / 2
        runs[f"{level} X belt"] = at(
            plate(r.right - r.left + 2 * outside, a.y_max - a.y_min + 2 * margin, width),
            (r.left + r.right) / 2,
            cy + Head(cfg, process).beam_y,
            bottom,
        )
        for side, x, direction in (("left", r.left, -1), ("right", r.right, 1)):
            runs[f"{level} {side} Y belt"] = at(
                plate(outside + inside, r.front - r.back, width),
                x + direction * (outside - inside) / 2,
                -(r.front + r.back) / 2,
                bottom,
            )
    return runs


def check_route(
    cfg: Specs,
    process: str,
    neutral: dict[str, b.Solid],
    fixed: dict[str, b.Solid],
    report: AssemblyReport,
) -> None:
    m = cfg.frame.machine
    cx, cy = m.work_area_mm.center
    fov = optics(cfg)["sentry_fov"]
    ribbon = flat(cfg, process, cx, -cy)
    report.travel_mm["flat path length"] = ribbon.length
    belts = belt_envelopes(cfg, process)
    for name, belt in belts.items():
        report.test(neutral["umbilical_anchor"], belt, "anchor / " + name)
        report.test(neutral[CLIP + "_1"], belt, "clip / " + name)
    protected = at(plate(400, 400, 31), cx, cy)
    bounds: dict[str, list[b.BoundBox]] = {}
    for x, y in ((0, 0), (400, 0), (0, 400), (400, 400)):
        route = flat(cfg, process, x, y)
        if abs(route.length - ribbon.length) > 1e-6:
            raise Rejected("varying service loop length")
        items = route.solids()
        pose = {
            key: at(
                obj,
                0 if key.startswith(("X beam", "guide", "shoe", "bridge", CLIP)) else x - cx,
                -y - cy,
            )
            for key, obj in neutral.items()
        }
        harness = b.Compound(list(items.values()))
        tag = f"flat {x},{y}"
        report.test(harness, protected, tag + " / work")
        if y == 0:
            report.test(harness, fov, tag + " / parked sentry FOV")
            report.test(pose[CLIP + "_1"], fov, tag + " / clip parked FOV")
        for name, obj in items.items():
            check_obstacles(tag + " " + name, obj, pose, report)
            bounds.setdefault(name, []).append(obj.bounding_box())
    # Every endpoint and semicircle centre is affine over XY. Component-wise
    # extrema of each individual gauge occur on the four corners.
    for key, boxes in bounds.items():
        low = [min(tuple(box.min)[i] for box in boxes) for i in range(3)]
        high = [max(tuple(box.max)[i] for box in boxes) for i in range(3)]
        envelope = at(
            plate(*(b0 - a for a, b0 in zip(low, high, strict=True))),
            (high[0] + low[0]) / 2,
            (high[1] + low[1]) / 2,
            low[2],
        )
        check_obstacles("continuous " + key, envelope, fixed, report)
        report.test(envelope, protected, "continuous " + key + " / work")
        for name, belt in belts.items():
            report.test(envelope, belt, f"continuous {key} / {name}")
    for label in ("psu", "switch", "grbl", "buck", "gateway", "spark", "perfboard", RACK + "_1"):
        for n in range(1, 9):
            route_name = f"phone_{n:02d}_charge"
            report.test(fixed[route_name], fixed[label], route_name + " against " + label)
