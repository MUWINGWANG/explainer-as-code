# 讲解动画制作流程

从「选题已定」到「成片、封面、字幕打包好」的完整流程。每一步都写了输入、要跑的命令、产出和通过标准。照着做，不需要自己判断顺序。

配套文档：

- 画面、字号、配色、声音、讲解员的规格在 [`docs/STYLE.md`](docs/STYLE.md)。
- 怎么写一集的画面代码在 [`docs/CHAPTER_GUIDE.md`](docs/CHAPTER_GUIDE.md)。
- 遇到问题先查 [`docs/PITFALLS.md`](docs/PITFALLS.md)。
- 文案怎么写在 [`skills/explainer-writer/SKILL.md`](skills/explainer-writer/SKILL.md)。

## 总览

所有命令都在仓库根目录执行。`<名字>` 是这一集的代号，例如 `ch01`、`ep02`、`template`，它同时决定三个位置：台词文件 `chapters/<名字>_lines.json`、画面代码 `chapters/<名字>.py`、产出目录 `build/<名字>/`。

| 步骤 | 做什么 | 产出 | 谁说了算 |
|---|---|---|---|
| 1 | 定位和大纲 | `PRD.md` 里的定位、合集分集表 | 人 |
| 2 | 写文案 | `script.md` | 人逐段审 |
| 3 | 把旁白拆成台词文件 | `chapters/<名字>_lines.json` | `check_lines.py` |
| 4 | 合成配音 | `build/<名字>/audio/*.wav`、`timeline.json` | 人听一句样本 |
| 5 | 写画面代码（先做版面规划） | `chapters/<名字>.py` | 自己 |
| 6 | 查版面：`lint.py` 加抽帧看图 | `build/<名字>/stills/*.png`、拼图 | `lint.py` 零错误，自己逐张看，再给人看 |
| 7 | 渲染全片 | `build/<名字>/<名字>.mp4`、`.wav`、`.srt` | 自己 |
| 8 | 验收和打包 | `release/epNN/` | `pack.py` 加上人看、人听 |
| 9 | 提交并打标签 | git 提交、tag | 人 |

三条贯穿始终的规矩：

1. **先小后大。** 改完代码先抽几帧看，确认没问题再渲染全片。第 1 集全片渲染要 6 分钟左右，抽一帧不到 1 秒。
2. **人拍板的地方必须停下来等。** 第 1、2、4 步和最终成片都要人确认。没有得到确认就不往下做。
3. **只说验证过的。** 汇报时分开写「我从文件里量到的」和「我没法验证的」。模型听不到声音，所以「旁白听起来没问题」这种话不能说，只能说「响度量过，没有人听过」。

## 第 0 步 · 环境准备（只做一次）

这套流程只在 macOS 上跑过。需要的东西：

| 需要 | 用途 | 怎么装 |
|---|---|---|
| Python 3.10 以上 | 所有脚本。本机用的是 3.14 | `brew install python` |
| ffmpeg 和 ffprobe | 转码、合成、抽帧 | `./setup.sh` 会装 |
| cairo | 画图。本机是 Homebrew 的 1.18.6 | `./setup.sh` 会装 |
| Times New Roman | 英文、数字、公式 | macOS 自带 |
| 等线（`Deng.ttf`） | 中文 | 随 Microsoft Office 安装。没有 Office 时见 `docs/PITFALLS.md` 的「字体」一节 |
| 一个 OpenAI 兼容的语音合成接口 | 配音 | 地址和密钥写进 `.env` |

```bash
./setup.sh                  # 装 cairo 和 ffmpeg，建 .venv，从源码编译 pycairo，约 1 分钟
cp .env.example .env        # 然后编辑 .env，填上接口地址和密钥
```

`setup.sh` 做的事：pycairo 在 macOS 上没有预编译包，要从源码编译。它先在 `.venv` 里装好编译工具（`meson-python`、`meson`、`ninja`、`pkgconf`），再设置 `PKG_CONFIG_PATH`（包括 Homebrew 自带的系统库 `.pc` 目录，少了它会报 `Package 'zlib' not found`），最后用 `pip install --no-build-isolation pycairo` 编译。在全新克隆里验证过。

`.env` 已经被 `.gitignore` 忽略。**密钥只放在 `.env` 里，不提交、不打印、不贴进对话或文档。**

验证环境是否可用（约 1 分钟）：

```bash
.venv/bin/python pipeline/tts/synth_lines.py chapters/template_lines.json build/template/audio
.venv/bin/python chapters/template.py --stills 4,11,18
.venv/bin/python chapters/template.py
```

最后一条命令打印 `wrote .../build/template/template.mp4 23.2 s` 左右的一行，就说明配音、渲染、合成都通了。

## 第 1 步 · 定位和大纲

**输入**：选好的题目。

**要定下来的事**（写进 `PRD.md`）：

- 观众是谁，默认他们已经懂什么。
- 讲多深。本项目的定位是「有技术含量，由浅入深」。
- 主线是什么。相邻话题只说清它和主线的联系，一页带过。
- 拆成几集、每集讲什么。本项目是六集：第 1 集讲概念，第 2 到 6 集一类一集。
- 每集的固定结构。本项目是：上期回顾 → 这一类的定义和同类的其他东西 → 用一个例子把规则讲透 → 三件事小结 → 下期预告。

**通过标准**：人确认了定位、分集和每集结构。

## 第 2 步 · 写文案

**输入**：定位和大纲。

**做法**：先完整读一遍 `skills/explainer-writer/SKILL.md`，按它的格式在 `script.md` 里写。每一节包含四块：**画面**（屏幕上出现什么）、**音效**、**旁白**（要念出来的字）、**读音**（英文、人名、希腊字母怎么念）。

**通过标准**（全部满足才交给人审）：

- 过一遍 `skills/explainer-writer/quality-check.md` 的四层自检。
- 每一节都按「现象 → 直觉做法翻车 → 原理 → 回到工程」走，公式是被问题逼出来的。
- 专业名词第一次出现时，顺口用半句话解释。
- 所有公式和数字自己验算过。第 1 集就查出过两处：缓动曲线的控制点和公式对不上，肘部角度显示成了负数。
- 旁白里没有禁用词，没有冒号、破折号和双引号（第 3 步的脚本会再查一遍）。
- 人逐段读过并说「可以」。

## 第 3 步 · 把旁白拆成台词文件

**输入**：审过的 `script.md`。

**做法**：新建 `chapters/<名字>_lines.json`。它是一个列表，一条台词一个对象：

```json
[
 {"id": "t1", "scene": "board", "text": "这是一页最小的示例。标题先写出来，接着弹出一张卡片，再用箭头指向一条公式。"},
 {"id": "f2_knobs", "scene": "knobs", "text": "第一个旋钮叫 ω₀。", "say": "第一个旋钮叫欧米伽零。"}
]
```

| 字段 | 必填 | 含义 |
|---|---|---|
| `id` | 是 | 唯一，小写字母、数字、下划线。配音文件就叫 `<id>.wav`，画面代码用它取时间 |
| `scene` | 是 | 这句话讲的时候屏幕上是哪一页。相邻两条的 `scene` 不同，就会自动插入一次 0.9 秒的滑动换页 |
| `text` | 是 | 字幕上显示的字，也是对齐画面用的字 |
| `say` | 否 | 实际送去合成的字。`text` 里有 ω₀、ζ、Δt、等号这类符号时必须写，把符号换成口语读法 |

拆分规则：

- **一条台词 = 一页上一段连续的话**，40 到 290 个字。第 1 集 12 条台词，平均 130 字，最长 289 字。
- 一条里的每个分句（逗号之间）不超过 24 个字，这样字幕才能按 24 字一行切开。检查脚本的硬线是一行字幕 32 个字，再长就伸出屏幕了。
- 同一页要讲很久时，拆成几条 `scene` 相同的台词，条与条之间会有 0.45 秒停顿。
- 时长估算：语速 1.1 时每秒约 5.24 个字。1540 字的第 1 集，旁白 294 秒，加上停顿、换页和片尾共 313 秒。

**检查**：

```bash
.venv/bin/python pipeline/tts/check_lines.py chapters/<名字>_lines.json
```

**通过标准**：命令不打印任何「不通过」，退出码是 0。

## 第 4 步 · 合成配音

**输入**：通过检查的台词文件。

```bash
.venv/bin/python pipeline/tts/synth_lines.py chapters/<名字>_lines.json build/<名字>/audio
```

这条命令要联网。它对每条台词请求一次 `POST $ALICE_TTS_BASE_URL/audio/speech`，把返回的 mp3 转成 48 kHz 单声道 wav，最后写出 `timeline.json`（每条台词的 wav 路径和时长）。模型、音色、语速来自 `pipeline/tts/voice.json`。

要点：

- **已经存在的 wav 会被跳过。** 改了某条台词的字，要先删掉 `build/<名字>/audio/<id>.wav` 再重跑，否则画面和字幕是新的，声音还是旧的。
- 请求是一条一条发的，失败会重试 6 次。不要改成并发，接口会限流。
- 同一句话每次合成的时长都略有不同，所以**重新合成之后，画面时间会跟着变**，要重新抽帧检查。

**通过标准**：

- 命令结束时打印 `total … s`，`timeline.json` 里的条数和台词文件一致。
- 新音色或新一集的第一条台词，让人听一遍，确认音色、语速和符号读法。

## 第 5 步 · 写画面代码

**输入**：`timeline.json` 和文案里的「画面」描述。

**做法**：先给每一页做版面规划，再写代码。规划的方法是：从 [`docs/LAYOUT.md`](docs/LAYOUT.md) 的版式库里挑最接近的一种，用锚点网格的格子名（`B1`–`C3` 这样）写一行「标题在哪、主体在哪」放进 `draw_xxx` 的注释，一页不超过 5 块内容。然后复制 `chapters/template.py` 为 `chapters/<名字>.py`，按 [`docs/CHAPTER_GUIDE.md`](docs/CHAPTER_GUIDE.md) 写。核心只有四件事：

1. `SCENES`：每个 `scene` 名字对应一个画图方法。
2. `setup()`：用 `self.cue(台词id, "台词里的一个词")` 取出每个动作的时间，登记音效，设置每一页的取景和镜头移动。
3. `schedule()`：讲解员什么时候换什么姿势。
4. 每一页的 `draw_xxx(ctx, t)`：根据当前时间 `t` 画出这一帧。

字号、间距、配色、动画时长一律查 [`docs/STYLE.md`](docs/STYLE.md)，不要自己发明。需要某块区域的坐标时用 `self.area("B1", "C2")`，不要手写裸坐标。

**通过标准**：`--stills` 能跑通，不报错；每页都有一行版面规划。

## 第 6 步 · 抽帧看版面

**输入**：能跑的画面代码。

**先跑 `lint.py`**，它会读出每段文字真正落在屏幕哪里，客观地查出重叠、被讲解员或字幕压住、被屏幕边缘切掉、字太小、内容偏上这几类问题（细节见 `docs/LAYOUT.md` 第 5 节）：

```bash
.venv/bin/python pipeline/render/lint.py chapters/<名字>.py <名字>
```

每轮只修最严重的 3 条，再重跑，直到没有「错误」。它看不到被卡片盖住的文字、图形相交、内容对不对，所以下面看图的清单**仍然要做**。然后抽帧：

```bash
.venv/bin/python chapters/<名字>.py --stills 12,30.5,47,63
.venv/bin/python pipeline/render/contact.py build/<名字>/stills build/<名字>/contact_01.jpg 3 640
```

- `--stills` 后面是用逗号隔开的秒数。每次运行会清空 `stills/` 再重新生成。
- `contact.py` 把这些帧按每行 3 张、每张 640 宽拼成一张图，方便一眼看完。
- **每次拼图都换一个新文件名**（`contact_01.jpg`、`contact_02.jpg`……）。有些读图工具按路径缓存，同名文件会看到旧图。

**抽哪些时刻**：每条台词至少两帧，一帧在中间，一帧在结束前 0.3 秒（这时这一页的内容最全，最容易暴露重叠）。镜头移动结束后 0.5 秒再加一帧。台词的开始时间可以这样查：

```bash
.venv/bin/python -c "
import sys; sys.path.insert(0, '.')
from pipeline.render.engine import Timeline
tl = Timeline('build/<名字>/audio')
for ln in tl.lines: print(ln['id'], round(tl.start[ln['id']], 1), round(tl.end(ln['id']), 1))"
```

**逐帧检查清单**（每一帧都要对一遍）：

| 检查项 | 标准 |
|---|---|
| 文字重叠 | 任何两段文字、文字和图形之间都不相交 |
| 被讲解员挡住 | 没有内容落在屏幕右下角 `x > 1380 且 y > 510` 的范围里 |
| 被字幕挡住 | 没有内容落在屏幕 `y > 950` 的范围里 |
| 内容位置 | 当前页的内容整体在「讲解员左边、字幕上边」这块区域的中间，不贴着上沿 |
| 半截元素 | 镜头推近后，画面边缘没有被切掉一半的卡片或文字 |
| 字号 | 正文不小于 40，注释不小于 32（白板单位） |
| 行距 | 上下两行的间距不小于下面那行字号的 1.6 倍 |
| 空页 | 换页滑进来的那一刻，页面上已经有标题，不是一张白纸 |
| 内容正确 | 屏幕上的每个公式、数字、名词都和文案一致，并且本身是对的 |
| 字体 | 中文是等线，英文和数字是 Times New Roman，没有方框或缺字 |

想把格子名叠在图上对照，给 `lint.py` 加 `--grid 12,30.5`，会在 `build/<名字>/grid/` 写出带网格的图。

**通过标准**：`lint.py` 没有「错误」，清单全部通过。然后把拼图给人看，人说可以再进下一步。

## 第 7 步 · 渲染全片

```bash
.venv/bin/python chapters/<名字>.py --out build/<名字>/ep01.mp4
```

- 不写 `--out` 时输出到 `build/<名字>/<名字>.mp4`。
- 同时产出同名的 `.wav`（混好的整条音轨）和 `.srt`（字幕）。
- 每 600 帧打印一次进度，结束时打印 `wrote … s`。第 1 集 9393 帧，约 6 分钟。
- 渲染时间超过 30 秒就放到后台跑，等它结束，不要中途去改代码又不重跑。

**通过标准**：看到 `wrote` 那一行。只看到进度而没有 `wrote`，说明渲染中断了，成片不完整。

## 第 8 步 · 验收和打包

```bash
.venv/bin/python pipeline/release/pack.py <名字> --ep <集数> --video build/<名字>/ep01.mp4
```

这个脚本先做机器能做的检查，全部通过才打包。

**机器检查（脚本自动做）**：

| 检查项 | 标准 |
|---|---|
| 画面 | 1920×1080 |
| 帧率 | 30 fps |
| 视频编码 | H.264，`yuv420p` |
| 音频编码 | AAC，48 kHz |
| 完整性 | 帧数 = 时长 × 30（误差不超过 1 帧） |
| 结尾 | 最后一条字幕结束后，留白在 0.5 到 8 秒之间 |
| 平均响度 | −24 到 −15 dB 之间（第 1 集是 −19.2 dB） |
| 峰值 | 不超过 0 dB（第 1 集是 −0.5 dB） |
| 登记 | 这一集在 `pipeline/render/series.py` 和 `pipeline/cover/make_covers.py` 的 `EPISODES` 里都有 |

**打包产物**（`release/epNN/`）：

| 文件 | 说明 |
|---|---|
| `epNN.mp4` | 成片。体积大，被 `.gitignore` 忽略，只留在本机 |
| `epNN_cover.png`、`epNN_cover.jpg` | 封面，由 `make_covers.py` 现场生成 |
| `epNN.srt` | 字幕，和画面里烧录的逐条一致 |
| `review.jpg` | 从成片里抽的帧：每条台词的中间和结尾各一帧 |
| `README.md` | 时长、响度、源码版本、每条台词的开始时间 |

**人工检查（脚本做不了）**：

1. 打开 `review.jpg`，用第 6 步的清单把每一格再对一遍。这一次看的是成片里真实的帧。
2. 打开封面，确认集数、标题、副标题没有错字，讲解员没有挡住字。
3. **人从头到尾听一遍。** 重点听：符号读音对不对，有没有吞字，音效是不是太吵，背景音乐有没有盖过人声。
4. 人从头到尾看一遍，记下要改的时间点。

**通过标准**：脚本全部「通过」，人工四项都做了，人说定稿。

## 第 9 步 · 提交并打标签

```bash
git add -A
git status --short           # 确认没有 .env、没有 mp4、没有 wav
git commit -m "第 N 集定稿：……"
git tag ep0N-v1.0
```

- 进 git 的：文案、文档、代码、台词文件、裁好的素材、`release/` 里除 mp4 以外的文件。
- 不进 git 的：`.env`、`build/`、所有 mp4、wav、mp3、`.venv/`、插画的原始大图（`assets/illustrations/*_raw.png`）。
- 已用过的标签：`pilot-approved`（样板章通过）、`ep01-v1.0`（第 1 集定稿）。

## 用到的工具

| 环节 | 工具 | 说明 |
|---|---|---|
| 写稿 | `skills/explainer-writer/` | 本仓库的写稿规范，口播风格参考了 [khazix-writer](https://github.com/KKKKhazix/khazix-skills/blob/main/khazix-writer/SKILL.md) |
| 配音 | OpenAI 兼容的 `/audio/speech` 接口 | 本项目用 `miyang/miyang-tts-v2`，音色「开朗姐姐」，语速 1.1 |
| 画面 | Python + pycairo + Pillow + numpy + fontTools | pycairo 画图形，Pillow 画文字，numpy 做模拟和音频，fontTools 查字体里有哪些字 |
| 音效和背景音乐 | numpy | 全部由 `engine.sfx()` 和 `engine.bgm()` 合成 |
| 转码和合成 | ffmpeg、ffprobe | mp3 转 wav、帧序列编码、抽帧、量响度 |
| 角色和插画 | 图像模型 `gpt-image-2`（`pipeline/images/gen_image.py`） | 只用来出角色、道具、背景，讲解图用代码画 |
| 抠图和切图 | Pillow + numpy + scipy | `pilot/prep_presenter.py`、`pilot/prep_sprites.py`、`pipeline/images/prep_l2d.py` |
| 封面 | Pillow | `pipeline/cover/make_covers.py` |
| 写代码、跑命令、看抽帧 | Cursor 里的 AI 代理 | 人负责拍板：定位、文案、音色、版面、成片 |
| 版本管理 | git | 关键节点打标签 |

## 收到修改意见之后怎么做

1. **先复述**要改的每一条，对不上的地方先问清楚。
2. **只改被点到的。** 已经确认过的东西不动：音色、语速、讲解员的位置和大小、镜头参数。
3. 意见里如果有「顺便检查一下」，就真的逐页检查，把查到的问题和改法列出来。
4. 改完抽帧，把**改动的每一页**都看一遍，再渲染全片。
5. 如果改了台词的字，从第 3 步重新走：检查 → 删旧 wav → 重新合成 → 重新抽帧。
6. 汇报时写清楚：改了什么、成片在哪、哪些是从文件里验证过的、哪些没法验证、还有哪些已知问题没处理。

## 合集的内容约定

- **主线不能被抢。** 整个合集的主角是程序化动画。绑骨、Live2D 这些相邻话题只说清它们和主线的联系，一页带过。
- **类别先行。** 每集先讲这一类规则是什么，角色只是这一类里的一个例子。开场给类别定义和同类的其他东西；右上角全程挂「类别｜例子」标签（`series.category_tag`）；小结里再说一次「规则换个对象照样能用」。
- **讲重点时清背景。** 在像素世界里讲某个对象时，先把世界压淡，讲到要点时整屏换成白板，只把主角重画在上面，文字和标注落在干净的背景上。
- **一集的结尾固定是两页**：三件事小结（`series.recap_card`），下期预告加片尾卡（`series.end_card`，会自动指向下一集）。
- 集数和标题登记在两个地方：`pipeline/render/series.py` 的 `EPISODES`（片尾卡用），`pipeline/cover/make_covers.py` 的 `EPISODES`（封面用）。新增一集时两处都要加。

## 现状

| 集 | 代号 | 状态 |
|---|---|---|
| 第 1 集「它到底是什么」 | `ch01` | 定稿，打包在 `release/ep01/`。已知问题：两条台词（`c1_l2d`、`c1_teaser`）里各有一个冒号，`check_lines.py` 会报出来，定稿时没有为此返工 |
| 第 2 集「① 外力驱动」 | `ep02` | 有一版成片，但还没按现在的字体和版面规则重排，不算定稿 |
| 第 3 到 6 集 | 无 | 没开始。旧稿在 `script.md` 的第 3 到 6 节 |
