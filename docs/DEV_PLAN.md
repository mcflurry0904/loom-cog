# V1 开发与验收路线

里程碑顺序和提交纪律见 [.agent/PLAN.md](../.agent/PLAN.md) 与 [AGENT.md](../AGENT.md)。各阶段均运行 `ruff check src tests`、`mypy src`、`pytest -v` 并记录取舍。下表按风险定位专项回归。

| 阶段 | 验证对象 | 主要入口 |
|---|---|---|
| M0 环境与规格 | 独立 Python 环境、标称与实测来源、在用和归档手机、可选抽帧 | `tests/test_specs_and_video.py`、`loom-cog validate-specs` |
| M1 实体原语与标准件 | 工艺补偿、安装特征、手机禁区、电机、导轨、相机与视锥 | `tests/test_primitives_and_cots.py` |
| M2 检验与试片 | 水密、孔径通止、壁厚、干涉故障注入，试片、工程图与回读 | `tests/test_checks_and_coupon.py`、`loom-cog coupon` |
| M3 底板与虎钳 | 统一圆角散热窗、亚克力筋宽、前后边支承、固定座和顶锁五金、八槽极限夹持与托耳承压 | `tests/test_deck_and_vise.py` |
| M4 运动与视觉 | 加筋背板、手眼隔柱、微调工具空间、哨兵双肘板、角座摆放、惰轮顶丝、开放挂架、随动转角 | `tests/test_motion_and_vision_parts.py` |
| M5 装配与编译 | 标准件贴合、全行程扫掠、双层横带与两侧纵带、交付物回读和单件隔离 | `tests/test_exporters_and_e2e.py`、`loom-cog build --all --process taobao_fdm_petg --export-twin` |
| M6 复验与记录 | 覆盖率、实体与网格、订单、挂载契约和参考装配复核 | `scripts/verify_all.ps1`、`python scripts/inspect_v1.py`、[验收清单](../.agent/ACCEPTANCE.md) |

完整命令与覆盖率要求见 [测试与验收](TESTING_AND_ACCEPTANCE.md)。配置变化后重新生成整机制造包与孪生包，并在 [验收记录](../reports/final_summary.md) 中区分解析几何通过项和待实测项。
