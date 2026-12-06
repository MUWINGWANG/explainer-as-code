# 怎么写一集的画面代码

读这份文档之前，先打开 [`chapters/template.py`](../chapters/template.py)。它是一集最小的完整例子（两页、三句台词、23 秒），下面的每一节都对着它讲。写新的一集时，复制它再改。

## 1. 一集由哪些文件组成

| 文件 | 内容 |
|---|---|
| `chapters/<名字>_lines.json` | 台词。格式见 `WORKFLOW.md` 第 3 步 |
| `build/<名字>/audio/timeline.json` | 配音脚本生成，记录每条台词的 wav 和时长。不要手改 |
| `chapters/<名字>.py` | 画面。一个继承 `Chapter` 的类，文件末尾 `run(类, "<名字>")` |

`run()` 的第二个参数必须和 `build/` 下的目录名一致，引擎靠它找 `timeline.json`。

## 2. 引擎怎么工作

渲染每一帧时，引擎做这几件事：

1. 算出当前时间 `t`（秒）。
2. 看 `t` 落在哪条台词上，那条台词的 `scene` 就是当前页。
3. 按镜头把白板摆好，调用这一页的画图方法 `draw_xxx(ctx, t)`。
4. 在最上面画讲解员、右上角标签、字幕。

所以**画图方法是一个纯函数**：给它一个时间，它画出那一刻的整页。没有「上一帧」的概念。想让一个东西在第 5 秒出现，就写 `if t >= 5: 画它`；想让它淡入，就把透明度写成 `(t - 5) / 0.4`。

时间轴由 `timeline.json` 决定：

```text
0.7 秒静音 → 台词 1 → 停 0.45 秒 → 台词 2 → …… → 最后一条台词 → 留白 TAIL 秒
                              ↑ 相邻台词的 scene 不同时，这里再加 1.0 秒，并做 0.9 秒的滑动换页
```

## 3. 类的骨架

```python
class Template(Chapter):
    SCENES = {"board": "draw_page", "recap": "draw_recap"}   # scene 名 → 画图方法名
    TAIL = 2.5        # 最后一条台词之后留几秒
    FADE_OUT = 0.6    # 结尾淡出到纸色的时长，0 表示不淡出

    def setup(self): ...          # 取时间、登记音效、设置镜头
    def schedule(self): ...       # 讲解员的姿势时间表
    def draw_page(self, ctx, t): ...
    def draw_recap(self, ctx, t): ...
```

台词文件里出现的每个 `scene` 名字，都必须在 `SCENES` 里有对应的方法，否则换到那一页时会报 `KeyError`。

## 4. `setup()`：把动作绑到台词上

```python
def setup(self):
    c = self.cue
    self.k = k = {
        "title": c("t1", "标题"), "card": c("t1", "卡片"), "arrow": c("t1", "箭头"),
        "key": c("t2", "重点"), "one": c("t3", "记住一件事"), "sync": c("t3", "对齐"),
    }
```

`self.cue(台词id, 词)` 返回这个词被念到的时间。算法很简单：

```text
时间 = 这条台词的开始时间 + 这条台词的时长 × (这个词在 text 里的位置 ÷ text 的总字数)
```

它假设每个字念得一样快，没有用语音识别，所以只是近似值，误差没有量过。第 1 集所有的动作都是这样对齐的。要记住的几点：

- 词必须**原样出现在 `text` 里**（不是 `say`）。找不到会直接报 `ValueError: substring not found`，这是好事，说明台词改过而代码没跟上。
- 同一个词在一条台词里出现多次时，取第一次。想要后面那次，就把词写长一点，带上前后的字。
- `c("t1", "卡片", 1.0)` 的第三个参数表示取这个词念完的时刻（0 是开始，1 是结束）。
- `self.tl.start["t1"]` 是台词开始的时间，`self.tl.end("t1")` 是结束的时间，`self.tl.switch[i][0]` 是第 i 次换页的时间。
- 把所有时间存进一个字典（惯例叫 `self.k`），画图方法里只用 `k["名字"]`。**不要在画图方法里写死秒数。**

登记音效：

```python
self.events += [(k["title"], "pen", 0.3), (k["card"], "pop", 0.4), (k["sync"] + 0.3, "ding", 0.35)]
```

每项是 `(时间, 音效名, 音量)`。可用的名字和常用音量见 `docs/STYLE.md` 第 10 节。换页的 `whoosh` 和讲解员的音效是自动加的，不用登记。

设置镜头：

```python
self.SCENE_CAM = {"board": self.fit(200, 90, 1500, 580), "recap": self.fit(140, 200, 1500, 660)}
self.look(k["key"] - 0.3, 330, 270, 1350, 590)
```

- `self.fit(x0, y0, x1, y1)`：算出一个镜头，让白板上这个矩形居中放进内容区，并尽量放大。写进 `SCENE_CAM[scene名]` 就是这一页开头的取景。没写的页用默认镜头（白板缩到 88%）。
- `self.look(t, x0, y0, x1, y1, dur=1.5)`：从时间 `t` 开始，用 `dur` 秒把镜头移到框住这个矩形的位置。
- `self.back(t, dur=1.5)`：回到这一页开头的取景。

矩形怎么取：把这一段要看的所有元素的外框找出来，四边各留 30 到 60 的空。矩形里必须都是完整的元素。放大倍数有上限（比默认镜头大 1.3 倍），所以矩形很小时，周围的东西还是会露出来，要确认露出来的也是完整的。

## 5. `schedule()`：讲解员的姿势

```python
def schedule(self):
    k, switch = self.k, self.tl.switch[0][0]
    return [(k["title"], "look"), (k["key"], "point"), (switch, "front"), (k["sync"], "happy")]
```

返回 `(时间, 姿势)` 的列表。六个姿势是 `front`、`look`、`point`、`think`、`surprised`、`happy`，各自的用法见 `docs/STYLE.md` 第 11 节。0 秒时默认是 `front`。

## 6. 画图方法

```python
def draw_page(self, ctx, t):
    k = self.k
    self.draw_board(ctx)                      # 第一行永远是它：画纸和网格
    draw_text(ctx, "最小示例", "hand", 64, INK, 820, 150, reveal=ease_out((t - k["title"]) / 0.8))
    if t >= k["card"]:
        s = pop(t - k["card"])
        card(ctx, 330, 300, 520, 200, BLUE, (234, 241, 252), s, seed=3)
        draw_text(ctx, "一张卡片", "hand", 52, BLUE, 590, 365, scale=s)
```

四种固定写法，覆盖了第 1 集里绝大多数动画：

| 效果 | 写法 |
|---|---|
| 到点才出现 | `if t >= k["x"]:` 把这个元素的所有绘制包起来 |
| 弹出 | `s = pop(t - k["x"])`，把 `s` 传给 `card`、`pill` 的缩放参数，卡片里的文字用 `scale=s` |
| 淡入 | `alpha=ease_out((t - k["x"]) / 0.4)` |
| 从左到右写出来、线条画出来 | `reveal=ease_out((t - k["x"]) / 0.8)`；`stroke` 和 `arrow` 的第三个参数也是 0 到 1 的进度 |

`ease_out` 和 `pop` 在时间为负时返回 0，`draw_text` 在透明度或缩放为 0 时什么都不画，所以淡入的元素可以不写 `if`。

坐标是白板坐标，原点在左上角，x 向右，y 向下。`ctx` 是 pycairo 的绘图上下文，需要画引擎没有封装的图形（圆、多边形、曲线）时直接用 cairo 的接口，颜色用 `ctx.set_source_rgba(*rgb(BLUE, 0.5))`。

## 7. 常用函数

都从 `pipeline.render.engine` 导入。

**文字**

| 函数 | 说明 |
|---|---|
| `draw_text(ctx, 文字, 字体键, 字号, 颜色, x, y, anchor="mm", reveal=1, alpha=1, scale=1, rot=0, stroke=0)` | 画一行字。`anchor` 两个字母：第一个是水平 `l` 左、`m` 中、`r` 右，第二个是垂直 `t` 上、`m` 中、`b` 下，表示 (x, y) 是文字的哪个点。`stroke` 是白色描边的宽度，文字压在图上时用 |
| `text_size(文字, 字体键, 字号)` | 返回 `(宽, 高)`。宽度比文字实际多 12，高度是 1.12 倍字号加 12 |
| `rich(ctx, 片段列表, x, y, anchor="m", alpha=1, scale=1)` | 一行里拼接多个片段。每个片段是 `(文字, 字体键, 字号, 颜色)`，加第五项 `dy` 可以上下偏移。下标：字号取主体的 0.6 倍，`dy = +15`；上标：`dy = -15` |

`draw_text` 不会自动换行。一行放不下就拆成两次调用，y 相差至少 1.6 倍字号。

**形状**

| 函数 | 说明 |
|---|---|
| `card(ctx, x, y, 宽, 高, 边框色, 底色, s=1, seed=0, width=4, shadow=True)` | 卡片。(x, y) 是左上角。`s` 是缩放，以卡片中心为准。每张卡片给一个不同的 `seed`，边框的手绘抖动才不一样 |
| `pill(ctx, x, y, 文字, 颜色, s=1, size=30, fill=白)` | 胶囊标签。(x, y) 是中心，宽度按文字自动算。默认字号 30 太小，**调用时总是写 `size=38` 以上** |
| `arrow(ctx, x0, y0, x1, y1, 进度, 颜色, width=5, seed=0, head=18)` | 箭头，进度 0 到 1 |
| `stroke(ctx, 点列表, 进度, 颜色, width=5, alpha=1, dash=None)` | 沿着一串点画线，只画前「进度」那一段 |
| `line_pts(x0, y0, x1, y1)` | 生成直线上的点 |
| `rect_pts(x, y, 宽, 高, r=18)` | 生成圆角矩形一圈的点 |
| `ellipse_pts(cx, cy, rx, ry)` | 生成椭圆一圈多一点的点，用来「圈重点」 |
| `jitter(点列表, seed, amp=1.6)` | 给点加手绘抖动。画下划线时写 `stroke(ctx, jitter(line_pts(...), 3), 进度, BLUE, 6)` |
| `fill_round_rect(ctx, x, y, 宽, 高, r, 颜色, alpha=1)` | 实心圆角矩形，做荧光笔高亮、色块 |

**图片**

| 函数 | 说明 |
|---|---|
| `sprite("mushroom")` | 载入 `assets/sprites/mushroom.png`。在 `setup()` 里载入一次存成属性，不要每帧载入 |
| `illustration("arm", height=300)` | 载入 `assets/illustrations/arm.png` 并缩到指定高度 |
| `draw_image(ctx, 图, x, y, scale=1, rot=0, anchor=(0.5, 0.5), alpha=1, nearest=False)` | 画图。`anchor` 是图上对准 (x, y) 的点，(0.5, 0.5) 是中心，(0.5, 1) 是底边中点。像素图加 `nearest=True` |
| `grid_mesh(nx, ny, 宽, 高)` 和 `draw_mesh(ctx, 图, 原网格点, 新网格点, 三角形)` | 把图贴在网格上，移动网格点让图变形 |

**缓动**

| 函数 | 输出 |
|---|---|
| `ease_out(x)` | 0 到 1，先快后慢。`x < 0` 返回 0，`x > 1` 返回 1 |
| `ease_io(x)` | 0 到 1，两头慢中间快 |
| `pop(t)` | `t ≤ 0` 返回 0；之后冲过 1 再弹回来，约 0.6 秒稳定在 1 |
| `pop_soft(t)` | 同上，回弹更小，给大卡片用 |
| `Noise1D(seed)(x)` | 随 x 平滑变化的随机数，在 0 附近来回，幅度不超过 1，用来做风、抖动 |

## 8. 右上角标签和其他覆盖层

`draw_overlay(self, ctx, t)` 画在讲解员上面、字幕下面，用屏幕坐标。合集里用它画类别标签：

```python
def draw_overlay(self, ctx, t):
    a = ease_out((t - self.k["cat"] - 0.6) / 0.5)
    category_tag(ctx, a, "① 外力驱动", "例子：蘑菇", BLUE)
```

## 9. 合集共用的部件

`pipeline/render/series.py`：

| 部件 | 用法 |
|---|---|
| `EPISODES` | `{集数: (标题, 颜色)}`。新增一集先在这里登记 |
| `category_tag(ctx, 透明度, 类别, 例子, 颜色)` | 右上角标签，在 `draw_overlay` 里调用 |
| `recap_card(ctx, t, 序号, 出现时间, 打勾时间, 边框色, 底色, y)` | 小结页的一条。返回文字该用的透明度，接着自己用 `draw_text` 在卡片上写字 |
| `end_card(ctx, 时间差, 集数)` | 片尾卡。`时间差` 是「当前时间 − 片尾开始时间」。它会擦掉白板，写「下期见」，勾掉本集，指向下一集 |

`pipeline/render/world.py` 是像素小世界：`World(总时长, 吐舌头的时间列表, 戳蘑菇的事件)` 建一次，`world.draw(ctx, t)` 画一帧；用它的页，取景写 `SCENE_CAM = {"world": WORLD_CAM}`。

## 10. 一集很长时怎么拆文件

第 1 集是单个文件（912 行），所有页都在一个类里。第 2 集按段落拆成了三个文件，页数多的时候更好找：

- `chapters/ep02_open.py`：`class OpenPart`，里面是 `OPEN_SCENES`、`setup_open()`、`schedule_open()` 和开场几页的 `draw_*`，时间字典叫 `self.k`。
- `chapters/ep02_force.py`：`class ForcePart`，同样的结构，时间字典叫 `self.f`。
- `chapters/ep02.py`：只有二十几行，把两部分拼起来：

```python
class Ep02(OpenPart, ForcePart, Chapter):
    SCENES = {**OpenPart.OPEN_SCENES, **ForcePart.FORCE_SCENES}
    def setup(self):
        self.setup_open()
        self.setup_force()
    def schedule(self):
        return self.schedule_open() + self.schedule_force()
```

每个部分的 scene 名、方法名、时间字典都带自己的前缀，避免重名。

## 11. 写一页的顺序

1. 读文案里这一页的「画面」和「旁白」，列出屏幕上要出现的东西，以及每样东西对应旁白里的哪个词。
2. 在注释里排版：从 `docs/LAYOUT.md` 的版式库挑一种，用格子名写一行（「标题 A1–A6，三张卡 B1–C6」）。需要坐标时用 `self.area("B1", "C2")`（这一页用了自己的镜头就加 `scene="名字"`）。字号查 `docs/STYLE.md` 第 5 节。
3. 在 `setup()` 里为每个元素取一个 cue。
4. 写 `draw_xxx`，先把所有元素**不带动画**地画出来，抽这一页最后一刻的帧，检查版面。
5. 版面对了，再给每个元素加出现条件和动画。
6. 算出这一页开头内容的外框，写进 `SCENE_CAM`；内容多的页加 `look()`。
7. 在 `schedule()` 里给这一页排姿势，登记音效。
8. 跑 `lint.py`，修到没有「错误」。再抽帧：每条台词的中间和结束前各一帧，镜头移动之后一帧。按 `WORKFLOW.md` 第 6 步的清单检查。

## 12. 调试

- 只想看某一页：`--stills` 只写那一页时间范围内的秒数。
- 想看动画过程：抽一串密集的帧，例如 `--stills 5.0,5.1,5.2,5.3,5.4,5.5`。
- 报 `ValueError: substring not found`：`cue()` 里的词不在那条台词的 `text` 里。
- 报 `KeyError: 'xxx'` 且 `xxx` 是 scene 名：`SCENES` 里漏了这一页。
- 报 `FileNotFoundError: ... timeline.json`：还没合成配音，或者 `run()` 的名字和 `build/` 下的目录名不一致。
- 报 `FileNotFoundError: Deng.ttf not found`：没装等线字体，见 `docs/PITFALLS.md`。
- 画面对了但声音是旧的：改过台词却没删旧的 wav。
