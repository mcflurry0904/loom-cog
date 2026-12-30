from itertools import combinations
from math import hypot, radians, tan

import pytest

from loom_cog import cots
from loom_cog.assemblies import AssemblyReport, pairs
from loom_cog.checks import aligned, clearance, inspect
from loom_cog.parts.gantry_and_enclosure_kit import drive_levels, gantry_and_enclosure_kit
from loom_cog.parts.sentry_boom_kit import datums, optics, sentry_boom_kit
from loom_cog.parts.z_head_carriage import Head, z_head_carriage
from loom_cog.primitives import at, pattern
from loom_cog.specs import DEFAULT_PRINT


@pytest.fixture(scope="module")
def motion(cfg):
    return z_head_carriage(cfg) + sentry_boom_kit(cfg) + gantry_and_enclosure_kit(cfg)


@pytest.mark.parametrize("i", range(11))
def test_motion_gates(cfg, motion, i):
    part = motion[i]
    assert part.hardware and part.keepouts
    report = inspect(part, cfg)
    assert report.mass_g > 0 and report.unit_price_cny > 0
    assert min(report.walls_mm.values()) >= cfg.processes[part.process].structural_wall_mm - 1e-6
    assert report.max_hole_error_mm < 1e-6
    assert not any(report.intersections_mm3.values())


def test_resin_variant(cfg):
    name = "taobao_sla_tough_8200"
    for builder in (z_head_carriage, sentry_boom_kit, gantry_and_enclosure_kit):
        for part in builder(cfg, name):
            assert inspect(part, cfg).volume_mm3 > 0


def test_pitch_contracts(motion):
    for label, pitch in (("MGN12H", 20), ("NEMA17", 31), ("hand UVC", 34), ("4K UVC", 34)):
        holes = [h for p in motion for h in p.holes if h.name == label]
        assert len(holes) == 4
        points = [(x, y if h.axis == "Z" else z) for h in holes for x, y, z in [h.point]]
        cx = sum(x for x, _ in points) / 4
        cy = sum(y for _, y in points) / 4
        aligned(
            [(x - cx, y - cy, 0) for x, y in sorted(points)],
            [(x, y, 0) for x, y in pattern(pitch, pitch)],
            label,
        )


def test_z_stack(cfg, motion):
    for left, right in combinations(motion[:4], 2):
        assert clearance(left.solid, right.solid, "stack") == 0
    h = Head(cfg, DEFAULT_PRINT)
    zones = h.envelopes()
    assert zones["stroke"].bounding_box().min.Z == pytest.approx(h.screen_z)
    assert zones["coil"].bounding_box().min.Z - h.screen_z == pytest.approx(36)
    for name, body in zones.items():
        if name != "hand_fov":
            assert clearance(body, zones["hand_fov"], name) == 0
    plate = motion[0]
    for label, part in zip(
        ("coil carrier", "camera root", "camera root"), motion[1:4], strict=True
    ):

        def face_points(artifact, name):
            return sorted((h.point[0], 0, h.point[2]) for h in artifact.holes if h.name == name)

        aligned(face_points(plate, label), face_points(part, "backplate"), label)


def test_camera_mount_and_actuator_access(cfg, motion):
    from loom_cog.assemblies import AssemblyReport, head_assembly
    from loom_cog.primitives import at

    back, coil, tray, anchor = motion[:4]
    assert len(back.holes) == 14
    assert not any(hole.name == "strain relief" for hole in back.holes)
    assert len([w for w in back.walls if w.name.startswith("longitudinal rib")]) == 2
    report = AssemblyReport()
    solids = head_assembly(cfg, {p.part_id: p for p in motion[:4]}, DEFAULT_PRINT, report)
    assert len(tray.inserts) == 4
    assert all(spacer.distance_to(solids["hand"]) == 0 for spacer in tray.inserts.values())
    assert report.alignment_mm["hand spacers"] == pytest.approx(0)
    for i in (0, 1):
        for name in ("nut", "washer"):
            obj = anchor.inserts[f"{name}_{i}"]
            assert obj.distance_to(solids["GT2 -1"]) >= 3
        for name in ("screw", "washer"):
            for sign in (-1, 1):
                body = at(coil.inserts[f"{name}_{i}"], z=sign * cfg.features.adjustment_mm / 2)
                assert clearance(body, back.solid, "adjustment window") == 0
                assert clearance(body, coil.solid, "adjustment slot") == 0


def test_blocked_adjustment_window_and_stylus_limit(cfg, motion):
    from dataclasses import replace

    from loom_cog.checks import Rejected
    from loom_cog.primitives import at, join, plate
    from loom_cog.specs import Specs

    # A ledge near the upper endpoint clears the neutral-position washer.
    h = Head(cfg, DEFAULT_PRINT)
    back = motion[0]
    tab = at(plate(4, cfg.features.faceplate_mm, 6), 6, 14, h.coil_z + 5)
    blocked = replace(back, solid=join(back.solid, tab))
    assert clearance(blocked.solid, motion[1].inserts["washer_1"], "neutral") == 0
    with pytest.raises(Rejected, match="actuator access"):
        inspect(blocked, cfg)

    data = cfg.model_dump()
    coil = data["cots"]["solenoid_actuator"]
    coil["stylus_compliance_mm"] = cfg.vise.min_stylus_compliance_mm
    assert Specs.model_validate(data).vise.min_stylus_compliance_mm == pytest.approx(4.1)
    coil["stylus_compliance_mm"] -= 0.01
    with pytest.raises(ValueError, match="stylus compliance"):
        Specs.model_validate(data)


def test_sentry_coverage(cfg):
    base, corner, stage = datums(cfg)
    assert base[:2] == corner[:2] == (200, 80)
    assert stage[:2] == (200, -200)
    height = optics(cfg)["sentry_fov"].bounding_box().max.Z
    assert height == pytest.approx(460)
    p = cfg.phone.body
    radius = (height - p.thickness_mm - cfg.features.pad_lift_mm) * tan(
        radians(cfg.cots.sentry_camera_4k.fov_half_angle_deg)
    )
    for pos in cfg.frame.phone_slots.layout:
        for x, y in pattern(p.width_mm, p.height_mm):
            assert hypot(pos.xy[0] + x - stage[0], pos.xy[1] + y - stage[1]) < radius
    assert drive_levels(cfg) == (43, 87)


def test_tensioner_stack(cfg, motion):
    saddle = next(p for p in motion if p.part_id == "idler_corner_mount")
    stack = cots.IdlerStack(cfg)
    assert (stack.base, stack.between) == (3.75, 35.5)
    parts = stack.bodies()
    for i, name in enumerate(("lower", "upper")):
        assert parts[name].bounding_box().center().Z == pytest.approx(15 + 44 * i)
    half = cfg.features.tensioner_travel_mm / 2
    for y in (-half, 0, half):
        moved = {
            key: at(body, cfg.frame.machine.motion.motor_spindle_x_mm, y)
            for key, body in parts.items()
        }
        for i in (0, 1):
            nut = saddle.inserts[f"tension_nut_{i}"]
            screw = at(saddle.inserts[f"tension_screw_{i}"], y=y)
            assert nut.distance_to(saddle.solid) == pytest.approx(0)
            assert screw.distance_to(nut) == pytest.approx(0)
            assert screw.distance_to(moved["axle"]) == pytest.approx(0)
            assert screw.bounding_box().min.Y < nut.bounding_box().min.Y
            assert screw.bounding_box().max.Y > nut.bounding_box().max.Y
            moved[f"screw_{i}"] = screw
            moved[f"nut_{i}"] = nut
        report = AssemblyReport()
        pairs({"saddle": saddle.solid, **moved}, report)
        assert not any(report.booleans_mm3.values())


@pytest.mark.parametrize("length", [12.0, 40.0])
def test_tension_screws_must_engage_without_protruding(cfg, length):
    idler = cfg.cots.gt2_idler_pulley.model_copy(update={"tension_screw_length_mm": length})
    c = cfg.cots.model_copy(update={"gt2_idler_pulley": idler})
    with pytest.raises(ValueError, match="tension screw"):
        gantry_and_enclosure_kit(cfg.model_copy(update={"cots": c}))


def test_drive_cheek_is_on_print_bed_only(cfg, motion):
    for saddle in (p for p in motion if p.part_id in ("idler_corner_mount", "nema17_corner_mount")):
        # At a section below the shelf, the diagonal web must start on -Y;
        # there must be no loose bridge to form a matching web on the last layer.
        s = saddle.solid
        edge = s.bounding_box().min.Y
        t = cfg.features.heavy_plate_mm
        assert s.is_inside((3 * t, edge + t / 2, -drive_levels(cfg)[0]))
        assert not s.is_inside((3 * t, -edge - t / 2, -drive_levels(cfg)[0]))
        assert max(face.area for face in s.faces() if abs(face.center().Y - edge) < 1e-6) > (
            max(face.area for face in s.faces() if abs(face.center().Y + edge) < 1e-6)
        )


def test_short_axle_and_motor_shaft(cfg):
    c = cfg.cots
    axle = c.gt2_idler_pulley.model_copy(update={"axle_length_mm": 60})
    motor = c.stepper_nema17.model_copy(update={"shaft_length_mm": 16})
    stock = c.model_copy(update={"gt2_idler_pulley": axle, "stepper_nema17": motor})
    bad = cfg.model_copy(update={"cots": stock})
    with pytest.raises(ValueError, match="too short"):
        cots.IdlerStack(bad).bodies()
    with pytest.raises(ValueError, match="motor shaft"):
        cots.drive_pulley(bad)
