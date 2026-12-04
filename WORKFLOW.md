# 讲解动画制作工作流（Explainer Animation Workflow）

这是一套以**文案驱动、里程碑门禁、代码可复现**为核心的技术讲解动画工作流。每个阶段都需要人工拍板后再进入下一阶段，避免后期大规模返工。

## 目录约定

```text
.
├── WORKFLOW.md                    # 本工作流规范
├── PRD.md                         # 当前视频的定位、视觉与技术规格
├── script.md                      # 审稿版文案（口播 + 画面 + 音效 + 读音）
├── script.yaml                    # 机读版文案（带【cue】动作锚点，供 TTS/渲染使用）
├── skills/
│   └── explainer-writer/          # 技术讲解视频写稿规范与自检清单
├── assets/                        # 参考图、像素拆件、BGM、音效（大文件视情况忽略）
├── pipeline/                      # TTS 合成、HTML/Playwright 渲染、FFmpeg 合成脚本
├── scenes/                        # 像素世界层 + 白板推导层场景代码
└── build/                         # 生成的音频、时间线、帧序列与成片（git 忽略）
```

## 里程碑门禁

| 阶段 | 目标 | 交付物 | 通过标准 |
|---|---|---|---|
| **M0 · 定位** | 确定主题、受众深度、视觉基调与技术栈 | `PRD.md` | 确认技术深度、画风、时长与配音方式 |
| **M1 · 文案** | 按 `skills/explainer-writer/` 写出有技术含量、由浅入深的口播稿 | `script.md` | 通读无 AI 味、逻辑由问题倒逼、数学/工程无硬伤 |
| **M2 · 音画样本** | 锁定视觉与声音风格 | 关键帧/白板样张 + 3 个 TTS 音色样本 | 选定画风、白板质感、音色与语速 |
| **M3 · 样板章试做** | 跑通全链路验证节奏 | 1 个完整核心章节（约 2 分钟，含白板/音效/字幕） | 确认口播节奏、公式联动与音效听感 |
| **M4 · 全片渲染** | 产出完整初版 | 全片 1080p30 视频 + SRT | 通看一遍，记录逐帧修改清单 |
| **M5 · 精修定稿** | 按反馈微调 | 终版视频 + SRT + Git Tag | 验收定稿并打版本 tag（如 `v1.0-final`） |

## 已锁定的风格参数

- **配音**：`miyang/miyang-tts-v2`，音色「开朗姐姐」`zh_female_kailangjiejie_uranus_bigtts`，**语速 `speed=1.1`**。配置在 `pipeline/tts/voice.json`，`synth_lines.py` 默认读取它。
- **讲解员**：Q 版初音，固定在右下角，位置和大小不变。六个姿势（正面、看左、指左、思考、惊讶、开心）共用同一构图，按台词节点切换，画面哪里在动就转向哪里；闭嘴姿势按配音音量对口型并随机眨眼。原图在 `assets/teacher/presenter/`，抠图与面部定位见 `pilot/prep_presenter.py`，姿势时间表写在各章的 `schedule()` 里。
- **主画面与镜头**（`pipeline/render/engine.py` 的 `Chapter`）：白板默认按 88% 铺在讲解员左侧（样张时是 80%）；讲到哪一块就用 `look(t, x0, y0, x1, y1)` 把镜头推到那一块，最多再放大 1.3 倍，讲全局时用 `back(t)` 拉回。全程叠加「呼吸感」：幅度 1%、周期 9 秒的缓慢推拉（`Chapter.BREATH`）。像素世界场景用 `world.WORLD_CAM`。讲解员和字幕在屏幕坐标里，不随镜头动。
- **排版安全区**：默认镜头下，白板坐标 `x > 1594 且 y > 594` 的区域会被讲解员挡住，内容以 `x ≈ 820` 为中轴摆放。
- **重点讲解时清背景**：在像素世界里讲某一个对象时，先把世界压淡，讲到要点时整屏清成白板，只把主角重画在上面（`World.draw_mushroom` 这类单独重画的方法），标注和文字都落在干净背景上。
- **插画素材**：需要贴图的讲解素材用 gpt-image-2 生成，`python3.11 pipeline/images/gen_image.py 输出.png "提示词"`（密钥从 `.env` 读，不打印），裁好后放 `assets/illustrations/`，用 `engine.illustration()` 载入；要让它动就用 `grid_mesh` + `draw_mesh` 做网格变形（第 1 集蒙皮页的手臂和摇头表情包就是这样做的）。
- **主线**：整个合集的主角是程序化动画。绑骨、Live2D 这类相邻话题只说清它们和程序化动画的联系，一页带过，不展开讲它们自己的原理。
- **类别先行**：五大分支一律先讲类别（外力驱动 / 节奏与约束 / 目标驱动 / 群体涌现 / 结构生长），角色只是那一类里的一个「例子」。每集开场给出类别定义和同类的其他东西，全程右上角挂「类别｜例子」标签（`series.category_tag`，在 `Chapter.draw_overlay` 里画），小结里再提醒一次规则换个对象照样能用。
- **合集结构**：共六集。第 1 集 = `chapters/ch01.py`（概念篇）；第 2–6 集一类一集，第 2 集 = `chapters/ep02.py`（① 外力驱动）。每集台词在同名 `_lines.json`，成片在 `build/<名字>/`，集数和标题登记在 `pipeline/render/series.py` 的 `EPISODES`，片尾卡 `series.end_card` 按它自动指向下一集。
- **每集的分段写法**：一集由几个 mixin 拼成（第 2 集是 `ep02_open.py` 的 `OpenPart` + `ep02_force.py` 的 `ForcePart`：各自的 `setup_*()`、`schedule_*()`、`draw_*`，场景名和 cue 字典带前缀），再由一个很薄的集文件（`ep02.py`）串成一条时间线。固定顺序：上期回顾 → 类别定义 → 例子讲透 → 三件事小结（`series.recap_card`）→ 下期预告 + 片尾卡。
- **读音**：台词里有 ω₀、ζ、Δt 这类符号时，在 `_lines.json` 里加 `"say"` 字段写成口语读法（「欧米伽零」「泽塔」「德尔塔 t」），`"text"` 保持原样用于字幕和对齐；字幕字体缺的下标由 `engine.SUB_FALLBACK` 兜底。

## Git 协作习惯

- **只追踪源文件**：文案、PRD、规则、场景代码、管线脚本和少量参考图进 git；`build/`、`*.mp4`、`*.wav`、`.venv/` 和任何密钥一律放进 `.gitignore`。
- **关键节点打 Tag**：`script-v1`、`pilot-approved`、`release-v1`，方便回溯每一次改稿和风格迭代。
- **改稿看 Diff**：文稿统一在 `script.md` 上迭代，借助 `git diff` 逐段审查修改点。
