# 给 AI 代理的规则

在这个仓库里干活之前先读这一页。细节在 `WORKFLOW.md` 和 `docs/` 里，这里只列不能违反的规则和最常用的命令。

## 硬性规则

1. **所有命令在仓库根目录执行。** 环境用 `./setup.sh` 装，不要自己 `pip install pycairo`。
2. **不碰密钥。** 密钥在 `.env` 里。不读出来、不打印、不写进任何文件、不提交。需要用户提供密钥时，让他们自己写进 `.env`，不要让他们贴进对话。
3. **已锁定的东西不改**，除非用户明确要求：
   - 配音：`pipeline/tts/voice.json` 里的模型、音色「开朗姐姐」、语速 1.1。
   - 讲解员：位置（右下角，`Presenter.X = 1662`）、大小（`Presenter.SCALE = 0.66`）。
   - 镜头：第 1 集白板默认 88%，最多再放大 1.3 倍，呼吸幅度 1%、周期 9 秒。第 2 集起固定镜头，不呼吸不缩放（见 `docs/STYLE.md` 第 14 节）。
   - 字体：中文等线，英文和数字 Times New Roman，字重 `TEXT_WEIGHT = 0.015`、`LATIN_WEIGHT = 0.008`。
4. **先抽帧，再渲染全片。** 改了任何画面代码，都要先 `--stills` 看过改动的每一页。
5. **抽帧的拼图每次用新文件名。** 同名文件可能读到缓存的旧图。
6. **时间不手写。** 画面里的每个时间点都来自 `self.cue(台词id, "词")`，只允许在它上面加减零点几秒。
7. **先规划版面再写坐标。** 每页先用 `docs/LAYOUT.md` 的版式库和锚点网格写一行版面规划，坐标用 `self.area()` 取；画完跑 `lint.py`，没有「错误」才往下走。
   字号有下限。 正文不小于 40，注释不小于 32（白板单位）。完整字号表在 `docs/STYLE.md` 第 5 节。
8. **屏幕上的公式和数字要验算。** 文案里写了不代表是对的。
9. **改了台词的字，就要删掉对应的 wav 重新合成**，然后重新抽帧。
10. **只改被要求改的。** 发现别的问题，列出来告诉用户，不要顺手改掉。
11. **需要人拍板的地方停下来。** 文案、音色、版面拼图、最终成片，都要等用户说可以。
12. **汇报要分清验证过和没验证的。** 你听不到声音：只能说「响度是多少」，不能说「听起来没问题」。
13. **主线是程序化动画。** 相邻话题一页带过。每一集先讲类别，角色只是例子。
14. **第 2 集起：不缩放、不呼吸、不抖动。** 元素只淡入加上浮，方框是规则矩形，并排的卡片等大且留出间距。讲解员的弹跳是唯一保留的动效。
15. **整体反馈要扫全系列。** 作者说「第 X 集到第 Y 集都有」时，先加 `lint.py` 规则，再对 `chapters/` 下每个文件跑一遍，不要只改被点到的那一页。流程见 `docs/REVISION.md`。
16. **讲解员每个姿势都要对口型。** 角色、图标、封面插画由 gpt-image-2 画整张再本地拆件，不用代码路径画角色。
17. **成品交付到作者指定的发布目录（不要只留在源工程的 `release/` 里），旧版放 `_旧版/`，不直接覆盖。** 作者个人的偏好不写进本仓库。

## 命令速查

```bash
# 检查台词
.venv/bin/python pipeline/tts/check_lines.py chapters/<名字>_lines.json

# 合成配音（要联网；已有的 wav 会跳过）
.venv/bin/python pipeline/tts/synth_lines.py chapters/<名字>_lines.json build/<名字>/audio

# 查版面（读出每段文字落在屏幕哪里；有「错误」时退出码为 1）
.venv/bin/python pipeline/render/lint.py chapters/<名字>.py <名字>

# 抽帧（逗号分隔的秒数）并拼成一张图
.venv/bin/python chapters/<名字>.py --stills 12,30.5,47
.venv/bin/python pipeline/render/contact.py build/<名字>/stills build/<名字>/contact_01.jpg 3 640

# 渲染全片（第 1 集约 6 分钟，放后台；看到 wrote 一行才算完成）
.venv/bin/python chapters/<名字>.py --out build/<名字>/ep0N.mp4

# 验收并打包到 release/ep0N/
.venv/bin/python pipeline/release/pack.py <名字> --ep N --video build/<名字>/ep0N.mp4

# 番外：打包和封面（槽位 7 = sp01）
.venv/bin/python pipeline/release/pack.py sp01 --special 7
.venv/bin/python pipeline/cover/make_covers_sp.py --only 7      # 16:9，经典和可爱各一版
.venv/bin/python pipeline/cover/make_covers_43.py --only 7      # 4:3，经典和可爱各一版

# 单独生成封面
.venv/bin/python pipeline/cover/make_covers.py --only N

# 生成一张插画（要联网）
.venv/bin/python pipeline/images/gen_image.py assets/illustrations/x_raw.png "提示词" --ref 参考图.png
```

第 1 集的代号是 `ch01`，成片是 `build/ch01/ep01.mp4`。第 2 集的代号是 `ep02`。

## 做完一件事之后的汇报格式

1. 改了什么，逐条对应用户的要求。
2. 产物在哪：文件路径、时长、大小。
3. 验证过的：跑了哪些检查，看了哪些帧。
4. 没验证的：声音没人听过；哪些页没抽到。
5. 发现但没处理的问题。
6. 需要用户决定的事。

## 遇到问题

先查 `docs/PITFALLS.md`（第 9、10 节是第二轮返修的结论）。同一个办法失败两次，就换办法或者问用户，不要重复尝试第三次。
