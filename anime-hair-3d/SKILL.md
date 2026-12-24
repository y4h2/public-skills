---
name: anime-hair-3d
description: 照原画用代码做动漫角色的 3D 头发：改原图 → 出分束图 → 按层一片片放 → 绑骨 → 导出带骨骼的 GLB，配自动检查（露头皮、层间穿插、发梢扎脸）和网页预览。three.js 写成；想要一根根的发丝，可以再用 Blender 填。适合短发、马尾、刘海、鬓发。Use when 要给动漫角色做 3D 头发、发片头发、把头发立绘变成模型、给头发绑骨骼或做弹簧摆动，或已经做出来的头发露头皮、穿模、像头盔、像纸片、条状感太重。Triggers：动漫头发、3D 头发、发片、发束、头发建模、刘海、马尾、短发、头发绑骨、头发弹簧、露头皮、头发穿模、hair cards、anime hair、stylized hair。
---

# anime-hair-3d

一款发型 = 一个 JS 文件。照原画把每片头发的走向写成像素点，工具负责贴到头上、叠层、算阴影、绑骨、导出 GLB。

思路来自 [Ivan Larinin](https://x.com/ivanlarinin/status/2135223878318485860) 用 Claude 写 three.js 做头发的分享；这里的代码是重新写的。

![示例](assets/short.png)

## 先记住三件事

1. **原图决定上限。** 满是高光和细条的图，照着做出来就是一堆条。先改成大块、平涂、两层明暗，再动手。
2. **先分层，再上色。** 分层不对，换颜色、加高光只会越修越乱。先看纯色分层图，过了再调颜色。
3. **检查通过只说明没坏，不说明像。** 每一轮都和原画、和上一轮并排看；不如上一轮就退回去。

## 需要什么

- Node 20+、Chrome 或 Chromium、`playwright-core`（装在任意目录，用环境变量 `PLAYWRIGHT_DIR` 指过去；浏览器不在默认位置就设 `CHROME`）
- 量分束图：Python + numpy、ffmpeg
- 改原图、出分束图：任何能照图改图的工具。`scripts/refs.sh` 用的是 Codex CLI
- 填发丝（可选）：Blender 5.x
- three.js 和 three-mesh-bvh 已经放在 `vendor/`，不用另装

## 流程

### 1. 准备四视图，改原图

**没有现成原画，或者原画的脸和模型不是同一张脸**，走这条路，效果最好：

1. 用正交相机给光头模型拍正、右、左、背四张，记下画面高多少米、中心在什么高度。
2. 把这四张交给出图工具，让它**只加头发**，脸、衣服、镜头一律不动；要求平涂两层明暗、大块、发尖清楚。先出正面，再拿正面当参考出另外三面。
3. 图和模型是同一个镜头，像素乘一个系数就是米，`makeViews` 四个视角填同一个点就行，不用再对脸。

拿别人的脸当原画，头发贴得再准，看着也不像。

已经有原画、脸也对得上的话：

正、右、左、背四张，1024×1024，同一比例。然后：

```bash
scripts/refs.sh 我的角色/ "fringe 4-5 pointed clumps, each side 5-6 large clumps, back 8-10 large clumps in 3 tiers"
```

`simple/` 是改过的原图，`ids/` 是分束图（每片一个纯色）。**在这一步停下来看**：每面大约 5 到 12 块；左右两侧要对得上；发型还是原来那个。块太碎就把数字写小，重出。

### 2. 量每片的走向和宽度

```bash
python3 scripts/locks.py ids/Front.png F.json
node scripts/overlay.mjs ids/Front.png F.json F-核对.png
```

得到每片的中线和半宽。叠回去看一眼编号和走向。量到的线**不一定从发根开始**，写进发型时自己定方向；分叉的大块要拆成几片。

### 3. 写发型文件

照 `example/short.js`（短发，一片片放，推荐先看）或 `example/style.js`（高马尾）改。换成自己的头：用 GLTFLoader 读进来，`applyMatrix4(matrixWorld)`，单位米，Y 向上，脸朝 +Z。

层序从里到外：垫层 → 后颈 → 下层 → 中层 → 刘海 → 上层。细节和参数见 [references/layers.md](references/layers.md)。

### 4. 看分层，再看成品

```bash
PLAYWRIGHT_DIR=/某个目录 node scripts/check.mjs --style 我的发型.js --out out
```

| 产物 | 看什么 |
|---|---|
| `layers.png` | 按层上色的四视图，和 `ids/` 并排，**先看这张** |
| `match.png` | 四视图，和 `simple/` 并排 |
| `still.png` | 八个角度，含俯视。头顶的洞只有俯视看得到 |
| `motion.png` | 待机、转头、点头、跑动 |
| `hair.glb` | 带骨骼的成品 |

任何一项检查不过，退出码是 1，`fail` 里写着原因。各项标准见 [references/checks.md](references/checks.md)。

想自己转着看：加 `--serve 8800`，打开它打印的网址。

### 5. 一次只改一个部位

改之前存一份文件和图。改完和上一轮并排，变差就退回。同一个问题改了两轮还不行，回头看原图和分层，别接着加细节。

### 6. 填发丝（可选，出图和视频用）

```bash
blender -b --python scripts/strands.py -- out/hair.glb 发丝.png 6f7886 c9ccd3 --head 角色.glb
```

顺着每一束的截面往里填发丝，走向和发束完全一样，扎起来的头发也不会乱。后面两个颜色是发根和发梢。加 `--save 场景.blend` 可以接着在 Blender 里调。发丝有十几万根，只适合渲染；要实时跑就用 `hair.glb`。

## 验证过什么

- 实际做过：高马尾（带鬓发）、男生偏分短碎发。示例里的两款在代码生成的假人头上检查全过。
- 同一个角色头上换过四款：短碎发、波波头、黑长直、双马尾，都是先在光头照上画发型再做，检查全过。角色模型不能公开，所以这四款没放进来。
- 和画出来的图比，外形和分片对得上，发片之间的明暗没有画里那么利落。
- 填发丝：四款都渲染过，双马尾和黑长直还按弹簧骨骼的姿势逐帧填过，能跟着甩。自带脚本只出静止图。
- 弹簧摆动只在自带预览页里测过，没接过 Unity、Unreal、VRM。
