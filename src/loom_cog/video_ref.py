"""Optional local reference inspection. Generation never depends on a video."""

import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image

REFERENCE = Path("references/virtual-loom-3d-demo.mp4")
VIEWS = {2: "overview", 15: "deck", 25: "cameras", 52: "fans", 62: "toolhead"}


def extract_frames(
    video: Path = REFERENCE, output: Path = Path("workspace/video_frames")
) -> list[Path]:
    if not video.is_file():
        return []
    binary = shutil.which("ffmpeg")
    if not binary:
        raise RuntimeError("请安装 ffmpeg 或将它加入 PATH")
    output.mkdir(parents=True, exist_ok=True)
    paths = []
    records = []
    for second, view in VIEWS.items():
        target = output / f"{second:02d}-{view}.png"
        command = [
            binary,
            "-nostdin",
            "-v",
            "error",
            "-ss",
            str(second),
            "-i",
            str(video),
            "-frames:v",
            "1",
            "-f",
            "image2pipe",
            "-c:v",
            "png",
            "pipe:1",
        ]
        result = subprocess.run(command, check=False, capture_output=True, timeout=90)
        if result.returncode or not result.stdout:
            raise RuntimeError(
                f"{video} @ {second}s 无有效画面 {result.stderr.decode(errors='replace')}"
            )
        target.write_bytes(result.stdout)
        with Image.open(target) as frame:
            frame.verify()
            records.append(
                {"second": second, "view": view, "path": target.name, "size": frame.size}
            )
        paths.append(target)
    (output / "index.json").write_text(
        json.dumps({"video": str(video), "views": records}, ensure_ascii=False, indent=2),
        encoding="utf8",
    )
    return paths
