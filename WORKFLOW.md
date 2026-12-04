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
- **讲解员**：Q 版初音，固定在右下角，主画面缩到 80% 留出位置。六个姿势（正面、看左、指左、思考、惊讶、开心）共用同一构图，按台词节点切换，画面哪里在动就转向哪里；闭嘴姿势按配音音量对口型并随机眨眼。原图在 `assets/teacher/presenter/`，抠图与面部定位见 `pilot/prep_presenter.py`，姿势时间表在 `render_pilot.py` 的 `Presenter.schedule`。

## Git 协作习惯

- **只追踪源文件**：文案、PRD、规则、场景代码、管线脚本和少量参考图进 git；`build/`、`*.mp4`、`*.wav`、`.venv/` 和任何密钥一律放进 `.gitignore`。
- **关键节点打 Tag**：`script-v1`、`pilot-approved`、`release-v1`，方便回溯每一次改稿和风格迭代。
- **改稿看 Diff**：文稿统一在 `script.md` 上迭代，借助 `git diff` 逐段审查修改点。
