import json
import shutil
from collections import Counter
from dataclasses import replace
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
from loom_cog.build import check, publish
from loom_cog.checks import Rejected
from loom_cog.cli import app
from loom_cog.exporters import twin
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
    publish(job, root, True)
    return job, root


def test_machine_report(compiled):
    job, root = compiled
    report = read(root / "manufacture" / "assembly.json")
    assert len(report["beams"]) >= 24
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
    assert gates["travel_mm"]["controller to bench"] == pytest.approx(10)
    assert tuple(beam["start"] for beam in report["beams"] if beam["name"] == "X beam") == (
        [-40, -156, 146],
    )
    assert [s.bounding_box().min.Z for k, s in job.scene.items() if k.startswith("foot_")] == [
        -120
    ] * 4
    assert gates["travel_mm"]["X guide end margin"] == pytest.approx(17.3)
    assert gates["travel_mm"]["Y guide 0 end margin"] == pytest.approx(13.3)
    margins = [v for k, v in gates["travel_mm"].items() if k.endswith("release margin")]
    assert len(margins) == 8 and min(margins) >= 5.0
    assert min(margins) == pytest.approx(7.5)
    guards = [v for k, v in gates["booleans_mm3"].items() if k.startswith("5 mm margin ")]
    screens = [
        v for k, v in gates["booleans_mm3"].items() if k.endswith("screen outside work area")
    ]
    assert len(guards) == 28 and max(guards) == 0.0
    assert len(screens) == 32 and max(screens) == 0.0
    assert all(m.offset == (0, 0, 0) for m in job.placements["phone_vise_base"])
    assert gates["travel_mm"]["MGN12H sweep to mast"] == pytest.approx(44)
    assert gates["seats_mm"]["hand PCB on tray"] == 0
    assert next(beam["length"] for beam in report["beams"] if beam["name"] == "stiffener") == 420
    for i in (0, 1):
        assert gates["travel_mm"][f"plate to bridge {i}"] > 4
        assert gates["booleans_mm3"][f"X travel MGN12H / bridge {i}"] == 0
    assert gates["travel_mm"]["stroke min Z"] == pytest.approx(
        job.cfg.features.pad_lift_mm
        + job.cfg.vise.min_thickness_mm
        + job.cfg.cots.solenoid_actuator.stroke_mm
    )
    assert set(report["mounts"]) == set(job.parts) - {"fit_test_coupon"}


def test_review_and_seating(compiled):
    job, root = compiled
    scene = job.scene
    assert sum(k.startswith("phone_vise_") and k.endswith("_knob") for k in scene) == 16
    assert sum("_pad_" in k for k in scene) == 104
    assert sum("_ring_" in k for k in scene) == 24
    assert sum(k.startswith("hand_cam_bracket_spacer") for k in scene) == 0
    assert scene["hand"].bounding_box().max.Z == pytest.approx(
        scene["hand_cam_bracket"].bounding_box().min.Z
    )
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
        ("01_print", ".step", 14),
        ("02_sheet", ".dxf", 1),
    ):
        with ZipFile(root / "orders" / (name + ".zip")) as archive:
            assert archive.testzip() is None
            note = archive.read("ORDER.txt").decode("utf-8-sig")
            files = set(archive.namelist()) - {"ORDER.txt"}
            assert "cable_clip_2020.step" not in files
            assert len(files) == n
            assert "元" not in note and "预算" not in note
            assert ("fit_test_coupon.step" in files) == (name == "00_coupon")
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
    assert sum(p["quantity"] for p in manifest["parts"]) == 52
    assert sum(p["unit_price_cny"] * p["quantity"] for p in manifest["parts"]) == pytest.approx(
        job.price
    )
    assert manifest["custom_total_cny"] == job.price
    assert manifest["cots_allowance_cny"] > 0
    bom = (folder / "MASTER_BOM.md").read_text(encoding="utf8")
    guide = (folder / "ASSEMBLY_GUIDE.md").read_text(encoding="utf8")
    assert "外购注塑 2020 嵌入式理线卡扣 | 6 | 0.30 | 1.80" in bom
    assert "cable_clip_2020" not in job.parts
    assert "下单前卡尺复核清单" in bom and "2020 下料单" in bom and f"{job.price:.2f}" in bom
    assert all(
        token in guide for token in ("电磁铁", "风扇", "M5", "试片", "镜头", "行程", "张紧", "线束")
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
            assert dxf.units == 4 and len(dxf.modelspace().query("CIRCLE")) >= 300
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
        assert hint["base_color_hex"] == ("#374151" if key == "deck_plate" else "#2B2F36")
        assert g.visual.material.roughnessFactor == pytest.approx(0.85)
        for instance, ref in zip(item["instances"], job.placements[key], strict=True):
            ids.add(instance["instance_id"])
            x, y, z = ref.offset
            assert instance["position_mm"] == [x, z, -y]
            assert instance["rotation_deg"] == [0, ref.yaw, 0]
            if part.anchor == "slot":
                assert instance["slot_id"] == ref.slot
    assert len(ids) == 51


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
    assert count == sum(len(ms) for ms in job.placements.values()) == 51


def test_fail_closed(cfg, tmp_path, monkeypatch):
    job = check(cfg, DEFAULT_PRINT, "fan_mount")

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
    mounts["fan_mount"][0] = replace(mounts["fan_mount"][0], offset=mounts["fan_mount"][1].offset)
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
    output = runner.invoke(app, ["build", "--part", "fan_mount", "--output", str(tmp_path)])
    assert output.exit_code == 0 and not (tmp_path / "twin").exists()
    assert (tmp_path / "manufacture" / "fan_mount" / "fan_mount.step").is_file()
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
    doc = read(out / "manufacture" / "fit_test_coupon" / "manifest.json")
    assert "key width 5.72" in doc["notes"][-1]
    result = run.invoke(app, ["build", "--part", "phone_vise_jaw_x", "--export-twin", *publish_to])
    assert result.exit_code == 0, result.output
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
    np.testing.assert_allclose(face - optics["hand_carriage_mm"], [0, 23.6, 0])
    assert face[1] == pytest.approx(-44.4)
    assert face[1] == pytest.approx(job.parts["hand_cam_bracket"].solid.bounding_box().min.Z)
