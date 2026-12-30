import io
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image
from typer.testing import CliRunner

from loom_cog import video_ref
from loom_cog.cli import app
from loom_cog.specs import load_specs


def test_matrix_and_provenance():
    cfg = load_specs()
    slots = cfg.frame.phone_slots.layout
    assert [s.xy for s in slots] == [(x, y) for y in (-88, -312) for x in (44, 148, 252, 356)]
    assert cfg.phone.body.width_mm == 71.5
    assert {
        "solenoid_actuator",
        "hand_camera_uvc",
        "sentry_camera_4k",
        "electronics",
        "harness",
        "phones/iphone_16_pro.yaml",
    } <= cfg.verify_before_order.keys()
    assert cfg.archived_phones == ["phones/matrix_67.yaml", "phones/phone_standard_67.yaml"]
    assert cfg.verify_before_order.keys().isdisjoint(cfg.archived_phones)
    result = CliRunner().invoke(app, ["validate-specs"])
    assert (
        result.exit_code == 0
        and "phones/matrix_67.yaml" in result.output.split("未引用归档模板")[1]
    )


@pytest.mark.parametrize(
    "path,before,after",
    [
        ("processes.yaml", "0.19", '"0.19"'),
        ("processes.yaml", "0.19", ".nan"),
        ("processes.yaml", "min_wall_mm: 2.0", "min_wall_mm: 4.0"),
        ("processes.yaml", "price_cny_per_g:", "price_cny_per_cm2:"),
        ("processes.yaml", "taobao_fdm_petg:", "other_print:"),
        ("cots.yaml", "width_mm: 20.0", "unknown: 20.0"),
        ("cots.yaml", "\n  verified: false", "\n  verified: true"),
        ("cots.yaml", "nominal_diameter_mm: 4.0", "nominal_diameter_mm: 3.0"),
        ("cots.yaml", "  thickness_mm: 1.0", "  thickness_mm: 0.1"),
        ("cots.yaml", "sleeve_outer_mm: 7.0", "sleeve_outer_mm: 4.5"),
        ("cots.yaml", "strip_mm: 0.15", "strip_mm: 0.5"),
        ("processes.yaml", "rack_terminal_gap_mm: 20.0", "rack_terminal_gap_mm: 19.9"),
        ("cots.yaml", "installed_height_mm: 16.0", "installed_height_mm: 6.0"),
        ("machine_frame.yaml", "phone_08", "phone_07"),
        ("machine_frame.yaml", "520.0", "522.0"),
        ("machine_frame.yaml", "117.0", "118.0"),
        ("machine_frame.yaml", "iphone_16_pro", "absent"),
        ("phones/phone_standard_67.yaml", "width_mm: 76.0", "width_mm: 12.0"),
        ("phones/matrix_67.yaml", "verified: false", "verified: false\n  verified: false"),
    ],
)
def test_bad_spec(tmp_path, path, before, after):
    root = shutil.copytree("specs", tmp_path / "specs")
    target = root / path
    text = target.read_text(encoding="utf8")
    assert before in text
    target.write_text(text.replace(before, after, 1), encoding="utf8")
    with pytest.raises(ValueError):
        load_specs(root)
    assert CliRunner().invoke(app, ["validate-specs", "--specs", str(root)]).exit_code != 0


def test_missing_video(tmp_path):
    result = CliRunner().invoke(app, ["inspect-video", "--video", str(tmp_path / "absent.mp4")])
    assert result.exit_code == 0 and "未找到视频" in result.output


def test_extraction(tmp_path, monkeypatch):
    video = tmp_path / "a b.mp4"
    video.touch()
    monkeypatch.setattr(shutil, "which", lambda _: None)
    with pytest.raises(RuntimeError, match="ffmpeg"):
        video_ref.extract_frames(video, tmp_path)
    monkeypatch.setattr(shutil, "which", lambda _: "ffmpeg")
    stream = io.BytesIO()

    def run(cmd, **kwargs):
        assert str(video) in cmd
        return subprocess.CompletedProcess(cmd, 0, stream.getvalue(), b"")

    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(RuntimeError, match="2s"):
        video_ref.extract_frames(video, tmp_path)
    Image.new("RGB", (10, 20)).save(stream, format="PNG")
    files = video_ref.extract_frames(video, tmp_path)
    assert len(files) == 5 and (tmp_path / "index.json").is_file()
    assert all(isinstance(path, Path) and path.stat().st_size for path in files)
