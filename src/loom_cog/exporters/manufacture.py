"""Create order files and Chinese shop-floor documentation from the same build."""

from collections import Counter
from dataclasses import asdict
from pathlib import Path

from loom_cog import cots
from loom_cog.assemblies.stock import Beam, beams, cross_beam
from loom_cog.build import Build
from loom_cog.parts.z_head_carriage import Head
from loom_cog.specs import Specs

from .single import write_json, write_part


def cut_list(job: Build) -> list[Beam]:
    h = Head(job.cfg, job.process)
    neutral_y = job.cfg.frame.machine.work_area_mm.center[1]
    return beams(job.cfg) + [cross_beam(job.cfg, h.beam_y + neutral_y)]


def budget(job: Build) -> float:
    p = job.cfg.purchasing
    length = sum(b.length for b in cut_list(job)) / 1000
    return round(sum(r.count * r.unit_cny for r in p.lines) + p.extrusion_cny_per_m * length, 2)


def measuring(cfg: Specs) -> str:
    p, c = cfg.phone, cfg.cots
    u, b = p.usb_port_keepout, p.camera_bump_keepout
    s = c.solenoid_actuator
    hand, sentry = c.hand_camera_uvc, c.sentry_camera_4k
    box = c.control_box
    bridge = c.y_bridge
    stack = cots.IdlerStack(cfg)
    idler, drive = c.gt2_idler_pulley, c.gt2_drive_pulley
    hw = c.vise_hardware
    stations = []
    for slot in cfg.frame.phone_slots.layout:
        phone = cfg.phone_for(slot)
        w = phone.body.width_mm
        h = phone.body.height_mm
        t = phone.body.thickness_mm
        stages = c.solenoid_actuator.stroke_mm + cfg.vise.min_thickness_mm - t
        stations.append(
            f"| {slot.slot_id} | {phone.model_id} | {w:g} × {h:g} × {t:g} | {slot.center_x_mm + cfg.vise.left:g} | {slot.center_y_mm - cfg.vise.bottom:g} | {stages:.2f} | {'实测' if phone.verified else '待测'} |"
        )
    rows = "\n".join(stations)
    return f"""## 手机与虎钳放样

机控坐标单位 mm。实机先校准笔尖，触屏行程仅供限程和顺应性复核。

| 槽号 | 档案 | 宽 × 长 × 厚 | 左垫面 X | 底边 Y | 触屏行程 | 标记 |
|---|---|---|---:|---:|---:|---|
{rows}

## 下单前卡尺复核清单

尺寸单位 mm。下列数值是本次模型的输入。请记录型号、批次、测量人和日期。先改对应 YAML，再把实测项目的来源改成测量记录，确认后设 verified 为 true 并解除 verify_before_order 标记。

- [ ] **试片与五金**。按列试 M3、M4、M5。按行记录紧配孔、补偿孔与六角槽、宽松孔、腰孔。核对真实头径、头高、螺母对边与厚度，验证垫圈和扳手操作空间，再更新 processes.yaml。
- [ ] **型材与板材**。量 2020 槽口、深度、槽唇、T 母可用啮合深度和实际外宽。核对下料直角度、梁距、台面板厚与平面度。四只脚座标称受载高 {c.frame_foot.installed_height_mm:g}，核对端面接口、平稳性及电控箱底部离桌间隙。确认垫片压缩后仍有净空，按叠厚重新选螺钉长度。
- [ ] **八台手机逐台量**。默认 {p.model_id}，外廓 {p.body.width_mm:g} × {p.body.height_mm:g} × {p.body.thickness_mm:g}，圆角 R{p.body.corner_radius_mm:g}。核对屏幕四边、各键起止与凸出、保护膜和壳。背摄距左/上 {b.from_left_mm:g}/{b.from_top_mm:g}，占地 {b.width_mm:g} × {b.height_mm:g}，凸出 {b.protrusion_mm:g}。检查六托点受力和背部风道。
- [ ] **虎钳**。核对预弯头宽度和下穿距离、镜组距左右边的小余量、按键禁区与 24–114 mm 窗口。复核两颗沉头螺钉、导向凸键、低头手轮（Ø{hw.knob_diameter_mm:g} × {hw.knob_depth_mm:g}）与 T 母（方颈边长 {hw.neck_width_mm:g}、高 {hw.neck_height_mm:g}，肩部 {hw.foot_width_mm:g} × {hw.foot_length_mm:g} × {hw.foot_thickness_mm:g}，长边跨槽）。核对肩面跨槽宽度、螺纹啮合和松一圈的防转效果。实装最高点不得超过 9.5 mm。
- [ ] **弯头**。USB-C 中心横偏 {u.offset_from_center_x_mm:g}，插头 {u.plug_width_mm:g} × {u.plug_thickness_mm:g}，向前伸出 {u.elbow_reach_mm:g}，总路径 {u.plug_and_bend_length_mm:g}。带线实插，核对向背面转折方向和下穿包络。
- [ ] **运动**。MGN12H 孔距 {c.linear_rail_mgn12h.hole_pitch_x_mm:g} × {c.linear_rail_mgn12h.hole_pitch_y_mm:g}，核对滑块与导轨装好后的总高、偏心和有效行程。端座包络 {bridge.width_mm:g} × {bridge.depth_mm:g} × {bridge.height_mm:g}，内移 {bridge.inboard_mm:g}。核对端座承台、转向轮高度、GT2 压条孔距和皮带路径。电机孔距 {c.stepper_nema17.mounting_pitch_mm:g}，止口 Ø{c.stepper_nema17.pilot_boss_diameter_mm:g}，复核轴径、轴长、带轮、惰轮孔和隔套。
- [ ] **带轮叠高**。同步轮 Ø{drive.outer_diameter_mm:g} × {drive.total_height_mm:g}，内孔 {drive.bore_diameter_mm:g}，带中心距轮底 {drive.belt_centre_from_base_mm:g}。惰轮 Ø{idler.outer_flange_diameter_mm:g} × {idler.total_height_mm:g}，孔径 {idler.bore_diameter_mm:g}。核对 M5 × {idler.axle_length_mm:g} 轴光杆段、锁母有效啮合、下垫 {idler.washer_thickness_mm:g}、底隔套 {stack.base:g}、层间隔套 {stack.between:g}、顶垫 {idler.top_shim_mm:g}。检查 Ø{idler.sleeve_outer_mm:g} 隔套只抵住轴承内圈，手转无卡滞，两层带中心距 {2 * cfg.frame.machine.motion.belt_half_pitch_mm:g}。
- [ ] **执行器**。{s.body_width_mm:g} × {s.body_depth_mm:g} × {s.body_height_mm:g}，背孔横距 {s.mounting_hole_pitch_mm:g}，核对孔向、孔深、杆径、断电伸长 {s.stylus_total_extension_mm:g}、有效行程 {s.stroke_mm:g}、软头直径及受压变形。
- [ ] **相机**。手眼板 {hand.pcb_width_mm:g} × {hand.pcb_height_mm:g} × {hand.pcb_thickness_mm:g}，哨兵壳 {sentry.body_width_mm:g} × {sentry.body_depth_mm:g} × {sentry.body_height_mm:g}。孔距 {hand.mounting_hole_pitch_mm:g}/{sentry.mounting_hole_pitch_mm:g}，核对安装螺纹、镜筒外径与伸出、背面元件、插线空间。另用标定板实拍有效视场、畸变、焦距与工作距离，确认哨兵水平半角 {sentry.fov_half_angle_deg:g}° 和 16∶9 裁切。
- [ ] **散热与电控**。风扇厚 {c.cooling_fan_120.thickness_mm:g}，四孔距 {c.cooling_fan_120.hole_pitch_mm:g}、孔径 {c.cooling_fan_120.hole_diameter_mm:g}。确认胶垫硬度与实际厚度。箱体 {box.width_mm:g} × {box.depth_mm:g} × {box.height_mm:g}，孔距 {box.mounting_hole_pitch_x_mm:g} × {box.mounting_hole_pitch_z_mm:g}，从箱内复核螺钉、接口、开关、通风和线束出线空间。

仍待确认的配置项（含未选模板）为 {", ".join(cfg.verify_before_order) or "无"}。
"""


def bom(job: Build) -> str:
    cfg = job.cfg
    lines = [
        "# Loom Cog · 加工与采购清单",
        "",
        "**打样版，待实测。** 先订试片，再试装单槽和单个执行头。复核并重新编译后才批量下单。",
        "",
        "## 定制件",
        "",
        "优先交付 STEP，3MF 为同件备选，不重复下单。底板交付 1∶1 毫米 DXF，FR4 优先询专业 CNC 板切。由工厂确认刀径、内角、补偿与材料适用性。",
        "",
        "| 品名 | 工艺 | 件数 | 单重 g | 单价 元 | 小计 元 | 上传文件 |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    hardware: Counter[str] = Counter()
    for key, part in job.parts.items():
        r = job.reports[key]
        stock = cfg.processes[part.process]
        ext = "dxf" if stock.category == "sheet_cut" else "step"
        n = job.count(key)
        lines.append(
            f"| {part.display_name} | {stock.display_name} | {n} | {r.mass_g:.2f} | "
            f"{r.unit_price_cny:.2f} | {n * r.unit_price_cny:.2f} | [{key}.{ext}]({key}/{key}.{ext}) |"
        )
        for item, count in part.hardware.items():
            hardware[item] += n * count
    lines.extend(
        [
            "",
            (
                f"**本包定制小计 {job.price:.2f} 元，净重 {job.mass:.2f} g。** "
                "按每件取起步价与计算价的较大值，打印按净克重，板材按矩形毛坯面积。价格来自 processes.yaml，实际以供应商报价为准。"
            ),
            "",
        ]
    )
    if job.assembly:
        hardware["3 mm 硬垫隔套 Ø12 / Ø5.3"] = 10
        lengths = Counter(beam.length for beam in cut_list(job))
        length = sum(size * n for size, n in lengths.items()) / 1000
        lines.extend(
            [
                "## 2020 下料单",
                "",
                "| 长度 mm | 根数 | 用途（对应 assembly.json） |",
                "|---:|---:|---|",
            ]
        )
        for size, n in sorted(lengths.items()):
            names = "、".join(b.name for b in cut_list(job) if b.length == size)
            lines.append(f"| {size:g} | {n} | {names} |")
        lines.extend(
            [
                "",
                f"净长 {length:.3f} m，另计锯缝与修端。建议供应商定尺切割。",
                "",
                "## 标准件与预算假设",
                "",
                (
                    "下列单价来自 purchasing.yaml 的预算占位值，未询价。手机、运输、返工、工时及加工附加费另计。"
                    "五金与传动套包已含下方展开项，勿重复计价。"
                ),
                "",
                "| 采购项目 | 数量 | 假设单价 元 | 金额 元 |",
                "|---|---:|---:|---:|",
                f"| 2020 型材 | {length:.3f} m | {cfg.purchasing.extrusion_cny_per_m:.2f} | {length * cfg.purchasing.extrusion_cny_per_m:.2f} |",
            ]
        )
        for entry in cfg.purchasing.lines:
            lines.append(
                f"| {entry.name} | {entry.count} | {entry.unit_cny:.2f} | {entry.count * entry.unit_cny:.2f} |"
            )
        lines.extend(
            [
                "",
                f"**外购预算 {budget(job):.2f} 元，含试片及整机定制的合计预算 {job.price + budget(job):.2f} 元。**",
                "",
            ]
        )
    lines.extend(["## 随件五金展开", "", "| 规格与套件 | 件 / 套 |", "|---|---:|"])
    lines.extend(f"| {item} | {n} |" for item, n in sorted(hardware.items()))
    pads: Counter[tuple[str, str, str]] = Counter()
    for key, part in job.parts.items():
        if part.anchor != "slot":
            continue
        for label, insert in part.inserts.items():
            if not label.startswith("pad_"):
                continue
            dims = sorted(round(v, 4) for v in insert.bounding_box().size)
            use = {"back": "底托", "side": "侧挡", "stop": "底挡", "top": "顶挡"}[
                label.split("_")[1]
            ]
            pads[part.display_name, use, f"{dims[2]:g} × {dims[1]:g}"] += job.count(key)
    if pads:
        lines.extend(
            [
                "",
                "## 夹具自粘垫裁切",
                "",
                f"厚度 {cfg.cots.silicone_pad.thickness_mm:g} mm，含背胶。以下为五金表中自粘垫的分配。先试一槽，贴合后测背面标高和镜头净空。",
                "",
                "| 零件 | 位置 | 长 × 宽 mm | 片数 |",
                "|---|---|---:|---:|",
            ]
        )
        lines.extend(f"| {name} | {use} | {size} | {n} |" for (name, use, size), n in pads.items())
    return "\n".join([*lines, "", measuring(cfg)])


def manufacture(folder: Path, job: Build) -> None:
    from .guide import guide

    folder.mkdir(parents=True, exist_ok=True)
    records = []
    for key, part in job.parts.items():
        report = job.reports[key]
        write_part(folder, part, report, job.cfg, job.count(key))
        records.append(
            {
                "part_id": key,
                "quantity": job.count(key),
                "manifest": f"{key}/manifest.json",
                "process": part.process,
                "display_name": part.display_name,
                **asdict(report),
            }
        )
    if job.assembly:
        write_json(
            folder / "assembly.json",
            {
                "frame": "CAD mm, deck top Z=0, rear +Y",
                "reference_pose": {
                    "stylus_xy_mm": job.cfg.frame.machine.work_area_mm.center,
                    "tip": "retracted",
                    "solid_count": len(job.scene),
                    "volume_mm3": sum(s.volume for s in job.scene.values()),
                },
                "beams": [asdict(beam) for beam in cut_list(job)],
                "mounts": {
                    key: [asdict(m) for m in group] for key, group in job.placements.items()
                },
                "checks": asdict(job.assembly),
            },
        )
    (folder / "MASTER_BOM.md").write_text(bom(job), encoding="utf8")
    (folder / "ASSEMBLY_GUIDE.md").write_text(guide(job), encoding="utf8")
    write_json(
        folder / "manifest.json",
        {
            "generated_by": "loom-cog",
            "unit": "mm",
            "parts": records,
            "custom_total_cny": job.price,
            "custom_mass_g": job.mass,
            "cots_allowance_cny": budget(job) if job.assembly else None,
            "verify_before_order": list(job.cfg.verify_before_order),
            "assembly_report": "assembly.json" if job.assembly else None,
        },
    )
