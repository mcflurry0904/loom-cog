# references/ 参考视频预留目录

请将你录制的 `virtual-loom-3d` 运行演示视频按如下精确文件名放入本目录：

```text
references/virtual-loom-3d-demo.mp4
```

## 为什么放在这里？

- `.gitignore` 已自动忽略 `references/*.mp4`（及 `.mov` / `.mkv` / `.avi`），防止几十 MB 的视频文件污染 Git 历史。
- CodeX 与 `loom-cog inspect-video` 会默认读取 `references/virtual-loom-3d-demo.mp4`，自动按关键时间点抽帧至 `workspace/video_frames/`，对照 `docs/VIDEO_DECONSTRUCTION.md` 核查每个子系统的视觉比例、装配关系与潜在干涉。
- 即使在无视频文件的 CI 或克隆环境中，`loom-cog` 的全部建模与自动化测试也完全依靠 `specs/` 下的结构化参数独立运行，不受影响。
