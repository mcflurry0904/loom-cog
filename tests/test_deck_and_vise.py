from collections import Counter
from itertools import pairwise, product

import build123d as b
import ezdxf
import pytest
from ezdxf import bbox

from loom_cog.assemblies import AssemblyReport
from loom_cog.assemblies.layout import layout
from loom_cog.assemblies.vise import installed, verify_phone
from loom_cog.checks import aligned, clearance, inspect
from loom_cog.exporters.single import write_dxf
from loom_cog.parts.deck_plate import deck_plate, slot_xy, vent_window
from loom_cog.parts.phone_vise import BASE, JAW_X, JAW_Y, offsets, phone_vise
from loom_cog.primitives import at, plate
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


def test_base_washers(kit):
    hardware = kit[BASE].hardware
    assert hardware["M4 平垫圈（Ø9 mm，垫于亚克力底面与螺母之间防压裂）"] == 2
    assert hardware["M4×12 90° 沉头螺钉 + 六角螺母（永久安装）"] == 2


def test_vent_respects_sheet_clearance(cfg, deck):
    sheet = cfg.processes[DEFAULT_SHEET]
    wider = sheet.model_copy(update={"clearance_loose_mm": sheet.clearance_loose_mm + 0.2})
    profile = cfg.model_copy(update={"processes": {**cfg.processes, "wider": wider}})
    station = cfg.frame.phone_slots.layout[0]
    t = sheet.sheet_thickness_mm
    assert vent_window(profile, station, t, "wider").volume < vent_window(cfg, station, t).volume
    assert deck_plate(profile, "wider").solid.volume > deck.solid.volume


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
    assert len(report.seats_mm) == 17


@pytest.mark.parametrize("w,h,t", list(product((66.0, 80.0), (135.0, 172.0), (7.4, 10.5))))
def test_envelope(cfg, kit, w, h, t):
    phone = cfg.phone.model_copy(
        update={
            "body": cfg.phone.body.model_copy(
                update={"width_mm": w, "height_mm": h, "thickness_mm": t}
            )
        }
    )
    ceiling = at(plate(180, 260, 20), z=9.5)
    report = AssemblyReport()
    for opened in (False, True):
        verify_phone(cfg, kit, phone, report, opened)
        shapes = installed(cfg, kit, phone, opened)
        for key, shape in shapes.items():
            assert clearance(shape, ceiling, key) == 0
        pos = offsets(cfg, phone, opened=opened)
        assert pos[BASE] == (0, 0, 0)
        assert pos["phone"] == (w / 2 - 40, h / 2 - 86, 4.5)
        assert pos[JAW_X] == ((82 if opened else w) - 40, -86, 0)
        assert pos[JAW_Y] == (-4, (174 if opened else h) - 86, 0)
        assert sum(k.endswith("/knob") for k in shapes) == 2
        assert max(s.bounding_box().max.Z for s in shapes.values()) <= 9.5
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
    assert len(deck.holes) == 74 and len(deck.keepouts) == 8
    assert not any(report.intersections_mm3.values())
    for station in cfg.frame.phone_slots.layout:
        expected = [
            (*slot_xy(station, (x, y)), 0.0)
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
    assert entities["CIRCLE"] == 20
    assert entities["ARC"] == entities["LINE"] == 4 + 48 * 4 + 8 * 8 + 14 * 2
    radii = Counter(round(e.dxf.radius, 4) for e in model.query("CIRCLE"))
    assert radii == {2.6: 4, 2.1: 16}
    ends = Counter()
    for e in model.query("LINE ARC"):
        pair = (e.dxf.start, e.dxf.end) if e.dxftype() == "LINE" else (e.start_point, e.end_point)
        ends.update(tuple(round(v, 6) for v in point) for point in pair)
    assert set(ends.values()) == {2}


def test_web_guard(cfg, deck):
    from loom_cog.checks import Rejected, minimum_ligament
    from loom_cog.primitives import cut, cylinder

    top = deck.solid.faces().sort_by(b.Axis.Z)[-1]
    assert len(top.inner_wires()) == 90
    assert minimum_ligament(top, 6) == pytest.approx(6.35)
    for x in (9.999, 18.001):
        bad = cut(plate(52, 50, 3), cylinder(4, 3), at(cylinder(4, 3), x))
        with pytest.raises(Rejected, match="ligament"):
            minimum_ligament(bad.faces().sort_by(b.Axis.Z)[-1], 6)


def test_windows_and_cables(cfg, deck):
    from loom_cog.assemblies.wiring import stationary
    from loom_cog.parts.deck_plate import vent_window

    for station, route in zip(
        cfg.frame.phone_slots.layout, stationary(cfg, layout(cfg))[:8], strict=True
    ):
        vent = vent_window(cfg, station, 3)
        assert {
            round(edge.radius, 5) for edge in vent.edges() if edge.geom_type == b.GeomType.CIRCLE
        } == {4}
        assert vent.volume / 3 > 5000
        assert clearance(at(vent, *station.xy, -3), deck.solid, "clear window") == 0
        _x, y, _ = route.points[2]
        assert y == station.xy[1] - 90
        assert clearance(route.solids()[route.label + "_02"], deck.solid, "drop") == 0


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
    assert len(active) == 10
    assert clearance(b.Compound(active), deck.solid, "knobs, nuts and runners in deck tracks") == 0


def test_fixed_base_and_cost(cfg, kit):
    assert len(kit[BASE].holes) == 2
    assert all(h.diameter_mm == 4 for h in kit[BASE].holes)
    assert not any(k.endswith("knob") for k in kit[BASE].inserts)
    assert sum(inspect(p, cfg).volume_mm3 for p in kit.values()) <= 14100
    assert sum(inspect(p, cfg).mass_g for p in kit.values()) <= 18
    for name in (JAW_X, JAW_Y):
        assert len(kit[name].holes) == 1
        assert kit[name].holes[0].axis == "Z"
        assert {"nut", "knob"} <= kit[name].inserts.keys()
        assert kit[name].solid.bounding_box().min.Z == pytest.approx(-1.8)
        assert kit[name].inserts["nut"].bounding_box().max.Z < 0


def test_actual_full_open_clearance(cfg, kit):
    # The minimum of the conservative sweep is physically attained at full X travel.
    cells = cfg.frame.phone_slots.layout
    for left, right in pairwise(cells):
        if left.center_y_mm != right.center_y_mm:
            continue
        pose = offsets(cfg, cfg.phone_for(left), opened=True)[JAW_X]
        moving = at(at(kit[JAW_X].solid, *pose), *left.xy)
        datum = at(kit[BASE].solid, *right.xy)
        assert clearance(moving, datum, "open X to adjacent base") == 0.0
        assert moving.distance_to(datum) == pytest.approx(7.5)
        assert clearance(at(moving, x=5), datum, "5 mm reserve") == 0.0


def test_lock_cannot_turn_in_acrylic(cfg, kit, deck):
    # A nut corner must hit the track wall well before a quarter turn.
    from loom_cog.checks import common_volume

    station = cfg.frame.phone_slots.layout[0]
    pose = offsets(cfg, cfg.phone_for(station))
    for name in (JAW_X, JAW_Y):
        nut = at(at(kit[name].inserts["nut"], *pose[name]), *station.xy)
        assert clearance(nut, deck.solid, "captured T nut") == 0.0
        axis = b.Axis(nut.bounding_box().center(), (0, 0, 1))
        assert common_volume(nut.rotate(axis, 45), deck.solid) > 0.1
