"""Package only the files needed for each order. Prices stay in the internal BOM."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from loom_cog.build import Build
from loom_cog.checks import Rejected
from loom_cog.specs import Specs

PETG = """整单合并 FDM 黑色 PETG，严禁使用 PLA。电机热与持续皮带拉力下需复核蠕变。
层高 0.2 mm，线宽 0.4 mm。受力件（四角座、滑车 4 件、立柱加强件、悬臂肘板、相机座、随动扣）至少 4 圈壁（≥1.6 mm），填充 ≥40%。
开放电控挂架用 4 圈壁、40% 填充。夹具用 3 圈壁、20% 填充。试片用同批同机 4 圈、40% 填充。
前角惰轮座保留 M5 钢螺丝 + 金属隔离套筒贯穿受剪。无打印螺纹，孔槽去支撑，配合面避开接缝。
底座托面朝上。两款角座均以局部 −Y 单侧大筋平面贴床，清理止口与顶丝通道，保留六角母埋槽。
滑车背板以后平面（局部 +Y）贴床，压线口沿通道轴向打印。先确认试片，整批按切片克重结算。"""


def motor_checks(cfg: Specs, process: str) -> list[str]:
    pulley = cfg.cots.gt2_drive_pulley
    base = cfg.frame.machine.motion.pulley_height_mm - pulley.belt_centre_from_base_mm
    plate = cfg.features.heavy_plate_mm
    shaft = (
        f"采购 17HS4401 时务必确认出轴长度 ≥ {base + pulley.total_height_mm:g} mm"
        f"（从电机安装面起量，角座 {plate:g} mm + 间隙 {base - plate:g} mm"
        f" + 带轮 {pulley.total_height_mm:g} mm）。"
        "若实发 22 mm 短轴，须将轮毂朝下试装，复核带面中心与顶丝咬合，未通过不得使用。"
    )
    checks = [shaft]
    if cfg.processes[process].color_hint == "matte_petg_black":
        checks.append(
            "PETG 电机角座防热蠕变：TMC2208/2209 驱动电流须 ≤ 0.8 A RMS，并开启待机降流。"
            "满载实测电机外壳温度，超过 55°C 须停机，防止悬臂角座热蠕变。"
        )
    return checks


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
        if "nema17_corner_mount" in keys:
            note.extend(motor_checks(job.cfg, job.process))
        files = []
        for key in keys:
            stock = job.cfg.processes[job.parts[key].process]
            file = stage / "manufacture" / key / (key + (".dxf" if sheet else ".step"))
            files.append(file)
            note.append(f"{file.name}    × {job.count(key)} 件    {stock.display_name}")
        _seal(folder / (name + ".zip"), files, "\r\n".join(note) + "\r\n")
    if twin:
        _seal(stage / "twin.zip", sorted((stage / "twin").iterdir()))
