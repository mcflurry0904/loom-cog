from collections import Counter
from itertools import product

import build123d as b
import ezdxf
import pytest
from ezdxf import bbox

from loom_cog.assemblies import AssemblyReport
from loom_cog.assemblies.vise import installed, verify_phone
from loom_cog.checks import aligned, clearance, inspect
from loom_cog.exporters.single import write_dxf
from loom_cog.parts.deck_plate import deck_plate, slot_xy
from loom_cog.parts.fan_mount import fan_mount
from loom_cog.parts.phone_vise import BASE, JAW_X, JAW_Y, offsets, phone_vise
from loom_cog.primitives import at, pattern, plate
from loom_cog.specs import DEFAULT_PRINT, DEFAULT_SHEET


@pytest.fixture(scope="session")
def deck(cfg):
    return deck_plate(cfg)


MODELS = {
    "iphone_16_pro": (71.5, 149.6, 8.25, 9, (1.44,) * 4),
    "android_budget_67": (76.5, 168, 8.9, 5, (3.2, 2.6, 7.8, 2.6)),
    "android_flagship_63": (71.2, 152.3, 8.1, 7.5, (1.38,) * 4),
    "legacy_compact_16_9": (68, 138, 9.5, 3, (13, 3, 14, 3)),
}


@pytest.fixture(scope="module")
def kit(cfg):
    return {part.part_id: part for part in phone_vise(cfg)}


@pytest.mark.parametrize("process", [DEFAULT_PRINT, "taobao_sla_tough_8200"])
def test_printable(cfg, process):
    for part in phone_vise(cfg, process):
        result = inspect(part, cfg)
        assert result.mass_g > 0 and result.max_hole_error_mm < 1e-6
        assert min(result.walls_mm.values()) >= cfg.processes[process].min_wall_mm


@pytest.mark.parametrize("model", MODELS)
def test_vise_phone(cfg, kit, model):
    phone = cfg.phones[f"phones/{model}.yaml"]
    assert not phone.verified and phone.source == "nominal"
    b, s = phone.body, phone.screen_keepout
    assert (
        b.width_mm,
        b.height_mm,
        b.thickness_mm,
        b.corner_radius_mm,
        (s.margin_top_mm, s.margin_right_mm, s.margin_bottom_mm, s.margin_left_mm),
    ) == MODELS[model]
    report = AssemblyReport()
    for opened in (False, True):
        verify_phone(cfg, kit, phone, report, opened)
        tag = f"{model} {'open' if opened else 'closed'}"
        assert all(
            report.booleans_mm3[f"{tag} / {zone}"] == 0.0
            for zone in ("screen", "body", "button_0", "camera_bump", "usb_c", "air")
        )
    assert not any(report.booleans_mm3.values())
    assert len(report.seats_mm) == 16


@pytest.mark.parametrize("w,h,t", list(product((66.0, 80.0), (135.0, 172.0), (7.4, 10.5))))
def test_envelope(cfg, kit, w, h, t):
    phone = cfg.phone.model_copy(
        update={
            "body": cfg.phone.body.model_copy(
                update={"width_mm": w, "height_mm": h, "thickness_mm": t}
            )
        }
    )
    ceiling = at(plate(180, 260, 20), z=11.5)
    report = AssemblyReport()
    for opened in (False, True):
        verify_phone(cfg, kit, phone, report, opened)
        shapes = installed(cfg, kit, phone, opened)
        for key, shape in shapes.items():
            assert clearance(shape, ceiling, key) == 0
        pos = offsets(cfg, phone, opened=opened)
        assert pos["phone"] == (0, h / 2 - 86, 4.5)
        assert pos[JAW_X][0] - pos[BASE][0] == (81.5 if opened else w)
        assert pos[JAW_Y][1] - pos[BASE][1] == (174 if opened else h)
    assert not any(report.booleans_mm3.values())


def test_bad_button_and_size(cfg, kit):
    # The earlier nominal 67 template reserves Y=74..134, including the upper pad.
    with pytest.raises(ValueError, match="button_0"):
        verify_phone(cfg, kit, cfg.phones["phones/matrix_67.yaml"], AssemblyReport())
    for field, value in (("width_mm", 80.01), ("height_mm", 134.9), ("thickness_mm", 7.39)):
        oversized = cfg.phone.model_copy(
            update={"body": cfg.phone.body.model_copy(update={field: value})}
        )
        with pytest.raises(ValueError, match="capacity"):
            offsets(cfg, oversized)


def test_deck_alignment(cfg, deck, kit):
    report = inspect(deck, cfg)
    assert report.bbox_size_mm == (460, 460, 3)
    assert len(deck.holes) == 58 and len(deck.keepouts) == 8
    assert not any(report.intersections_mm3.values())
    for station in cfg.frame.phone_slots.layout:
        expected = [
            (*slot_xy(station, (x - 36.5, y - 86)), 0.0)
            for hole in kit[BASE].holes
            if hole.name.startswith("base M4")
            for x, y, z in [hole.point]
        ]
        assert (
            aligned(
                [
                    (h.point[0], h.point[1], 0.0)
                    for h in deck.holes
                    if h.name.startswith(station.slot_id + " base")
                ],
                expected,
                "datum",
            )
            == 0
        )
    assert [(h.point[0], h.point[1]) for h in deck.holes if h.name == "stiffener M5"] == [
        (x, -204) for x in (73, 179, 285, 391)
    ]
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
    assert entities["CIRCLE"] >= 304
    assert entities["ARC"] == entities["LINE"] == 4 + 56 * 4 + 6 * 2
    radii = Counter(round(e.dxf.radius, 4) for e in model.query("CIRCLE"))
    assert radii == {4.0: entities["CIRCLE"] - 4, 2.6: 4}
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


@pytest.mark.parametrize("w,h,opened", [(66, 135, False), (80, 172, False), (66, 135, True)])
def test_extreme_deck_fits(cfg, kit, deck, w, h, opened):
    phone = cfg.phone.model_copy(
        update={"body": cfg.phone.body.model_copy(update={"width_mm": w, "height_mm": h})}
    )
    station = cfg.frame.phone_slots.layout[0]
    active = [
        at(shape, *station.xy)
        for shape in installed(cfg, kit, phone, opened).values()
        if shape.bounding_box().min.Z < 0
    ]
    assert len(active) == 9
    assert clearance(b.Compound(active), deck.solid, "knobs, nuts and runners in deck tracks") == 0
