import json
import shutil
from collections import Counter
from dataclasses import replace
from pathlib import Path
from zipfile import ZipFile

import build123d as b
import ezdxf
import numpy as np
import pytest
import trimesh
from PIL import Image
from typer.testing import CliRunner

from loom_cog.assemblies import AssemblyReport, pairs, verify_machine
from loom_cog.assemblies.layout import layout
from loom_cog.build import _publish_full, check, publish
from loom_cog.checks import Rejected
from loom_cog.cli import app
from loom_cog.exporters import review, twin
from loom_cog.exporters.manufacture import bom
from loom_cog.exporters.single import write_dxf
from loom_cog.parts import catalogue
from loom_cog.primitives import at, plate
from loom_cog.specs import DEFAULT_PRINT, DEFAULT_SHEET
from tests.test_checks_and_coupon import check_3mf


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


@pytest.fixture(scope="module")
def compiled(tmp_path_factory, cfg):
    job = check(cfg, DEFAULT_PRINT)
    root = tmp_path_factory.mktemp("order")
    for name in (
        "manufacture/obsolete_part/old.step",
        "manufacture/deck_plate/old.3mf",
        "orders/old.zip",
        "review/old.png",
        "twin/obsolete.glb",
        "unrelated.txt",
    ):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"previous")
    original = {k: (s.label, s.color, s.parent) for k, s in job.scene.items()}
    publish(job, root, True)
    assert original == {k: (s.label, s.color, s.parent) for k, s in job.scene.items()}
    return job, root


def test_full_publish_removes_stale_entries(compiled):
    _, root = compiled
    assert not (root / "manufacture/obsolete_part").exists()
    assert not (root / "manufacture/deck_plate/old.3mf").exists()
    assert not (root / "orders/old.zip").exists()
    assert not (root / "review/old.png").exists()
    assert not (root / "twin/obsolete.glb").exists()
    assert (root / "unrelated.txt").read_bytes() == b"previous"


def test_selection_cannot_overwrite_release(compiled):
    _, root = compiled

    def snapshot():
        return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}

    original = snapshot()
    for key, flags in (("tolerance_coupon", []), ("y_rail_harness_clip", ["--export-twin"])):
        run = CliRunner().invoke(app, ["build", "--part", key, "--output", str(root), *flags])
        assert run.exit_code == 1 and "拒绝覆盖" in run.output
        assert snapshot() == original
    coupon_run = CliRunner().invoke(app, ["coupon", "--output", str(root)])
    assert coupon_run.exit_code == 1
    assert "拒绝覆盖" in coupon_run.output and "--output" in coupon_run.output
    assert snapshot() == original


def test_review_poles():
    tri = np.array([[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]])
    with np.errstate(all="raise"):
        for side in (1, -1):
            view = review._raster(tri[:, ::side], np.zeros((1, 3)), (0, 0, side), 32)
            assert np.isfinite(view).all() and view.min() == 0
        with pytest.raises(Rejected, match="direction"):
            review._raster(tri, np.zeros((1, 3)), (0, 0, 0), 32)


def test_full_publish_zip_failure_preserves_output(compiled, tmp_path, monkeypatch):
    job, _ = compiled
    # Keep the real exporters and ZIP verification, with just one part to write.
    key = "y_rail_harness_clip"
    job = replace(job, parts={key: job.parts[key]}, reports={key: job.reports[key]}, scene={})
    root = tmp_path / "release"
    for name in ("manufacture/obsolete_part", "orders", "review", "twin"):
        folder = root / name
        folder.mkdir(parents=True)
        (folder / "old").write_bytes(b"previous")
    (root / "twin.zip").write_bytes(b"archive")

    def snapshot():
        return {
            p.relative_to(root): p.read_bytes() if p.is_file() else None for p in root.rglob("*")
        }

    original = snapshot()
    with monkeypatch.context() as patch:
        patch.setattr(ZipFile, "testzip", lambda self: "bad.step")
        with pytest.raises(Rejected, match="incomplete package"):
            publish(job, root, True)
    assert snapshot() == original
    publish(job, root, False)
    assert not (root / "manufacture/obsolete_part").exists()
    assert not (root / "review/old").exists()
    assert (root / "twin/old").read_bytes() == b"previous"
    assert (root / "twin.zip").read_bytes() == b"archive"


def test_full_publish_rollback(tmp_path, monkeypatch):
    stage, root = tmp_path / "stage", tmp_path / "release"
    for name in ("manufacture", "orders", "review"):
        (stage / name).mkdir(parents=True)
        (root / name).mkdir(parents=True)
        (root / name / "old").write_bytes(b"previous")
    rename = Path.replace

    def locked(src, dest):
        if src == stage / "orders":
            raise PermissionError("locked")
        return rename(src, dest)

    monkeypatch.setattr(Path, "replace", locked)
    with pytest.raises(PermissionError, match="locked"):
        _publish_full(stage, root, False)
    for name in ("manufacture", "orders", "review"):
        assert (root / name / "old").read_bytes() == b"previous"


def test_sla_bom_and_verification(cfg, tmp_path, monkeypatch):
    job = check(cfg, "taobao_sla_tough_8200", "tolerance_coupon")
    publish(job, tmp_path, False)
    text = (tmp_path / "manufacture/MASTER_BOM.md").read_text(encoding="utf8")
    for token in ("标称打样版", "verified: false", "SLA", "1.18 g/cm³", "¥0.55/g", "单件最低价 ¥6"):
        assert token in text
    assert all(token not in text for token in ("PETG", "1.27 g/cm³", "¥0.19/g"))
    monkeypatch.setattr(type(cfg), "verify_before_order", property(lambda self: {}))
    assert "已实测，verified: true" in bom(job)


def test_drivetrain_verification(cfg):
    fields = ("stepper_nema17", "linear_rail_mgn12h", "gt2_drive_pulley", "gt2_idler_pulley")
    measured = {
        k: getattr(cfg.cots, k).model_copy(update={"verified": True, "source": "test"})
        for k in fields
    }
    placements = layout(cfg)
    for missing in (*fields, None):
        values = {k: v for k, v in measured.items() if k != missing}
        profile = cfg.model_copy(update={"cots": cfg.cots.model_copy(update=values)})
        assert twin.drivetrain(profile, placements)["verified"] is (missing is None)


def test_machine_report(compiled):
    job, root = compiled
    report = read(root / "manufacture" / "assembly.json")
    assert len(report["beams"]) == 21
    gates = report["checks"]
    assert len(gates["seats_mm"]) >= 90
    assert max(gates["seats_mm"].values()) <= 1e-5
    assert max(gates["alignment_mm"].values()) <= 0.05
    assert len(gates["booleans_mm3"]) > 100
    assert max(gates["booleans_mm3"].values()) <= 1e-6
    assert gates["travel_mm"]["beam to mast"] == pytest.approx(16)
    assert gates["travel_mm"]["rear clearance"] >= 12
    assert gates["travel_mm"]["MGN12H sweep to mast"] >= 12
    assert gates["travel_mm"]["vise max Z"] <= 9.5
    assert gates["travel_mm"]["vise to thin glass"] >= 2.4
    assert sum(k.startswith("all poses ") for k in gates["booleans_mm3"]) == 28
    assert gates["booleans_mm3"]["vise / Z ceiling"] == 0
    beam_checks = [
        v for k, v in gates["booleans_mm3"].items() if k.endswith("travel / stiffener hardware")
    ]
    assert len(beam_checks) == 24 and max(beam_checks) == 0
    assert all(
        gates["booleans_mm3"][f"{p.model_id} closed / {k}"] == 0
        for p in (job.cfg.phone_for(s) for s in job.cfg.frame.phone_slots.layout)
        for k in ("usb_c", "air", "camera_bump", "screen", "button_0")
    )
    assert gates["travel_mm"]["rack to bench"] == pytest.approx(10)
    assert tuple(beam["start"] for beam in report["beams"] if beam["name"] == "X beam") == (
        [-40, -156, 146],
    )
    assert [s.bounding_box().min.Z for k, s in job.scene.items() if k.startswith("foot_")] == [
        -120
    ] * 4
    assert gates["travel_mm"]["X guide end margin"] == pytest.approx(27.3)
    assert gates["travel_mm"]["Y guide 0 end margin"] == pytest.approx(18.3)
    margins = [v for k, v in gates["travel_mm"].items() if k.endswith("release margin")]
    assert len(margins) == 8 and min(margins) >= 5.0
    assert min(margins) == pytest.approx(5.5)
    guards = [v for k, v in gates["booleans_mm3"].items() if k.startswith("5 mm margin ")]
    screens = [
        v for k, v in gates["booleans_mm3"].items() if k.endswith("screen outside work area")
    ]
    assert len(guards) == 28 and max(guards) == 0.0
    assert len(screens) == 32 and max(screens) == 0.0
    assert all(m.offset == (0, 0, 0) for m in job.placements["phone_vise_base"])
    assert gates["travel_mm"]["MGN12H sweep to mast"] == pytest.approx(44)
    for i in range(4):
        assert gates["seats_mm"][f"hand spacer {i} on PCB"] == 0
        assert gates["seats_mm"][f"hand spacer {i} on tray"] == 0
    for i in range(2):
        assert gates["travel_mm"][f"camera root {i} to GT2"] >= 3
        assert gates["booleans_mm3"][f"actuator access {i} / window"] == 0
        assert gates["booleans_mm3"][f"root {i} driver / hand"] == 0
        assert gates["booleans_mm3"][f"root {i} socket / umbilical_anchor"] == 0
    assert gates["travel_mm"]["minimum stylus compliance"] == pytest.approx(4.1)
    assert next(beam["length"] for beam in report["beams"] if beam["name"] == "stiffener") == 420
    for i in (0, 1):
        assert gates["travel_mm"][f"plate to bridge {i}"] > 4
        assert gates["booleans_mm3"][f"X travel MGN12H / bridge {i}"] == 0
    assert gates["travel_mm"]["stroke min Z"] == pytest.approx(
        job.cfg.features.pad_lift_mm
        + job.cfg.vise.min_thickness_mm
        + job.cfg.cots.solenoid_actuator.stroke_mm
    )
    assert set(report["mounts"]) == set(job.parts) - {"tolerance_coupon"}


def test_review_and_seating(compiled):
    job, root = compiled
    scene = job.scene
    assert sum(k.startswith("phone_vise_") and k.endswith("_knob") for k in scene) == 16
    assert sum("_pad_" in k and k.startswith("phone_vise_") for k in scene) == 104
    assert sum(k.startswith("cross_pad_") for k in scene) == 2
    assert sum(k.startswith("angle_") for k in scene) == 8
    assert sum(k.startswith("phone_vise_") and k.endswith("_washer") for k in scene) == 32
    assert sum("_tension_screw_" in k for k in scene) == 4
    assert job.assembly.travel_mm["PSU to switch"] == 21
    assert not any(k.startswith(("fan_", "controller", "control_box")) for k in scene)
    spacers = [obj for k, obj in scene.items() if k.startswith("hand_cam_bracket_spacer")]
    assert len(spacers) == 4
    cam = job.cfg.cots.hand_camera_uvc
    for spacer in spacers:
        assert tuple(spacer.bounding_box().size) == pytest.approx(
            (cam.spacer_outer_mm, cam.spacer_outer_mm, cam.standoff_mm)
        )
        assert spacer.bounding_box().min.Z == pytest.approx(scene["hand"].bounding_box().max.Z)
        assert spacer.distance_to(scene["hand_cam_bracket"]) == pytest.approx(0)
    assert scene["hand"].distance_to(scene["hand_cam_bracket"]) == pytest.approx(cam.standoff_mm)
    assert scene["hand"].bounding_box().min.Z == pytest.approx(78)
    assert scene["stroke"].bounding_box().min.Z == pytest.approx(21.9)
    assert scene["MGN12H"].bounding_box().center().X == pytest.approx(200)
    with Image.open(root / "review" / "assembly.png") as image:
        assert image.width >= 1800 and image.height >= 1200
        image.verify()
    assembly = b.import_step(root / "review" / "assembly_reference.step")
    assert assembly.is_valid() and len(assembly.solids()) == len(scene)
    assert sum(s.volume for s in assembly.solids()) == pytest.approx(
        sum(s.volume for s in scene.values()), rel=1e-6
    )


def test_order_separation(compiled):
    job, root = compiled
    for name, extension, n in (
        ("00_coupon", ".step", 1),
        ("01_print", ".step", 15),
        ("02_sheet", ".dxf", 1),
    ):
        with ZipFile(root / "orders" / (name + ".zip")) as archive:
            assert archive.testzip() is None
            note = archive.read("ORDER.txt").decode("utf-8-sig")
            files = set(archive.namelist()) - {"ORDER.txt"}
            assert "cable_clip_2020.step" not in files
            assert len(files) == n
            assert "元" not in note and "预算" not in note
            assert ("tolerance_coupon.step" in files) == (name != "02_sheet")
            for filename in files:
                assert filename.endswith(extension)
                key = filename.removesuffix(extension)
                assert f"{filename}    × {job.count(key)} 件" in note
                assert (
                    archive.read(filename) == (root / "manufacture" / key / filename).read_bytes()
                )
    with ZipFile(root / "twin.zip") as archive:
        assert set(archive.namelist()) == {p.name for p in (root / "twin").iterdir()}
        assert archive.testzip() is None


def test_manufacturing_roundtrip(compiled):
    job, root = compiled
    folder = root / "manufacture"
    manifest = read(folder / "manifest.json")
    assert len(manifest["parts"]) == len(job.parts) == 16
    assert sum(p["quantity"] for p in manifest["parts"]) == 40
    assert round(
        sum(p["unit_price_cny"] * p["quantity"] for p in manifest["parts"]), 2
    ) == pytest.approx(job.price)
    assert manifest["custom_total_cny"] == job.price
    assert manifest["cots_allowance_cny"] > 0
    bom = (folder / "MASTER_BOM.md").read_text(encoding="utf8")
    guide = (folder / "ASSEMBLY_GUIDE.md").read_text(encoding="utf8")
    assert "外购注塑 2020 嵌入式理线卡扣 | 6 | 0.30 | 1.80" in bom
    assert "cable_clip_2020" not in job.parts
    assert "下单前卡尺复核清单" in bom and "2020 下料单" in bom and f"{job.price:.2f}" in bom
    assert all(
        token in guide for token in ("电磁铁", "挂架", "M5", "试片", "镜头", "行程", "张紧", "线束")
    )
    for record in manifest["parts"]:
        key = record["part_id"]
        sub = folder / key
        doc = read(folder / record["manifest"])
        assert doc["part_id"] == key and doc["inspection"] == "pass"
        assert doc["quantity"] == job.count(key) and doc["mass_g"] > 0 and doc["unit_price_cny"] > 0
        assert all((sub / name).is_file() for name in doc["files"])
        solid = b.import_step(sub / f"{key}.step")
        assert solid.is_valid() and len(solid.solids()) == 1
        assert solid.volume == pytest.approx(record["volume_mm3"], rel=1e-6)
        with Image.open(sub / "inspection.png") as im:
            im.verify()
        if key == "deck_plate":
            assert f"{key}.dxf" in bom and not (sub / f"{key}.3mf").exists()
            dxf = ezdxf.readfile(sub / f"{key}.dxf")
            assert dxf.units == 4 and len(dxf.modelspace().query("CIRCLE")) == 20
        else:
            assert f"{key}.step" in bom
            mesh = check_3mf(sub / f"{key}.3mf")
            assert mesh.volume == pytest.approx(solid.volume, rel=0.002)


def test_glb_roundtrip(compiled):
    job, root = compiled
    folder = root / "twin"
    doc = read(folder / "manifest.json")
    assert (doc["unit"], doc["up_axis"], doc["schema_version"]) == ("mm", "Y", "2.0.0")
    assert doc["generated_by"] == "loom-cog" and doc["process"] == DEFAULT_PRINT
    bindings = doc["anchor_bindings"]
    assert bindings["carriage"]["offset_from_state_tick_mm"] == [0, 146, 0]
    assert [s["position_mm"] for s in bindings["slot"]["stations"]] == [
        [x, 0, y] for y in (88, 312) for x in (44, 148, 252, 356)
    ]
    assert doc["optics"]["sentry_frame_mm"] == [200, 460, 200]
    assert len(list(folder.glob("*.glb"))) == len(doc["parts"]) == 15
    assert Counter(row["anchor"] for row in doc["parts"]) == {"slot": 3, "carriage": 4, "frame": 8}
    ids = set()
    for item in doc["parts"]:
        key = item["part_id"]
        part = job.parts[key]
        g = trimesh.load(folder / item["glb_path"], force="mesh")
        assert g.is_volume and g.body_count == 1
        assert len(g.faces) == item["triangle_count"] <= (50000 if key == "deck_plate" else 15000)
        assert item["anchor"] == part.anchor
        assert len(item["instances"]) == job.count(key)
        bb = part.solid.bounding_box()
        expected = [[bb.min.X, bb.min.Z, -bb.max.Y], [bb.max.X, bb.max.Z, -bb.min.Y]]
        assert np.allclose(g.bounds, expected, atol=5e-5, rtol=0)
        assert np.allclose(
            [item["bbox_mm"]["min"], item["bbox_mm"]["max"]], expected, atol=1e-7, rtol=0
        )
        # Distinguish orientation from matching extents, also on asymmetric parts.
        mass = part.solid.center(b.CenterOf.MASS)
        assert np.allclose(g.center_mass, [mass.X, mass.Z, -mass.Y], atol=0.03, rtol=0)
        hint = item["material_hint"]
        assert hint["base_color_hex"] == ("#141518" if key == "deck_plate" else "#222428")
        assert g.visual.material.roughnessFactor == pytest.approx(0.85)
        for instance, ref in zip(item["instances"], job.placements[key], strict=True):
            ids.add(instance["instance_id"])
            x, y, z = ref.offset
            assert instance["position_mm"] == [x, z, -y]
            assert instance["rotation_deg"] == [0, ref.yaw, 0]
            if part.anchor == "slot":
                assert instance["slot_id"] == ref.slot
    assert len(ids) == 39


def test_all_world_poses(compiled):
    """Play the manifest as a consumer, then compare to the neutral STEP scene."""
    job, root = compiled
    folder = root / "twin"
    doc = read(folder / "manifest.json")
    anchors = doc["anchor_bindings"]
    stations = {s["instance_id"]: s for s in anchors["slot"]["stations"]}
    count = 0

    def matrix(pose):
        yaw = np.deg2rad(pose["rotation_deg"][1])
        result = trimesh.transformations.rotation_matrix(yaw, [0, 1, 0])
        result[:3, 3] = pose["position_mm"]
        return result

    for part in doc["parts"]:
        mesh = trimesh.load_mesh(folder / part["glb_path"])
        for instance in part["instances"]:
            parent = np.eye(4)
            key = instance["instance_id"]
            if part["anchor"] == "slot":
                parent = matrix(stations[instance["slot_id"]])
            elif part["anchor"] == "carriage":
                key = part["part_id"]
                parent[:3, 3] = (
                    np.array([200, 0, 200]) + anchors["carriage"]["offset_from_state_tick_mm"]
                )
            else:
                parent[:3, 3] = anchors["frame"]["position_mm"]
            mounted = mesh.copy().apply_transform(parent @ matrix(instance))
            body = job.scene[key]
            box = body.bounding_box()
            expected = [[box.min.X, box.min.Z, -box.max.Y], [box.max.X, box.max.Z, -box.min.Y]]
            np.testing.assert_allclose(mounted.bounds, expected, atol=5e-5, rtol=0)
            centre = body.center(b.CenterOf.MASS)
            np.testing.assert_allclose(
                mounted.center_mass, [centre.X, centre.Z, -centre.Y], atol=0.03, rtol=0
            )
            count += 1
    assert count == sum(len(ms) for ms in job.placements.values()) == 39


def test_fail_closed(cfg, tmp_path, monkeypatch):
    job = check(cfg, DEFAULT_PRINT, "y_rail_harness_clip")

    def broken(*args, **kwargs):
        return trimesh.creation.box()

    monkeypatch.setattr(trimesh, "load_mesh", broken)
    with pytest.raises(Rejected, match="GLB"):
        publish(job, tmp_path, True)
    assert not list(tmp_path.iterdir())
    with pytest.raises(Rejected, match="DXF"):
        write_dxf(plate(10, 10, 5), tmp_path / "not-a-sheet.dxf")
    with pytest.raises(Rejected, match="orphaned"):
        verify_machine(cfg, job.parts, job.placements, job.process)


def test_bad_placement(cfg):
    pair = plate(10, 10, 2)
    with pytest.raises(Rejected, match="collision"):
        pairs({"a": pair, "b": at(pair, x=9)}, AssemblyReport())
    with pytest.raises(Rejected, match="floating"):
        AssemblyReport().seat(pair, at(pair, z=2.2), "loose")
    parts = catalogue(cfg)
    mounts = layout(cfg)
    mounts["nema17_corner_mount"][0] = replace(
        mounts["nema17_corner_mount"][0], offset=mounts["nema17_corner_mount"][1].offset
    )
    with pytest.raises(Rejected, match="collision"):
        verify_machine(cfg, parts, mounts, DEFAULT_PRINT)
    mounts = layout(cfg)
    mounts["phone_vise_jaw_x"].pop()
    with pytest.raises(Rejected, match="missing or duplicate"):
        verify_machine(cfg, parts, mounts, DEFAULT_PRINT)
    mounts = layout(cfg)
    mounts["solenoid_mount"][0] = replace(mounts["solenoid_mount"][0], offset=(0, 0, 5))
    with pytest.raises(Rejected, match="carriage offset"):
        verify_machine(cfg, parts, mounts, DEFAULT_PRINT)


def test_cli(tmp_path):
    runner = CliRunner()
    for args in (
        ["check"],
        ["build", "--all", "--part", "phone_vise"],
        ["check", "--part", "missing"],
        ["build", "--all", "--process", DEFAULT_SHEET],
        ["check", "--all", "--process", "none"],
    ):
        assert runner.invoke(app, args).exit_code != 0
    result = runner.invoke(app, ["check", "--part", "phone_vise"])
    assert result.exit_code == 0 and "phone_vise_jaw_x" in result.output
    output = runner.invoke(
        app, ["build", "--part", "y_rail_harness_clip", "--output", str(tmp_path)]
    )
    assert output.exit_code == 0 and not (tmp_path / "twin").exists()
    assert (tmp_path / "manufacture" / "y_rail_harness_clip" / "y_rail_harness_clip.step").is_file()
    assert twin.y_up((1, 2, 3)) == (1, 3, -2)


def test_separate_measurement_profile(tmp_path):
    # A buyer can keep caliper data outside Git. Both manufacture and twin
    # must see this same profile while the reference tests keep their baseline.
    specs = shutil.copytree("specs", tmp_path / "sample profile")
    frame = specs / "machine_frame.yaml"
    frame.write_text(
        frame.read_text(encoding="utf8").replace("iphone_16_pro.yaml", "legacy_compact_16_9.yaml"),
        encoding="utf8",
    )
    process = specs / "processes.yaml"
    process.write_text(
        process.read_text(encoding="utf8").replace(
            "extrusion_slot_boss_clearance_mm: 0.20", "extrusion_slot_boss_clearance_mm: 0.28"
        ),
        encoding="utf8",
    )
    run = CliRunner()
    out = tmp_path / "sample order"
    spec = ["--specs", str(specs)]
    publish_to = [*spec, "--output", str(out)]
    assert run.invoke(app, ["check", "--part", "phone_vise_jaw_x", *spec]).exit_code == 0
    assert run.invoke(app, ["coupon", *publish_to]).exit_code == 0
    doc = read(out / "manufacture" / "tolerance_coupon" / "manifest.json")
    assert "key width 5.72" in doc["notes"][-1]
    result = run.invoke(app, ["build", "--part", "phone_vise_jaw_x", "--export-twin", *publish_to])
    assert result.exit_code == 0, result.output
    assert read(out / "manufacture" / "tolerance_coupon" / "manifest.json") == doc
    spec = read(out / "twin" / "manifest.json")["anchor_bindings"]["slot"]
    assert spec["stations"][0]["body_size_mm"] == [68, 138, 9.5]
    assert spec["clamp_kinematics"]["phone_vise_jaw_x"]["coefficients"][0][0] == 1


def test_v2_consumer(compiled):
    job, root = compiled
    doc = read(root / "twin" / "manifest.json")
    slot = doc["anchor_bindings"]["slot"]
    assert len({s["model_id"] for s in slot["stations"]}) == 4
    assert not any(s["verified"] for s in slot["stations"])
    rules = slot["clamp_kinematics"]
    assert rules["min_mm"] == [66, 135, 7.4] and rules["max_mm"] == [80, 172, 10.5]
    for size in [s["body_size_mm"] for s in slot["stations"]] + [rules["min_mm"], rules["max_mm"]]:
        w, h, t = size
        for key, expected in {
            "phone_vise_base": [0, 0, 0],
            "phone_vise_jaw_x": [w - 40, 0, 86],
            "phone_vise_jaw_y": [-4, 0, 86 - h],
            "phone_center": [w / 2 - 40, 4.5 + t / 2, 86 - h / 2],
        }.items():
            rule = rules[key]
            actual = np.array(rule["offset_mm"]) + np.array(rule["coefficients"]) @ size
            np.testing.assert_allclose(actual, expected, atol=1e-7)
    assert sum("head_center_mm" in c for c in rules["hardware_local"]) == 2
    optics = doc["optics"]
    face = np.array(optics["hand_cam_mount_face_carriage_mm"])
    cam = job.cfg.cots.hand_camera_uvc
    assert optics["hand_cam_standoff_mm"] == cam.standoff_mm == 4
    np.testing.assert_allclose(
        face - optics["hand_carriage_mm"],
        [0, cam.lens_protrusion_mm + cam.pcb_thickness_mm + cam.standoff_mm, 0],
    )
    assert face[1] == pytest.approx(-40.4)
    for spacer in job.parts["hand_cam_bracket"].inserts.values():
        assert face[1] == pytest.approx(spacer.bounding_box().max.Z)


def test_wiring_and_stock(compiled):
    from loom_cog.assemblies.wiring import flat, stationary
    from loom_cog.checks import common_volume
    from loom_cog.parts.sentry_boom_kit import optics

    job, root = compiled
    cfg = job.cfg
    manifest = read(root / "twin" / "manifest.json")
    wire = manifest["wiring"]
    drive = manifest["drivetrain"]
    assert drive["guides"] == {"model": "MGN12H", "count": 3, "length_mm": 500}
    assert drive["motor"] == "17HS4401"
    assert drive["belt"]["planes_y_mm"] == [124, 168]
    assert [m["socket_axis"] for m in drive["motors"]] == ["-X", "+X"]
    for name in ("guide", "Y guide 0", "Y guide 1"):
        assert max(job.scene[name].bounding_box().size) == pytest.approx(500)
    assert wire["unit"] == "mm" and wire["up_axis"] == "Y"
    assert len(wire["charging_cables"]) == 8 and len(wire["motor_cables"]) == 2
    lines = wire["charging_cables"] + wire["motor_cables"] + [wire["sentry_cable"]]
    for entry, path in zip(lines, stationary(cfg, job.placements), strict=True):
        np.testing.assert_allclose(entry["points_mm"], list(map(twin.y_up, path.points)))
        assert entry["length_mm"] == pytest.approx(path.length)
    assert 1000 < lines[8]["length_mm"] < 1500 and lines[9]["length_mm"] < 1000
    for route in lines[:8]:
        assert route["aperture_mm"] == [14, 6]
        assert route["points_mm"][2][2] == route["points_mm"][0][2] + 4
        assert route["points_mm"][2][1] == 0
        for name in ("open_electronics_mount_1", "grbl", "spark", "psu", "gateway", "buck"):
            assert job.assembly.booleans_mm3[route["id"] + " against " + name] == 0
    feed = wire["umbilical_flat"]
    assert feed["strip_mm"] == 0.15
    assert feed["strip_bend_strain"] == pytest.approx(0.00375)
    assert feed["strip_point_ranges"] == [[0, 3], [7, 10]]
    for plane in ("lower", "upper"):
        for run in ("X", "left Y", "right Y"):
            for i in range(len(feed["points_mm"]) - 1):
                assert (
                    job.assembly.booleans_mm3[
                        f"continuous umbilical_flat_{i:02d} / {plane} {run} belt"
                    ]
                    == 0
                )
    k = np.array(feed["motion_xy_coefficients"])
    for x, y in ((0, 0), (400, 400), (0, 400), (133, 254), (400, 0)):
        path = flat(cfg, job.process, x, y)
        assert path.length == pytest.approx(feed["length_mm"])
        xyz = np.array(feed["points_mm"])
        xyz[:, [0, 2]] += k * ([x, y] - np.array(wire["reference_xy_mm"]))
        np.testing.assert_allclose(xyz, list(map(twin.y_up, path.points)))
    assert feed["section_mm"] == [12, 4]
    assert all(
        job.assembly.booleans_mm3[f"continuous umbilical_flat_{i:02d} / work"] == 0
        for i in range(12)
    )
    assert job.assembly.seats_mm["loom tied to rack"] < 1e-6
    assert job.assembly.booleans_mm3["flat 0,0 / parked sentry FOV"] == 0
    # A moving head in the middle of the image precludes an all-travel optical guarantee.
    assert common_volume(job.scene["umbilical_flat"], optics(cfg)["sentry_fov"]) > 0


def test_v1_order(compiled):
    job, root = compiled
    order = read(root / "manufacture" / "manifest.json")
    stock = order["budget"]
    assert stock["hardware_total_cny"] == pytest.approx(job.price + stock["hardware_cots_cny"])
    assert stock["with_gateway_cny"] == pytest.approx(stock["hardware_total_cny"] + 125)
    assert stock["custom_cny"] == round(job.print_mass * 0.19 + 40.20, 2)
    assert set(job.parts).isdisjoint({"fan_mount", "control_box_bracket"})
    assert sum(p["quantity"] for p in order["parts"] if p["process"] == "taobao_fdm_petg") == 39
    bom = (root / "manufacture" / "MASTER_BOM.md").read_text(encoding="utf8")
    guide = (root / "manufacture" / "ASSEMBLY_GUIDE.md").read_text(encoding="utf8")
    assert "3 mm 硬垫隔套 Ø12 / Ø5.3 | 10 |" in bom
    assert "M4 平垫圈（Ø9 mm，垫于亚克力底面与螺母之间防压裂） | 16 |" in bom
    checklist = bom.split("## 下单前卡尺复核清单")[1]
    for doc in (checklist, guide):
        assert "锁紧亚克力时务必垫平垫，切勿过度拧紧导致裂纹" in doc
    assert not any(word in bom for word in ("12025", "电控箱", "滚花", "USB Hub", "PA12", "FR4"))
    with ZipFile(root / "orders" / "01_print.zip") as pkg:
        note = pkg.read("ORDER.txt").decode("utf-8-sig")
        for text in (
            "黑色 PETG",
            "严禁使用 PLA",
            "4 圈",
            "3 圈",
            "40%",
            "20%",
            "0.2 mm",
            "金属隔离套筒",
        ):
            assert text in note and text in bom
        for text in (
            "17HS4401",
            "≥ 24 mm",
            "22 mm",
            "轮毂朝下",
            "带面中心与顶丝咬合",
            "TMC2208/2209",
            "≤ 0.8 A RMS",
            "待机降流",
            "55°C",
            "热蠕变",
        ):
            assert text in note and text in checklist and text in guide
    rack = job.parts["open_electronics_mount"]
    assert sum(h.axis == "Z" and h.diameter_mm == 5 for h in rack.holes) == 4
    assert len(job.parts["y_rail_harness_clip"].holes) == 2
    assert max(job.assembly.booleans_mm3.values()) == 0.0


def test_sheet_part_export_twin_and_cli_error_handling(tmp_path, monkeypatch):
    runner = CliRunner()
    sheet_out = tmp_path / "sheet_twin"
    res = runner.invoke(
        app,
        [
            "build",
            "--part",
            "deck_plate",
            "--process",
            DEFAULT_SHEET,
            "--export-twin",
            "--output",
            str(sheet_out),
        ],
    )
    assert res.exit_code == 0, res.output
    manifest = read(sheet_out / "twin" / "manifest.json")
    assert manifest["process"] == DEFAULT_SHEET
    assert [p["part_id"] for p in manifest["parts"]] == ["deck_plate"]
    assert (sheet_out / "twin" / "deck_plate.glb").is_file()
    assert (sheet_out / "twin.zip").is_file()
    assert manifest["optics"]["hand_cam_mount_face_carriage_mm"][1] == pytest.approx(-40.4)

    def boom(*args, **kwargs):
        raise ValueError("simulated publish value error")

    monkeypatch.setattr("loom_cog.build.publish", boom)
    err_out = tmp_path / "err"
    fail = runner.invoke(
        app,
        ["build", "--part", "y_rail_harness_clip", "--output", str(err_out)],
    )
    assert fail.exit_code == 1
    assert "simulated publish value error" in fail.output
    assert "Traceback" not in fail.output


def test_anchorless_part_rejects_export_twin(cfg, tmp_path):
    runner = CliRunner()
    out = tmp_path / "coupon_twin"
    res = runner.invoke(
        app,
        ["build", "--part", "tolerance_coupon", "--export-twin", "--output", str(out)],
    )
    assert res.exit_code == 1
    assert "锚点" in res.output
    assert not out.exists()

    job = check(cfg, DEFAULT_PRINT, "tolerance_coupon")
    with pytest.raises(Rejected, match="锚点"):
        publish(job, out, True)
    with pytest.raises(Rejected, match="锚点"):
        twin.export_twin(out / "twin", cfg, job.parts, DEFAULT_PRINT, job.placements)
    assert not out.exists()


def test_part_rebuild_cleans_stale_twin(tmp_path):
    runner = CliRunner()
    out = tmp_path / "clip_rebuild"
    first = runner.invoke(
        app,
        ["build", "--part", "y_rail_harness_clip", "--export-twin", "--output", str(out)],
    )
    assert first.exit_code == 0, first.output
    assert (out / "twin" / "manifest.json").is_file()
    assert (out / "twin.zip").is_file()

    second = runner.invoke(
        app,
        ["build", "--part", "y_rail_harness_clip", "--output", str(out)],
    )
    assert second.exit_code == 0, second.output
    assert not (out / "twin").exists()
    assert not (out / "twin.zip").exists()
    assert (out / "manufacture" / "y_rail_harness_clip" / "y_rail_harness_clip.step").is_file()
