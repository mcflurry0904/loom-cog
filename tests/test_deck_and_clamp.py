from collections import Counter

import ezdxf
import pytest
from ezdxf import bbox

from loom_cog import cots
from loom_cog.checks import aligned, clearance, inspect
from loom_cog.exporters.single import write_dxf
from loom_cog.parts.deck_plate import deck_plate, slot_xy
from loom_cog.parts.fan_mount import fan_mount
from loom_cog.parts.phone_clamp import mount_points, phone_clamp
from loom_cog.primitives import at, cylinder, pattern
from loom_cog.specs import DEFAULT_PRINT, DEFAULT_SHEET


@pytest.fixture(scope="session")
def deck(cfg):
    return deck_plate(cfg)


@pytest.mark.parametrize("process", [DEFAULT_PRINT, "taobao_sla_tough_8200"])
def test_seated_pair(cfg, process):
    for phone in cfg.phones.values():
        left, right = phone_clamp(cfg, process, phone)
        for part in (left, right):
            report = inspect(part, cfg)
            assert set(report.intersections_mm3) == {
                "air",
                "screen",
                "body",
                "camera_bump",
                "button_0",
                "usb_c",
            }
            assert not any(report.intersections_mm3.values())
            assert min(report.walls_mm.values()) >= 2.8
            # Socket head and vertical bit path must be installable with the phone in place.
            bolt = cfg.cots.fasteners["m4"]
            for hole in part.holes:
                x, y, _ = hole.point
                head = at(
                    cylinder(bolt.head_diameter_mm, 30),
                    x,
                    y,
                    -cfg.cots.silicone_pad.compression_allowance_mm,
                )
                assert clearance(head, part.solid, "tool clearance") == 0
                for zone in part.keepouts.values():
                    assert clearance(head, zone, "tool clearance") == 0
        assert clearance(right.solid, left.solid, "pair") == 0
        assert clearance(right.solid, at(left.solid, x=90), "column") == 0
        assert clearance(right.solid, at(left.solid, y=-180), "row") == 0
        assert clearance(right.solid, at(cots.phone_body(phone), x=90), "next body") == 0
        # Release the slider from mid-slot to its outward stop. The fixed
        # datum rail of the next station must still accept its own phone.
        released = at(right.solid, x=cfg.features.clamp_travel_mm / 2)
        assert clearance(released, at(left.solid, x=90), "released / next datum") == 0
        assert clearance(released, at(cots.phone_body(phone), x=90), "released / next body") == 0


def test_deck_alignment(cfg, deck):
    report = inspect(deck, cfg)
    assert report.bbox_size_mm == (460, 460, 3)
    assert len(deck.holes) == 38 and len(deck.keepouts) == 8
    assert not any(report.intersections_mm3.values())
    pair = phone_clamp(cfg)
    expected = [
        (*slot_xy(station, (h.point[0], h.point[1])), 0.0)
        for station in cfg.frame.phone_slots.layout
        for rail in pair
        for h in rail.holes
    ]
    assert (
        aligned([(x, y, 0) for x, y, z in (h.point for h in deck.holes[:32])], expected, "M4") == 0
    )
    with pytest.raises(ValueError):
        deck_plate(cfg, DEFAULT_PRINT)


def test_exact_dxf(tmp_path, deck):
    path = tmp_path / "sheet.dxf"
    write_dxf(deck.solid, path)
    doc = ezdxf.readfile(path)
    model = doc.modelspace()
    assert doc.units == ezdxf.units.MM and not doc.audit().has_errors
    size = bbox.extents(model).size
    assert tuple(size) == pytest.approx((460, 460, 0))
    entities = Counter(e.dxftype() for e in model)
    assert entities == {"CIRCLE": 326, "ARC": 112, "LINE": 112}
    assert all(e.dxf.radius == pytest.approx(4) for e in model.query("CIRCLE"))
    ends = Counter()
    for e in model.query("LINE ARC"):
        pair = (e.dxf.start, e.dxf.end) if e.dxftype() == "LINE" else (e.start_point, e.end_point)
        ends.update(tuple(round(v, 6) for v in point) for point in pair)
    assert set(ends.values()) == {2}


def test_fan(cfg):
    mount = fan_mount(cfg)
    report = inspect(mount, cfg)
    assert report.intersections_mm3 == {"fan": 0, "rail": 0}
    installed = sorted(
        (h.point[0], y, 0) for h in mount.holes if "fan" in h.name for y in (-52.5, 52.5)
    )
    assert aligned(installed, [(x, y, 0) for x, y in pattern(105, 105)], "fan") == 0
    assert len([h for h in mount.holes if h.name.startswith("rail")]) == 2
    assert cfg.processes[DEFAULT_SHEET].sheet_thickness_mm == 3


def test_wide_phone_installation_limits(cfg):
    wide = cfg.phones["phones/phone_standard_67.yaml"]
    for sliding in (True, False):
        assert mount_points(cfg, cfg.phone, sliding) == mount_points(cfg, wide, sliding)
    oversized = wide.model_copy(update={"body": wide.body.model_copy(update={"width_mm": 79})})
    with pytest.raises(ValueError, match="driver clearance"):
        mount_points(cfg, oversized, True)
