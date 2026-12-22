from itertools import combinations
from math import hypot, radians, tan

import pytest

from loom_cog.checks import aligned, clearance, inspect
from loom_cog.parts.gantry_and_enclosure_kit import drive_levels, gantry_and_enclosure_kit
from loom_cog.parts.sentry_boom_kit import datums, optics, sentry_boom_kit
from loom_cog.parts.z_head_carriage import Head, z_head_carriage
from loom_cog.primitives import pattern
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
        ("coil carrier", "camera root", "strain relief"), motion[1:4], strict=True
    ):

        def face_points(artifact, name):
            return sorted((h.point[0], 0, h.point[2]) for h in artifact.holes if h.name == name)

        aligned(face_points(plate, label), face_points(part, "backplate"), label)


def test_sentry_coverage(cfg):
    base, corner, stage = datums(cfg)
    assert base[:2] == corner[:2] == (200, 66)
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
