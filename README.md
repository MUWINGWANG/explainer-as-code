# 讲解动画工作流

用代码做技术讲解视频的一整套流程：从写好的文案出发，合成配音，用 Python 逐帧画出白板动画，配上会对口型的讲解员、字幕、音效和背景音乐，最后输出 1080p 成片、封面和字幕文件。

仓库里同时放着用这套流程做的合集《程序化动画》。第 1 集「它到底是什么」已经定稿（5 分 13 秒）。

![第 1 集封面](release/ep01/ep01_cover.jpg)

成片的抽帧见 [`release/ep01/review.jpg`](release/ep01/review.jpg)。视频文件本身体积大，没有放进仓库。

## 它是怎么工作的

```text
script.md（文案）
   │  人审过之后，把旁白拆成一条条台词
   ▼
chapters/<名字>_lines.json ──► 语音合成 ──► build/<名字>/audio/*.wav + timeline.json
                                                      │  每条台词的时长决定了时间轴
                                                      ▼
chapters/<名字>.py（画面代码）──► 逐帧绘制（pycairo + Pillow）──► ffmpeg ──► mp4 + srt
        │                                   ▲
        └─ 每个动作绑在台词里的一个词上     └─ 讲解员、字幕、音效、背景音乐由引擎自动叠加
```

三个特点：

- **画面跟着声音走。** 先有配音，再有画面。每个动作的时间都从「台词里的某个词」算出来，改了台词，画面自动跟着挪。
- **没有外部素材依赖。** 背景音乐和音效是代码合成的，图表是代码画的。只有角色立绘和几张插画是图片。
- **每一步都能检查。** 台词有检查脚本，版面靠抽帧看图，成片有验收脚本。

## 快速开始

只在 macOS 上跑过。需要 Homebrew、Python 3.10 以上，以及装有等线字体的 Microsoft Office（没有的话见 [`docs/PITFALLS.md`](docs/PITFALLS.md) 第 1 节）。

```bash
brew install ffmpeg cairo pkg-config
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env      # 编辑 .env，填上语音合成接口的地址和密钥
```

跑通最小示例（两页、三句话、23 秒）：

```bash
.venv/bin/python pipeline/tts/check_lines.py chapters/template_lines.json
.venv/bin/python pipeline/tts/synth_lines.py chapters/template_lines.json build/template/audio
.venv/bin/python chapters/template.py --stills 4,11,18     # 抽三帧，在 build/template/stills/
.venv/bin/python chapters/template.py                      # 成片，在 build/template/template.mp4
```

语音合成用的是 OpenAI 兼容的 `/audio/speech` 接口。模型和音色写在 `pipeline/tts/voice.json` 里，换服务商时改这个文件和 `.env`。

## 文档

| 想知道 | 看哪里 |
|---|---|
| 从文案到成片，每一步做什么、怎么算通过 | [`WORKFLOW.md`](WORKFLOW.md) |
| 字号、间距、配色、镜头、声音、讲解员、封面的具体数值 | [`docs/STYLE.md`](docs/STYLE.md) |
| 怎么写一集的画面代码，引擎有哪些函数 | [`docs/CHAPTER_GUIDE.md`](docs/CHAPTER_GUIDE.md) |
| 出了问题怎么办，哪些坑别踩 | [`docs/PITFALLS.md`](docs/PITFALLS.md) |
| 文案怎么写才不像 AI 写的 | [`skills/explainer-writer/SKILL.md`](skills/explainer-writer/SKILL.md) |
| 给 AI 代理的硬性规则和命令速查 | [`AGENTS.md`](AGENTS.md) |

## 目录

```text
.
├── README.md                 本文件
├── WORKFLOW.md               制作流程和验收标准
├── AGENTS.md                 给 AI 代理的规则
├── PRD.md                    最初的产品定位（v0.1，技术方案部分已过时，见文件开头的说明）
├── script.md                 合集文案（第 1 集以它为准）
├── docs/                     规格、写法、踩坑
├── skills/explainer-writer/  写稿规范和自检清单
├── chapters/                 每一集的台词和画面代码
│   ├── template.py           最小示例，新的一集从它复制
│   ├── ch01.py               第 1 集
│   └── ep02*.py              第 2 集（未定稿）
├── pipeline/
│   ├── tts/                  check_lines.py 检查台词，synth_lines.py 合成配音，voice.json 音色
│   ├── render/               engine.py 引擎，series.py 合集部件，world.py 像素世界，contact.py 拼抽帧图
│   ├── images/               gen_image.py 生成插画，prep_l2d.py 把立绘切成图层
│   ├── cover/                make_covers.py 生成封面
│   └── release/              pack.py 验收并打包
├── pilot/                    样板章时期的脚本：render_pilot.py 是当时的独立渲染器；prep_presenter.py 抠讲解员，prep_sprites.py 切素材表
├── assets/                   立绘、像素素材、插画、风格样张
├── release/                  定稿的封面、字幕、抽帧（视频不入库）
└── build/                    所有生成物（不入库）
```

## 使用前要知道的限制

- **只在 macOS 上验证过。** 字体路径写的是 macOS 的绝对路径，换系统要改 `pipeline/render/engine.py` 和 `pipeline/cover/make_covers.py` 开头的字体常量。
- **字体不随仓库分发。** 正文用 Times New Roman 和等线，封面用手札体和圆体，都要本机自带。
- **讲解员是初音未来的 Q 版同人立绘。** 这个角色属于 Crypton Future Media，使用要遵守它的角色许可条款。做自己的视频时请换成自己的角色，方法见 [`docs/STYLE.md`](docs/STYLE.md) 第 11 节。
- **`assets/teacher/` 里有本项目作者的原创角色图**（`00_source.png`、`01_cutout.png`，以及 `teacher_*`、`paint_*`、`pixel_*` 几张样张），是选角阶段留下的，不属于可以随意取用的素材。
- **`assets/illustrations/`、`assets/sprites/`、`assets/pilot/world_bg.jpg` 和 `assets/style/` 里的图是图像模型生成的**（小精灵是从生成的素材表里切出来的）。例外是 `assets/style/00_reference_chameleon.png`，它是立项时拿来定风格的参考截图，不是本项目的作品。
- **还没有选定开源许可证。** 在加上 `LICENSE` 文件之前，默认不授予任何使用许可。
- 语音合成和图像生成需要你自己的接口和密钥。密钥只放在本机的 `.env` 里。

## 合集进度

| 集 | 内容 | 状态 |
|---|---|---|
| 1 | 它到底是什么 | 定稿，见 [`release/ep01/`](release/ep01/) |
| 2 | ① 外力驱动 | 有一版成片，未按现行版面规则重排 |
| 3 | ② 节奏与约束 | 未开始 |
| 4 | ③ 目标驱动 | 未开始 |
| 5 | ④ 群体涌现 | 未开始 |
| 6 | ⑤ 结构生长 | 未开始 |
