"""Assembly instructions use the same datums as the geometric gates."""

from loom_cog import cots
from loom_cog.assemblies.layout import guide_height
from loom_cog.assemblies.stock import cross_beam
from loom_cog.build import Build
from loom_cog.parts.deck_plate import stiffener_points, supports
from loom_cog.parts.gantry_and_enclosure_kit import drive_levels
from loom_cog.parts.sentry_boom_kit import datums
from loom_cog.parts.z_head_carriage import Head

from .bundles import motor_checks
from .manufacture import ACRYLIC_WARNING, assembly_limits, cut_list, deck_spacer_height


def _setting_out(job: Build) -> str:
    if job.assembly is None:
        return ""
    cfg = job.cfg
    cx, cy = cfg.frame.machine.work_area_mm.center
    limits = job.assembly.travel_mm
    gap = min(g for k, g in limits.items() if k.endswith("release margin"))
    rows = [
        "## 6　型材放样与关键净空",
        "",
        f"采用机控方向，Y 向前。各坐标为型材中心线两端，以台面为零高。活动梁按笔轴停在 ({cx:g}, {-cy:g}) 的姿态列出。侧梁编号 0 在左，1 在右。相同长度的构件请先标号再装配。",
        "",
        "| 标号 | 长度 | 起点 (X, Y, Z) | 终点 (X, Y, Z) |",
        "|---|---:|---|---|",
    ]
    for beam in cut_list(job):
        x, y, z = beam.start
        ex, ey, ez = [
            v + (beam.length if axis == beam.axis else 0)
            for v, axis in zip(beam.start, "XYZ", strict=True)
        ]
        rows.append(
            f"| {beam.name} | {beam.length:g} | {x:g}, {-y:g}, {z:g} | {ex:g}, {-ey:g}, {ez:g} |"
        )
    rows.extend(
        [
            "",
            "以下是标称几何余量。加载后须在实机上复核。",
            "",
            f"- 挂架底到桌面 {limits['rack to bench']:.2f}。四只脚座均需接触桌面。",
            f"- 滑块全开与邻槽的保守余量至少 {gap:.2f}。两槽相邻试装，松夹时先松螺钉再移动。",
            f"- X 滑块到导轨末端最小余量 {limits['X guide end margin']:.2f}，Y 滑块为 {min(limits['Y guide 0 end margin'], limits['Y guide 1 end margin']):.2f}。限位、止动件和减速距离另行实测。",
            f"- 背板到两端座至少 {min(limits['plate to bridge 0'], limits['plate to bridge 1']):.2f}，X 梁到后立柱 {limits['beam to mast']:.2f}。装角码、压条、线束后再次手推全程检查。",
        ]
    )
    return "\n".join(rows) + "\n\n"


def guide(job: Build) -> str:
    cfg = job.cfg
    f, c = cfg.features, cfg.cots
    m = cfg.frame.machine
    z = m.levels_z_mm
    levels = drive_levels(cfg)
    stack = cots.IdlerStack(cfg)
    idler = c.gt2_idler_pulley
    h = Head(cfg, job.process)
    _, _, stage = datums(cfg)
    cam = c.sentry_camera_4k
    side, middle = len(supports(cfg)), len(stiffener_points(cfg))
    motor = "\n\n".join(f"**{note}**" for note in motor_checks(cfg, job.process))
    slots = "、".join(
        f"{s.slot_id[-2:]} ({s.center_x_mm:g}, {s.center_y_mm:g})"
        for s in cfg.frame.phone_slots.layout
    )
    partial = (
        ""
        if job.assembly
        else "**选件包仅校验列出的单件。下文为整机安装参考，整机干涉需另跑全量构建。**\n\n"
    )
    return f"""# Loom Cog · 打样装配手册

{partial}所有长度以 mm 计。机控坐标从工作区左后角起算，X 向右、Y 向前。下文高度均相对台面。assembly.json 中的 CAD 坐标 Y 向后，符号与机控 Y 相反。四视图供检查，尺寸以 STEP 和 DXF 为准。

## 1　试片与开工条件

1. 仅加工与批量同工艺的 tolerance_coupon。螺母槽朝上、腰孔在前、防转键在右下。左至右试 M3、M4、M5，后至前依次为紧孔、带六角槽的补偿孔、宽松孔和腰孔。
2. 用实际螺钉试插、装螺母并检查防转键入槽。按 MASTER_BOM.md 完成卡尺复核并回填规格。复验后再下单。将螺钉长度与有效牙深、垫片及 T 母叠厚逐一比对，避免顶底。
3. 对照各件 inspection.png 检查方向，去毛刺、清理孔内残粉，抽检板厚和平整度。请先断电装配，复核开放挂架上的绝缘支座与护罩。

{assembly_limits(cfg)}

## 2　机架与台面

将四只配套脚座装在立柱底面，含防滑垫的受载总高按 {c.frame_foot.installed_height_mm:g} 计。先按实际连接方式核对型材端面。未装脚座时，挂架会低于柱底。

1. 柱心 X 为 {m.rails_mm.left:g}/{m.rails_mm.right:g}，机控 Y 为 {m.rails_mm.back:g}/{m.rails_mm.front:g}。按下料表预埋 T 母，角码连接下、中、上三层，梁中心高依次为 {z.lower_rail_center_z - z.deck_top_z:g}、{z.mid_rail_center_z - z.deck_top_z:g}、{z.upper_gantry_rail_z - z.deck_top_z:g}。校对两条对角线和四脚共面，再交叉紧固。
2. 底板哑光面朝上，检查激光切缝与裂纹，板边六腰孔中心调节行程 2。下框四角与两纵托梁的四个内角各预留 20 × 20 × 20 的金属角码包络。前后横梁跨入板边各 4，沿搭接处居中贴 420 × 3 × 3 硬质 EPDM 垫条（含胶），与硬垫隔套齐平。弯头伸出 5.5，线径 3，线心在靠山前 4 穿过 14 × 6 长圆槽，先穿裸线尾再接端子。
3. 中层横档接两根纵托梁，在 Y={cfg.frame.deck_plate.stiffener_y_mm:g} 加一根 2020 中梁，端部用内连接锁到两纵梁。两侧 {side} 处和中梁 {middle} 处各垫 {deck_spacer_height(cfg):g} mm 硬垫隔套，预埋 T 母。对照第 3 节提前穿线并装好固定底座、滑块及方颈 T 母，用 {side + middle} 颗 M5 均匀锁板。加载后复测板中央挠度与敲击振动。

## 3　手机与走线

1. 各槽最大外廓中心为 {slots}，底边在中心前方 {-cfg.vise.bottom:g}。头朝后，USB 口朝前。仅使用实测通过按键、镜头、充电及散热避让检查的机型。左右壁仅在距底 12–24 和 114–126 处高出背面。按采购表给每槽两侧、底部、顶部及六个托点裁贴厚 {c.silicone_pad.thickness_mm:g} 的硅胶，贴后背面标高 {f.pad_lift_mm:g}。
2. 在底板装上机架之前，按每槽两个圆孔用 M4×12 90° 沉头螺钉和六角螺母永久固定左下 L 座。**{ACRYLIC_WARNING}** 左垫面在槽心左侧 {-cfg.vise.left:g}。检查两处螺钉头低于托耳。此后任何机型都保持底座不动。
3. 将两只方颈 T 母平放在装配台，肩面朝上，放下底板使方颈分别进入 X、Y 锁紧槽。让出底座紧固件的突出高度。各压块两条凸键装入对应导槽，从正上方各放一片平垫再旋入一颗 M4×{c.vise_hardware.lock_length_mm:g} 内六角螺钉。螺母肩面贴板底，方颈卡在槽内防转。验证旋松一圈仍保持啮合，全程不用手扶板下螺母。
4. 用内六角扳手把两颗螺钉各松一圈，退开压块，手机贴左靠底。沿底边右侧推 X 压块、手指保持轻压并从上拧紧，再推 Y 压块至贴顶锁紧。换机只调这两块，切勿把螺钉完全旋出。USB-C 弯头向背面下穿，线缆绑到静止梁。检查六处承托、侧键回弹、镜头悬空和风道，记录屏幕位置与玻璃高度。

## 4　CoreXY 与执行头

{motor}

1. 在侧梁装两根 {c.linear_rail_mgn12h.guide_length_mm:g} 长 Y 导轨和滑块，配高 {c.y_bridge.height_mm:g} 的横梁端座。Y 轨后端机控 Y=-85。前侧 X 导轨长 500、两端各伸出 10。X 梁长度 {cross_beam(cfg, h.beam_y).length:g}，梁中心高 {guide_height(cfg):g}，比笔轴向后 {h.beam_y:g}。手推全程复核平行度、端座导轮及后立柱净空。
2. 后驱动座和前张紧座均从侧梁外面安装，先在每对 M5 与侧梁间垫 {c.y_bridge.spacer_mm:g} 隔套，再装电机。左后座与两前座选距台肩 {levels[0]:g} 的一排，右后座用 {levels[1]:g} 一排。皮带中心相对 X 梁为 ±{m.motion.belt_half_pitch_mm:g}。前端双层惰轮在槽中先居中，为张紧留余量。
   M5 × {idler.axle_length_mm:g} 轴由下穿过角座，往上依次装 {idler.washer_thickness_mm:g} 平垫、{stack.base:g} 隔套、下惰轮、{stack.between:g} 隔套、上惰轮、{idler.top_shim_mm:g} 内圈垫和锁母。按实测轴承内圈高度选隔套和薄垫片。左右两组对准同一层的带中心，检查紧固后两轮均能独立旋转。
3. z_carriage_plate 以四颗 M3 对上 MGN12H。两根金属齿形压条接 GT2，按所购 CoreXY 端组绕带图分层穿带。每只惰轮座从底部装两只 M3 六角母，用长柄 1.5 内六角由两端旋入 M3×{idler.tension_screw_length_mm:g} 平端紧定螺钉，顶住 M5 圆柱头侧面。先松轴和前顶丝，再调靠电机一侧顶丝将轴推向前方（中心 ±{f.tensioner_travel_mm / 2:g}）。交替张紧，回拧前顶丝抵紧，再锁 M5 轴。检查齿面、包角、导轮共面及对角移动。
4. 将电磁铁装入 solenoid_mount，再把座对锁在背板下端。经中央窗口调背孔高度。断电先手动核对全行程。模型笔尖回位高 {guide_height(cfg) + h.screen_z + c.solenoid_actuator.stroke_mm:.2f}，落下高 {guide_height(cfg) + h.screen_z:.2f}，实机从抬高端逐步试触，验证回位和软头变形。跨机时必须先完全回位。对厚度 T 的手机，名义触屏行程为 {c.solenoid_actuator.stroke_mm + cfg.vise.min_thickness_mm:g} − T。使用有可控限程或足够顺应行程的限力软头，禁止混装时一律用满行程硬压。
5. 先锁手眼支架和背面 umbilical_anchor。背板局部 X=±13、Z=−52 两孔共用 M3×{c.head_hardware.root_bolt_length_mm:g}，背侧用 Ø7 平垫和六角螺母，保留 Ø10 套筒通道。取出工具后再接线、装手眼板，避免板角螺钉挡住前侧批头。镜头朝下，四角隔柱置于 PCB 与 hand_cam_bracket 下表面之间，以 M3×16、两面绝缘垫和防松螺母锁紧。拆卸顺序相反。电磁铁两颗 M3×8 配 Ø7 平垫，确认 ±{f.adjustment_mm / 2:g} 范围内不擦窗框。光心相对笔轴向前 {-h.light[1]:.2f}，台面上方 {m.motion.hand_height_above_deck_mm:g}。用目标点重新标定偏移。

## 5　高空相机、电控与验机

1. 后梁中心装立柱，用 mast_base_gusset 在背面横跨后梁和立柱。顶梁伸向台心，两侧各一片 boom_corner_brace，先找正再对称锁紧。
2. 先把 sentry_cam_mount 的两处 M5 锁入梁底，再装相机并用正交槽微调。光心高 {stage[2] - cam.body_height_mm - cam.lens_protrusion_mm:g}。用八槽角点实拍检验覆盖与振动，必要时停车拍照，移动横梁本身会穿过全景画面。
3. 右前两根下梁底面各预埋两只 M5 T 母。开架长边沿 X，锁线鼻朝右。先绑紧电源和绝缘开关座，四角用 39 mm 隔柱装通用绝缘洞洞板，固定 GRBL、网关、降压和 loom-spark。按 assembly_reference.step 确认插头及可接近性。对照清单核实端子防护和绝缘后再进行电气验收。
4. 压口用硅胶衬紧，扎带只抱外被。沿 X 梁下方水平向左折返，回程在右端座的外露侧面穿过 y_rail_harness_clip，双扎带锚固。经上轨下方转至右外侧，Y 回折段沿外轨向前下引。实测许用半径和往复寿命。右前锁线鼻两条扎带先承力，鼻后留松弛尾段。两后电机插座分别朝 −X/+X，左路另加延长。哨兵线走臂顶、柱后及下框。线束参考点见 twin/manifest.json。
5. 断电手推全程，复测带面、线束、限位和急停。试拍时将笔轴停回机控 Y=0。移动中梁及线束穿过原始全景视锥，不能保证连续无遮挡。复核各槽触屏及满载温升，验证设备失联、超时、过温时逐路切断充电。

{_setting_out(job)}## 验证边界

计算检查覆盖标称实体、关键承力截面、孔位、指定禁区和刚体扫掠包络。转向轮组按外包络核对，线束用几何回折及走廊检验，未模拟带的柔性、螺纹啮合、线束弹性、挠度、疲劳、振动、温升或电气性能。须匹配实际端座接口、带路和电控硬件。"""
