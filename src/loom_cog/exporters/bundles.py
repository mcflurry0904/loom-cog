"""Package only the files needed for each order. Prices stay in the internal BOM."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from loom_cog.build import Build
from loom_cog.checks import Rejected

PETG = """整单合并 FDM 黑色 PETG，严禁使用 PLA。电机热与持续皮带拉力下需复核蠕变。
层高 0.2 mm，线宽 0.4 mm。受力件（四角座、滑车 4 件、立柱加强件、悬臂肘板、相机座、随动扣）至少 4 圈壁（≥1.6 mm），填充 ≥40%。
夹具与开放电控挂架用 3 圈壁、20% 填充。试片用同批同机 4 圈、40% 填充。
前角惰轮座保留 M5 钢螺丝 + 金属隔离套筒贯穿受剪。无打印螺纹，孔槽去支撑，配合面避开接缝。
底座托面朝上。角座侧放使肘部受力沿层内，压线口沿通道轴向打印。先确认试片，整批按切片克重结算。"""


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
    if "00_coupon" in batches and "01_print" in batches:
        batches["01_print"] += batches["00_coupon"]
    for name, keys in batches.items():
        sheet = name == "02_sheet"
        stock = job.cfg.processes[job.parts[keys[0]].process]
        finish = (
            "3 mm 哑光磨砂黑亚克力，激光切割并补偿切缝，成品筋宽 ≥6 mm，检查裂纹。"
            if stock.color_hint == "acrylic_matte_black"
            else "请确认切割工艺、表面处理和边缘去毛刺。"
            if sheet
            else PETG
            if stock.color_hint == "matte_petg_black"
            else "清洗、后固化并去除支撑，保留孔槽尺寸，无打印螺纹。"
        )
        note = [
            "Loom Cog  /  询价清单",
            "单位 mm，按原尺寸 1∶1。请先确认工艺、公差和交付表面，待买方书面确认再开工。",
            finish,
            "",
        ]
        if not sheet:
            note.append("00_coupon 为可选单独打样包。整单已含试片，若已先打样请扣除，不重复加工。")
        files = []
        for key in keys:
            stock = job.cfg.processes[job.parts[key].process]
            file = stage / "manufacture" / key / (key + (".dxf" if sheet else ".step"))
            files.append(file)
            note.append(f"{file.name}    × {job.count(key)} 件    {stock.display_name}")
        _seal(folder / (name + ".zip"), files, "\r\n".join(note) + "\r\n")
    if twin:
        _seal(stage / "twin.zip", sorted((stage / "twin").iterdir()))
