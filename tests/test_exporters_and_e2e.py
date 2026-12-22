import json
from collections import Counter
from dataclasses import replace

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
    assert gates["travel_mm"]["beam to mast"] >= 2
    assert gates["travel_mm"]["stroke min Z"] == pytest.approx(
        job.cfg.features.pad_lift_mm + job.cfg.phone.body.thickness_mm
    )
    assert set(report["mounts"]) == set(job.parts) - {"fit_test_coupon"}


def test_manufacturing_roundtrip(compiled):
    job, root = compiled
    folder = root / "manufacture"
    manifest = read(folder / "manifest.json")
    assert len(manifest["parts"]) == len(job.parts) == 16
    assert sum(p["quantity"] for p in manifest["parts"]) == 50
    assert sum(p["unit_price_cny"] * p["quantity"] for p in manifest["parts"]) == pytest.approx(
        job.price
    )
    assert manifest["custom_total_cny"] == job.price
    assert manifest["cots_allowance_cny"] > 0
    bom = (folder / "MASTER_BOM.md").read_text(encoding="utf8")
    guide = (folder / "ASSEMBLY_GUIDE.md").read_text(encoding="utf8")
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
    assert (doc["unit"], doc["up_axis"], doc["schema_version"]) == ("mm", "Y", "1.0.0")
    assert doc["generated_by"] == "loom-cog" and doc["process"] == DEFAULT_PRINT
    bindings = doc["anchor_bindings"]
    assert bindings["carriage"]["offset_from_state_tick_mm"] == [0, 146, 0]
    assert [s["position_mm"] for s in bindings["slot"]["stations"]] == [
        [x, 4, y] for y in (100, 280) for x in (56, 146, 236, 326)
    ]
    assert doc["optics"]["sentry_frame_mm"] == [200, 460, 200]
    assert len(list(folder.glob("*.glb"))) == len(doc["parts"]) == 15
    assert Counter(row["anchor"] for row in doc["parts"]) == {"slot": 2, "carriage": 4, "frame": 9}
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
    assert len(ids) == 49


def test_fail_closed(cfg, tmp_path, monkeypatch):
    job = check(cfg, DEFAULT_PRINT, "cable_clip_2020")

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


def test_cli(tmp_path):
    runner = CliRunner()
    for args in (
        ["check"],
        ["build", "--all", "--part", "phone_clamp"],
        ["check", "--part", "missing"],
        ["build", "--all", "--process", DEFAULT_SHEET],
        ["check", "--all", "--process", "none"],
    ):
        assert runner.invoke(app, args).exit_code != 0
    result = runner.invoke(app, ["check", "--part", "phone_clamp"])
    assert result.exit_code == 0 and "phone_clamp_slider" in result.output
    output = runner.invoke(app, ["build", "--part", "fan_mount", "--output", str(tmp_path)])
    assert output.exit_code == 0 and not (tmp_path / "twin").exists()
    assert (tmp_path / "manufacture" / "fan_mount" / "fan_mount.step").is_file()
    assert twin.y_up((1, 2, 3)) == (1, 3, -2)
