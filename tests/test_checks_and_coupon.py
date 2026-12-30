import json
from dataclasses import replace
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import build123d as b
import pytest
import trimesh
from PIL import Image
from typer.testing import CliRunner

from loom_cog.checks import Probes, Rejected, aligned, clearance, estimate, inspect, require_solid
from loom_cog.cli import app
from loom_cog.model import Hole, Wall
from loom_cog.parts.fit_test_coupon import fit_test_coupon
from loom_cog.primitives import at, cut, cylinder, plate, slot
from loom_cog.specs import DEFAULT_PRINT, DEFAULT_SHEET


def test_physical_negative_controls(cfg):
    base = plate(10, 10, 4)
    require_solid(base)
    with pytest.raises(Rejected, match="one valid"):
        require_solid(b.Compound([base, at(base, x=12)]))
    with pytest.raises(Rejected, match="collision"):
        clearance(base, at(base, x=9.99), "overlap")
    assert clearance(base, at(base, x=10), "touch") == 0
    with pytest.raises(Rejected, match="missing"):
        aligned([], [], "empty")
    assert aligned([(0, 0, 0)], [(0, 0, 0.05)], "limit") == 0.05
    with pytest.raises(Rejected, match="misalignment"):
        aligned([(0, 0, 0)], [(0, 0, 0.051)], "pitch")
    probe = Probes(cut(base, at(cylinder(4.2, 4), x=0.06)))
    with pytest.raises(Rejected, match="misalignment"):
        probe.hole(Hole("bad pitch", (0, 0, 2), "Z", 4, 4, 4.2))
    blind = Probes(cut(base, cylinder(4.2, 3)))
    with pytest.raises(Rejected, match="collision"):
        blind.hole(Hole("blind", (0, 0, 2), "Z", 4, 4, 4.2))
    with pytest.raises(Rejected, match="wall"):
        Probes(plate(10, 10, 2.3)).wall(Wall("thin", (0, 0, 1), "Z"), cfg.processes[DEFAULT_PRINT])
    with pytest.raises(Rejected, match="outside"):
        probe.wall(Wall("missing", (0, 0, 1), "Z"), cfg.processes[DEFAULT_PRINT])
    with pytest.raises(Rejected, match="unbounded"):
        probe.sides((0, 0, 9), "X")


@pytest.mark.parametrize("slotted", [False, True])
def test_both_limits_of_clearance_fit(slotted):
    hole = Hole("M4", (0, 0, 2), "Z", 4, 4, 4.3, slotted)
    for width in (4.25, 4.3, 4.39, 4.41, 7.0):
        tool = slot(width, 5, 4) if slotted else cylinder(width, 4)
        probe = Probes(cut(plate(20, 20, 4), tool))
        if 4.3 <= width <= 4.4:
            assert probe.hole(hole) < 1e-6
        else:
            with pytest.raises(Rejected, match="bore|gauge"):
                probe.hole(hole)


def test_estimate(cfg):
    p = cfg.processes[DEFAULT_PRINT]
    sheet = cfg.processes[DEFAULT_SHEET]
    assert estimate(p, 1000, (10, 10, 10)) == pytest.approx((1.27, 0.2413))
    assert estimate(sheet, 100000, (460, 460, 3)) == (119, 40.20)
    for dims in ((251, 30, 10), (10, 10, 1), (10, 10, -1)):
        with pytest.raises(Rejected):
            estimate(p, 10, dims)
    with pytest.raises(Rejected, match="thickness"):
        estimate(sheet, 10, (100, 200, 2))


def test_coupon(cfg):
    for name, p in cfg.processes.items():
        if p.category == "sheet_cut":
            with pytest.raises(ValueError, match="3D"):
                fit_test_coupon(cfg, name)
            continue
        coupon = fit_test_coupon(cfg, name)
        result = inspect(coupon, cfg)
        assert len(coupon.holes) == 12
        assert result.max_hole_error_mm < 1e-6
        assert min(result.walls_mm.values()) >= p.structural_wall_mm - 1e-6
        assert 5 < result.mass_g < 20
        with pytest.raises(Rejected, match="missing"):
            inspect(replace(coupon, walls=()), cfg)
        with pytest.raises(Rejected, match="collision"):
            inspect(replace(coupon, keepouts={"forced": plate(20, 20, 10)}), cfg)


def check_3mf(path):
    with ZipFile(path) as z:
        xml = ET.fromstring(z.read("3D/3dmodel.model"))
    assert xml.attrib.get("unit", "millimeter") == "millimeter"
    vertices = [[float(v.attrib[k]) for k in ("x", "y", "z")] for v in xml.iterfind(".//{*}vertex")]
    faces = [[int(t.attrib[k]) for k in ("v1", "v2", "v3")] for t in xml.iterfind(".//{*}triangle")]
    mesh = trimesh.Trimesh(vertices, faces)
    assert mesh.is_volume and mesh.body_count == 1
    return mesh


def test_coupon_cli(tmp_path):
    runner = CliRunner()
    for process in ("unknown", DEFAULT_SHEET):
        assert runner.invoke(app, ["coupon", "--process", process]).exit_code != 0
    result = runner.invoke(app, ["coupon", "--output", str(tmp_path)], catch_exceptions=False)
    assert result.exit_code == 0
    folder = tmp_path / "manufacture" / "tolerance_coupon"
    doc = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    solid = b.import_step(folder / "tolerance_coupon.step")
    assert solid.is_valid() and solid.volume == pytest.approx(doc["volume_mm3"])
    mesh = check_3mf(folder / "tolerance_coupon.3mf")
    assert mesh.volume == pytest.approx(solid.volume, rel=0.002)
    with Image.open(folder / "inspection.png") as image:
        assert image.width >= 1600 and image.height >= 1100
        assert image.convert("L").getextrema()[0] < 120
