# V1 执行路线 M0 → M6

各里程碑按 `AGENT.md` 执行静态、类型和单测门禁，更新进度、机械取舍记录并提交。只在本仓库内写入。规格与试片结果优先于参考视频比例。

## M0　环境、配置与参考影像

1. 用 Python 3.11+ 创建独立 `.venv`，按 `pyproject.toml` 安装开发依赖，核验 CAD、图纸、网格和测试工具。
2. 用 Pydantic v2 严格加载 `specs/`。通过 `loom-cog validate-specs` 区分在用待测项与未引用模板。无实测记录的标称输入须保持 `verified: false`。
3. `loom-cog inspect-video` 可选抽帧，缺片则继续离线工作。只读核对上游坐标定义，按固定底座契约锁定本仓库的八个槽心。

## M1　机械原语与标准件包络

1. 在 `primitives/` 实现工艺补偿通孔、沉头孔、腰槽、防转键、螺母槽、加强筋与减重窗。孔径、壁厚和配合间隙读取工艺配置。
2. 建立型材、角码、手机与五类禁区、执行器、两类相机及视锥、滑块、电机、带轮和五金包络。定制件与外购件分别建模。运行 `tests/test_primitives_and_cots.py`。

## M2　物理门禁、四视图与公差试片

1. 在 `checks/` 校验有效水密实体、布尔交集、孔轴和实测开口宽径、通规通过性、承力截面、加工尺寸、克重与估价。故障注入须能拦截过小与过大孔。
2. 从 B-Rep 离线绘制前、顶、侧和等轴测四视图。用 `loom-cog coupon` 导出 `tolerance_coupon` 的 STEP、3MF、PNG 和清单并回读。

## M3　通用底板和三件式虎钳

1. 在 `parts/phone_vise.py` 实现固定基准座和 X、Y 滑块。验证沉头固定螺钉、方颈滑母、顶锁螺钉与上下平垫圈、松开一圈的啮合及限高。
2. 在 `parts/deck_plate.py` 从同一组轮廓生成 3 mm 亚克力 STEP 和 DXF。八槽通用窗按最小机身和导键净距生成。检查中梁、侧托与前后边支承。
3. 用 `tests/test_deck_and_vise.py` 验证八槽极限机型、闭合与全开、底托耳承压、充电下穿和最小实体筋宽。

## M4　滑车、悬臂、传动和电控布线

1. `parts/z_head_carriage.py` 实现纵筋背板、电磁铁微调座、带隔柱的手眼支架、随动线压口。检查镜头高度、视锥、压条与紧固工具净空、弹簧笔头顺应行程。
2. `parts/sentry_boom_kit.py` 实现跨梁底座、双侧肘板与相机微调座。验证停车视场和承力截面。
3. `parts/gantry_and_enclosure_kit.py` 与 `parts/wiring_kit.py` 实现单侧大筋电机座、金属顶丝张紧座、开放电控挂架与随动端扣。检查安装面、张紧行程、电源端子净距和双半圆扁线折返。
4. 运行 `tests/test_motion_and_vision_parts.py`，检查实体、装配关系和成形方向。

## M5　整机装配与双路编译

1. 在 `assemblies/` 验证固定件、五金、手机、头部、悬臂、驱动与线束的贴合及零干涉。覆盖 XY 行程、两层横带和两侧纵带。区分停车光路和移动时可见性。
2. 在 `exporters/` 输出制造资料、订单、复核用装配 STEP 与总览图、Three.js Y-up 挂载清单和 GLB。单件构建与整机发布目录隔离。
3. 运行 `tests/test_exporters_and_e2e.py` 回读实体、板材、网格和清单，核对坐标、独立发布和预算。

## M6　离线复验与交付

依次执行以下命令。PowerShell 脚本内含规格验证、试片、全量双路编译和发布审计。

```powershell
ruff check src tests
mypy src
pytest -v --cov=loom_cog --cov-report=term-missing
pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/verify_all.ps1
python scripts/inspect_v1.py
```

按 [验收清单](ACCEPTANCE.md) 记录退出码、覆盖率、预算与实测边界至 `reports/final_summary.md`。核对发布文件、未实测清单与同级仓库只读边界，运行产物不得入 Git。
