"""Package only the files needed for each order. Prices stay in the internal BOM."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from loom_cog.build import Build
from loom_cog.checks import Rejected


def _seal(path: Path, inputs: list[Path], note: str = "") -> None:
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as package:
        if note:
            package.writestr("ORDER.txt", note.encode("utf-8-sig"))
        for src in inputs:
            package.write(src, src.name)
    with ZipFile(path) as verify:
        if verify.testzip() is not None:
            raise Rejected(f"incomplete package {path.name}")


def bundles(stage: Path, job: Build, twin: bool) -> None:
    folder = stage / "orders"
    folder.mkdir()
    batches: dict[str, list[str]] = {}
    for key, part in job.parts.items():
        name = (
            "00_coupon"
            if not part.anchor
            else (
                "02_sheet"
                if job.cfg.processes[part.process].category == "sheet_cut"
                else "01_print"
            )
        )
        batches.setdefault(name, []).append(key)
    for name, keys in batches.items():
        sheet = name == "02_sheet"
        stock = job.cfg.processes[job.parts[keys[0]].process]
        finish = (
            "FR4 请优先核对 CNC 路径、刀径和边缘处理。"
            if stock.color_hint.startswith("fr4")
            else "请确认切割工艺、表面处理和边缘去毛刺。"
            if sheet
            else "哑光黑，清粉去毛刺，保留孔槽尺寸，无打印螺纹。"
            if "pa12" in stock.color_hint
            else "清洗、后固化并去除支撑，保留孔槽尺寸，无打印螺纹。"
        )
        note = [
            "Loom Cog  /  询价清单",
            "单位 mm，按原尺寸 1∶1。请先确认工艺、公差和交付表面，待买方书面确认再开工。",
            finish,
            "",
        ]
        files = []
        for key in keys:
            stock = job.cfg.processes[job.parts[key].process]
            file = stage / "manufacture" / key / (key + (".dxf" if sheet else ".step"))
            files.append(file)
            note.append(f"{file.name}    × {job.count(key)} 件    {stock.display_name}")
        _seal(folder / (name + ".zip"), files, "\r\n".join(note) + "\r\n")
    if twin:
        _seal(stage / "twin.zip", sorted((stage / "twin").iterdir()))
