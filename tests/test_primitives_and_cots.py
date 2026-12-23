from math import pi, radians, tan

import build123d as b
import pytest

from loom_cog import cots
from loom_cog.primitives import at, cut, cylinder, gusset, plate, slot, window


def assert_solid(s, dims):
    assert s.is_valid() and len(s.solids()) == 1 and s.volume > 0
    assert tuple(s.bounding_box().size) == pytest.approx(dims, abs=1e-5)


@pytest.mark.parametrize("size", ["m3", "m4", "m5"])
def test_tools(tools, size):
    bolt = tools.specs.cots.fasteners[size]
    p = tools.process
    d = bolt.nominal_diameter_mm + p.hole_diameter_offset_mm
    bore = tools.bore(size, 10)
    assert_solid(bore, (d, d, 10))
    assert bore.volume == pytest.approx(pi * d * d * 2.5)
    for tapered in (False, True):
        recess = tools.recessed(size, 10, tapered=tapered)
        head = bolt.head_diameter_mm + 2 * p.clearance_normal_mm
        assert_solid(recess, (head, head, 10))
        assert recess.volume > bore.volume
    with pytest.raises(ValueError, match="floor"):
        tools.recessed(size, 4)
    trap = tools.nut_trap(size)
    across = bolt.nut_across_flats_mm + 2 * p.clearance_tight_mm
    assert_solid(trap, (2 * across / 3**0.5, across, bolt.nut_thickness_mm + p.clearance_tight_mm))
    w = bolt.nominal_diameter_mm + p.slot_width_offset_mm
    assert_solid(tools.adjust(size, 10, 90), (w, w + 5, 10))


def test_key_and_other_features(tools):
    assert_solid(tools.key(16), (16, 5.8, 1.8))
    assert_solid(tools.pad_pocket(10, 20), (10, 20, 0.8))
    assert_solid(window(15, 12, 6, 2), (15, 12, 6))
    rib = gusset(20, 25, 4, 1.6)
    assert rib.is_valid() and 0 < rib.volume < 20 * 25 * 2
    rail = cots.extrusion_2020(tools.specs.cots, 60).rotate(b.Axis.Y, 90)
    assert_solid(rail, (60, 20, 20))
    assert rail.intersect(at(tools.key(16), x=30, z=10)) is None
    with pytest.raises(ValueError):
        cut(plate(10, 10, 10), plate(1, 20, 10))
    for fn in (lambda: plate(-1, 1, 1), lambda: cylinder(5, 0), lambda: slot(5, -1, 2)):
        with pytest.raises(ValueError):
            fn()


def test_phone(cfg):
    p = cfg.phones["phones/matrix_67.yaml"]
    assert_solid(cots.phone_body(p), (72, 160, 8.2))
    zones = cots.phone_keepouts(p, cfg.features.pad_lift_mm)
    assert len(zones) == 5
    assert_solid(zones["screen"], (67, 153, 15))
    assert_solid(zones["camera_bump"], (34, 40, 3.2))
    assert_solid(zones["button_0"], (5.5, 60, 8.2))
    assert_solid(zones["usb_c"], (14, 14, 26))
    assert_solid(zones["air"], (48, 104, 4.5))
    assert zones["camera_bump"].bounding_box().min.Z == pytest.approx(-3.2)
    assert zones["usb_c"].bounding_box().min.Y == pytest.approx(-94)
    assert zones["button_0"].bounding_box().min.X == pytest.approx(36)


def test_motion(cfg):
    c = cfg.cots
    assert_solid(cots.solenoid(c), (20, 16, 30))
    assert_solid(cots.plunger_sweep(c), (7, 7, 36))
    assert_solid(cots.camera(c.hand_camera_uvc), (38, 38, 23.6))
    assert_solid(cots.camera(c.sentry_camera_4k), (41, 41, 48))
    for cam in (c.hand_camera_uvc, c.sentry_camera_4k):
        d = 200 * tan(radians(cam.fov_half_angle_deg))
        assert_solid(cots.fov(cam, 100), (d, d, 100))
        with pytest.raises(ValueError):
            cots.fov(cam, 0)
    assert_solid(cots.fan_120(c), (120, 120, 25))
    assert_solid(cots.mgn12h(c), (45.4, 27, 10))
    assert_solid(cots.nema17(c), (42.3, 42.3, 64))
    assert_solid(cots.idler(c), (18, 18, 8.5))
    with pytest.raises(ValueError, match="invalid sleeve"):
        cots.sleeve(5, 6, 1)
    assert_solid(cots.control_box(c), (95, 150, 110))
