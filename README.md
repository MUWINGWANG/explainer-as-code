# explainer-as-code

**把技术讲解视频当代码来做：文案 → 配音 → 用 Python 逐帧画出白板动画 → 1080p 成片、封面、字幕。**
每一步都有命令、验收标准和踩坑记录，写给人看，也写给不太聪明的 AI 代理看。

> English: a code-driven pipeline for narrated explainer videos (script → TTS → frame-by-frame whiteboard animation in pycairo → mp4 + cover + srt), documented step by step with acceptance criteria and a pitfall log so that a small LLM agent can reproduce the result. Docs are in Chinese.

![第 1 集封面](release/ep01/ep01_cover.jpg)

成片抽帧：[`release/ep01/review.jpg`](release/ep01/review.jpg)　|　完整视频（94 MB，5 分 13 秒）：[Releases · ep01-v1.0](../../releases/tag/ep01-v1.0)

仓库里的第一个作品是合集《程序化动画》的第 1 集「它到底是什么」。整支视频的每一帧都是这套代码画出来的，没有用任何剪辑软件。

## 这个项目是什么，不是什么

**是：**

- 一条**可复现的生产线**。给定一份审过的文案，按步骤走，能做出同样质量的成片。
- 一套**写给 AI 代理的操作手册**。每一步写清输入、命令、产出和通过标准，数字都来自真实的成片，不是「大概」。
- 一份**踩坑记录**。字体、对齐、版面、配音接口、图像模型，真出过的错和解决办法。

**不是：**

- 不是通用视频编辑器，也不是一键出片的工具。文案要人写、人审，成片要人看、人听。
- 不是模板库。它只做一种风格：白板加一个固定的讲解员，适合讲原理、讲推导。

**适合谁：** 想做技术讲解视频的人；想知道「怎么让 AI 代理把一件多步骤的创作活干完而不跑偏」的人；想要一个可以改造成自己风格的起点的人。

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

- **画面跟着声音走。** 先有配音，再有画面。每个动作的时间都从「台词里的某个词」折算出来，改了台词，画面自动跟着挪。
- **没有音频素材依赖。** 背景音乐和音效是代码合成的，图表是代码画的。
- **每一步都能检查。** 台词有检查脚本，版面有规划方法（锚点网格加版式库）和 `lint.py`，再加抽帧看图，成片有验收脚本。

## 快速开始

只在 macOS 上验证过（Apple Silicon，macOS 26，Python 3.14）。需要 [Homebrew](https://brew.sh)。

```bash
git clone https://github.com/MUWINGWANG/explainer-as-code.git
cd explainer-as-code
./setup.sh                  # 装 cairo、ffmpeg，建 .venv，从源码编译 pycairo，约 1 分钟
cp .env.example .env        # 然后编辑 .env，填上语音合成接口的地址和密钥
```

跑通最小示例（两页、三句话、23 秒）：

```bash
.venv/bin/python pipeline/tts/check_lines.py chapters/template_lines.json
.venv/bin/python pipeline/tts/synth_lines.py chapters/template_lines.json build/template/audio   # 要联网
.venv/bin/python chapters/template.py --stills 4,11,18     # 抽三帧，在 build/template/stills/
.venv/bin/python chapters/template.py                      # 成片，在 build/template/template.mp4
```

不想配语音接口也能先看画面：`setup.sh` 装好后，直接看 [`release/ep01/`](release/ep01/) 里的抽帧和封面；封面不需要接口，`.venv/bin/python pipeline/cover/make_covers.py --only 1` 就能重新生成。

## 文档

| 想知道 | 看哪里 |
|---|---|
| 从文案到成片，每一步做什么、怎么算通过 | [`WORKFLOW.md`](WORKFLOW.md) |
| 字号、间距、配色、镜头、声音、讲解员、封面的具体数值 | [`docs/STYLE.md`](docs/STYLE.md) |
| 一页怎么分区、用什么版式、怎么查版面 | [`docs/LAYOUT.md`](docs/LAYOUT.md) |
| 怎么写一集的画面代码，引擎有哪些函数 | [`docs/CHAPTER_GUIDE.md`](docs/CHAPTER_GUIDE.md) |
| 出了问题怎么办，哪些坑别踩 | [`docs/PITFALLS.md`](docs/PITFALLS.md) |
| 文案怎么写才不像 AI 写的 | [`skills/explainer-writer/SKILL.md`](skills/explainer-writer/SKILL.md) |
| 给 AI 代理的硬性规则和命令速查 | [`AGENTS.md`](AGENTS.md) |
| 想参与 | [`CONTRIBUTING.md`](CONTRIBUTING.md) |

**让 AI 代理来做：** 把 `AGENTS.md` 和 `WORKFLOW.md` 给它，再告诉它「照 `chapters/template.py` 做一集，台词在 `chapters/xxx_lines.json`」。

## 用到的东西

Python（pycairo、Pillow、numpy、fontTools）、ffmpeg、一个 OpenAI 兼容的 `/audio/speech` 语音接口、一个图像生成接口（只用来出角色和插画，可选）、git。写代码和看抽帧是在 Cursor 里让 AI 代理做的，人负责拍板。详见 [`WORKFLOW.md`](WORKFLOW.md) 的「用到的工具」。

## 目录

```text
.
├── README.md  WORKFLOW.md  AGENTS.md  CONTRIBUTING.md  LICENSE
├── setup.sh                  环境安装
├── PRD.md                    最初的产品定位（v0.1，技术方案部分已过时，见文件开头的说明）
├── script.md                 合集文案（第 1 集以它为准）
├── docs/                     规格、写法、踩坑
├── skills/explainer-writer/  写稿规范和自检清单
├── chapters/                 每一集的台词和画面代码；template.py 是最小示例，新的一集从它复制
├── pipeline/
│   ├── tts/                  check_lines.py 检查台词，synth_lines.py 合成配音，voice.json 音色
│   ├── render/               engine.py 引擎，series.py 合集部件，world.py 像素世界，contact.py 拼抽帧图
│   ├── images/               gen_image.py 生成插画，prep_l2d.py 把立绘切成图层
│   ├── cover/                make_covers.py 生成封面
│   └── release/              pack.py 验收并打包
├── pilot/                    样板章时期的脚本；prep_presenter.py 抠讲解员，prep_sprites.py 切素材表
├── assets/                   立绘、像素素材、插画、风格样张
├── release/                  定稿的封面、字幕、抽帧（视频放在 GitHub Releases）
└── build/                    所有生成物（不入库）
```

## 使用前要知道的限制

- **只在 macOS 上验证过。** 字体路径写的是 macOS 的绝对路径，换系统要改 `pipeline/render/engine.py` 和 `pipeline/cover/make_covers.py` 开头的字体常量。
- **字体不随仓库分发。** 正文用 Times New Roman 和等线（随 Microsoft Office 安装），封面用手札体和圆体，都要本机自带。没有等线时的办法见 [`docs/PITFALLS.md`](docs/PITFALLS.md)。
- **讲解员、素材和你的成品是两回事。** 仓库里的讲解员是 Q 版初音未来的同人立绘，**只是示例素材**，角色版权属于 Crypton Future Media。你做自己的视频时应该换成自己的角色，方法见 [`docs/STYLE.md`](docs/STYLE.md) 第 11 节：六张同构图的立绘加一个脚本。`assets/` 里的立绘、`assets/style/` 里的参考图都只是风格和流程的示例。
- **`assets/illustrations/`、`assets/sprites/`、`assets/pilot/world_bg.jpg`、`assets/style/` 里的图是图像模型生成的**，小精灵是从生成的素材表里切出来的。`assets/style/00_reference_chameleon.png` 是立项时拿来定风格的参考截图，不是本项目的作品。
- 语音合成和图像生成需要你自己的接口和密钥，密钥只放在本机的 `.env` 里。
- 成片没验证过的部分：旁白没有人完整听过；只在作者自己的机器上跑过，没有在别的机器上完整复现。**如果你复现时遇到问题，请提 issue，这正是这个项目要打磨的东西。**

## 合集进度

| 集 | 内容 | 状态 |
|---|---|---|
| 1 | 它到底是什么 | 定稿，见 [`release/ep01/`](release/ep01/) |
| 2 | ① 外力驱动 | 有一版成片，未按现行版面规则重排 |
| 3 | ② 节奏与约束 | 未开始 |
| 4 | ③ 目标驱动 | 未开始 |
| 5 | ④ 群体涌现 | 未开始 |
| 6 | ⑤ 结构生长 | 未开始 |

## 接下来

- [ ] 第 2 集按现行版面重排并定稿
- [ ] 用 `docs/LAYOUT.md` 的规划方法和 `lint.py` 从头写完一集，验证它真的能避免版面问题（目前只在第 1 集和模板上验证过）
- [ ] 第 3 到 6 集
- [ ] 去掉对 macOS 绝对字体路径的依赖，让 Linux 也能跑
- [ ] 把「引擎」和「《程序化动画》这个作品」拆成两个目录，让引擎能被别的选题直接复用
- [ ] 换一个角色、做一个完全不同选题的示例集，验证流程文档真的够用

## 致谢和参考

- 版面规划的「命名网格、不写裸坐标、渲染后看图再修」来自 [Code2Video](https://github.com/showlab/Code2Video)（MIT，论文 [arXiv 2510.01174](https://arxiv.org/abs/2510.01174)）。只借了做法，没有拷代码。看过但没有合进来的项目和原因见 [`docs/LAYOUT.md`](docs/LAYOUT.md) 第 7 节。

## 许可

代码和文档使用 [MIT 许可证](LICENSE)。讲解员立绘、`assets/` 里的图片不在 MIT 范围内，见上面的说明。
