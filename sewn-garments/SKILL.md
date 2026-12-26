---
name: sewn-garments
description: 给 3D 角色做衣服：先画平面版型，在后台 Blender 里按缝线缝到真人比例的身上，用布料模拟跑待机、走、跑，再压成骨骼动画导出 GLB，three.js 直接播。带一个网页编辑器（外套、上衣、裤子的滑条、按部位选款式、实时版图、版本记录、自动查穿模）和现成的套装：直筒大衣、圆领上衣、直筒/收腿/阔腿裤、学院百褶裙、国风马面裙。还有打版笔记、面料软硬的量法、"看着不对"到"改哪里"的对照表、截图和录像脚本，以及让 Codex 照裁片画图案、几十秒换出一件新花样的脚本。Use when 要给角色做或改衣服、大衣、外套、衬衫、裤子、裙子，做换装，衣服像气球、贴身、穿模、肩线锯齿、领子悬空、开衩合不上、布料太软太硬，想从版型缝衣服，或要打开衣服编辑器。Triggers：做衣服、缝衣服、打版、版型、裁片、大衣、外套、裤子、百褶裙、马面裙、换装、衣服穿模、衣服像气球、衣服编辑器、布料模拟、换图案、换花色、给衣服画图案、garment、sewing pattern、cloth outfit。
---

# 缝衣服

路线：**平面版型 → 缝合 → 布料模拟 → 压成骨骼动画（SSDR）→ GLB**。不雕刻、不从身体表面往外推。衣服形状不对，先回版型和松量找原因，别在模拟后面修。

![six patterns](assets/six-patterns.gif)

## 第一次用

只在 macOS + Blender 5.2 上跑过；脚本里 Blender 的路径写死成 `/Applications/Blender.app`，别的系统要自己改。

1. 装 Blender 5.2、ffmpeg、tmux。
2. 在 Blender 的 Preferences → Get Extensions 里装 **MPFB**（用 2.0.17 测的）。
3. 下载 **MakeHuman system assets** 素材包并解开（[MPFB 素材页](https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html)，核心素材是 CC0）。解开后要能看到 `skins/`、`hair/`、`clothes/`。
4. 下载 three.js 示例里的 [Xbot.glb](https://github.com/mrdoob/three.js/blob/dev/examples/models/gltf/Xbot.glb)，待机、走、跑三段动作都从它来。角色和动作出自 Mixamo，用之前自己看 Mixamo 的条款，**不要把生成的人体或成品 GLB 当素材再分发**。

仓库里不带任何人体和动作文件，下一步会用上面两样在本机生成。

## 开工

```bash
zsh ~/.claude/skills/sewn-garments/scripts/new_workshop.sh <新目录> <Xbot.glb> <素材目录> [端口=18788]
```

它把 `assets/workshop/` 复制成一个独立的工作目录，生成男女两个人体，再用 tmux 跑起编辑器。已经有工作目录就接着用，不要另开，也不要在 skill 目录里干活。电脑重启后只要重新起服务：

```bash
tmux new-session -d -s sewn-18788 "exec /Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13 -I '<目录>/编辑器/server.py' 18788"
```

新目录没有版本，要先做一次「做成能动的」才看得到人。

## 用编辑器做（外套 + 上衣 + 裤子，男模特）

网页和命令行走同一个接口、同一份版本记录：

```bash
curl -s localhost:18788/fit -H 'content-type: application/json' \
  -d '{"mode":"full","g":"coat","base":"<版本id，可省>","name":"短款宽肩","p":{"coat":{"hem":86,"vent":105,"sp_x":48}}}'
curl -s localhost:18788/state     # busy、stage、error、versions[].check（穿模点数）
```

- `quick` 只把 `g` 这一件缝好站着看；`full` 跑完三个动作并查穿模。没改过的里层从缓存拿。同一时间只能跑一个，忙时返回 409。
- 参数名、范围、默认值在 `编辑器/params.json`（页面上看到的单位：cm、°）。加滑条或改默认值：改 `gen_params.py` 再运行它，然后重启服务。
- 老版本缺的新参数要在 `server.py` 的 `flat()` 里补成「当时的做法」，不然旧版本重做会变样。

## 用命令行做裙装和裤装套装

```bash
cd <工作目录>; for s in sew sim pipe; do zsh src/outfits.sh $s nB; done      # 学院百褶裙 → web/nB.glb
```

套名和顺序写在 `src/outfits.sh` 开头。新款式就在那里加一行参数；全部参数的说明在 `src/look.py` 的文件头。

## 做新款式或新部位

1. 量身：`src/tailor/` 里是软尺脚本。软尺绷直绕过去，不要沿皮肤量。
2. 查 [references/pattern-notes.md](references/pattern-notes.md)：关键线、松量、裤/裙/衬衫/领子怎么画。
3. 可以让 Codex 画版型图和缝制步骤图。**形状和步骤听它的，数字用公式和量身结果算。**
4. 先只缝合看静止形状，对了再跑动作。
5. 面料软硬用 `src/fabric_test.py` 对着真布校，不要凭眼调；对照值在它的文件头。

## 同一版型换图案（大衣）

版型和动作定了以后，换花样只换贴图，不重新缝、不重新模拟。Codex 画一套约 45 秒，换上身约 16 秒。

```bash
PY=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13; cp 编辑器/.工作/c/layout_coat.json 花样/     # 必须是这件 GLB 自己的版图；下一次缝会覆盖，做完就存
$PY -I src/art.py template 花样/layout_coat.json 花样/模板.png
zsh src/art_codex.sh 花样/模板.png 花样/鹤.png "deep navy wool with one big white crane across the whole back piece, gold and teal waves along the hem at the same height on fronts and back"
$PY -I src/art.py apply 花样/layout_coat.json 花样/鹤.png 编辑器/版本/<id>/coat.glb web/鹤A.glb '#0c1128'     # 最后是领子和贴边的底色
zsh src/qa/glb_shots.sh 看.png 鹤A
```

- 几套图案可以同时让 Codex 画。描述用英文，写清哪片放什么；要跨侧缝接上的图案（海浪、花丛）写明「前后片同一高度」。
- 每片重合度打印出来，低于 0.75 会报错，重画即可。洋红是抠底色，图案里不能用。
- 后背是一整片，大图案能跨过后中缝；左右前片和袖子各画各的，字不会反。
- 领子单独用底色染，颜色照图案里的深色取，再压灰一点，纯色会显得太艳。
- 只支持大衣这五块的排版。别的衣服要改 `art.py` 里的 `place()`；改完先用带字母 F 的测试图验一遍方向。
- 几套放一个网页切换：GLB 和网页放同一目录，`EXT=1 $PY -I src/html.py 目录/index.html coat=素色 鹤A=鹤`。

### 要好看

第一版（鹤贴在胸口、红黄蓝野花、配什么都是蓝牛仔裤）不好看。后来管用的做法：

- 描述开头固定一段：`quiet luxury fashion house, museum-quality textile, at most four muted colours, generous negative space, nothing cartoonish, no clip-art, no saturated primaries`。一次画五六套，上身后只留最好的。
- 图案要么很大、裁掉一部分（线绣的鹤横跨后背），要么很淡（下摆一圈水墨山）；别放完整的小图标。大面积高饱和色块不要。
- 全身一起配：`$PY -I src/glb.py tint 进.glb 出.glb 'Pants=#2c2a2b' 'Sash=#1b1a1a' 'shoes=*0.4'`（`#色` 按明暗重新染，`*数` 只调饱和度，要加引号）。
- 纯黑会糊成一片，底色提到 #222 左右才看得见褶。
- 拍照加 `STUDIO='#d3cabc'`：暖灰无缝背景、柔光，不会把颜色推艳。

版型介绍视频：`glb.py cut`（大衣，按纸样剪）或 `glb.py flat`（裙、裤、衬衫，从 UV 还原裁片）→ `panel.py` 排成同比例的版面 → `qa/lookbook.sh` 并行录右半边 → ffmpeg 左右拼。拼的时候两边都要转成 bt709、tv range，不然底色差一档。

## 觉得不对时

先读 [references/troubleshooting.md](references/troubleshooting.md)，按症状找原因。说不出哪里不对时，用「叠轮廓」：把正面、背面截图交给 Codex 只重画衣服，再跑 `src/outline_diff.py` 标出差在哪（用法和提示词在文件头）。同一处修两轮没变化就停，往上游找：版型 → 缝合时的形状 → 碰撞壳 → 模拟参数 → 后处理。

## 交活前要查

1. `versions[].check`：身体和里层戳出衣服的点数，三个动作都看。
2. 反方向：`Blender -b --python src/qa/sink.py -- <版本>/coat.glb`，外套陷进裤子超过 3 mm 的点数。第一项是 0 时这一项仍可能有问题。
3. 截图自己看，站、走、跑各取几个时刻，正、侧、背都要有。数字是 0 不等于好看：

```bash
EDIT=http://127.0.0.1:18788/ H=.93 D=4.8 SHOTS='[["idle",0.5,0],["idle",0.5,180],["walk",0.3,140],["run",0.4,180]]' zsh src/qa/shots.sh 看.png <版本id> 4
```

   默认拍下摆（`H=.6 D=2.2`，单位米：看的高度、距离）。看全身用 `H=.93 D=4.8`。
4. 录像和单文件网页：`zsh src/qa/video.sh <版本id> <名字>`。
5. 前后对比只拿站姿下结论；走跑的截图不一定是同一瞬间。

## 限制

- 编辑器只有男模特这一身；女模特的裙装走命令行，不进编辑器。
- 导出的是按动作算好的骨骼动画。游戏里换新动作要重新模拟，不会实时飘。
- 人体来自 MPFB / MakeHuman（所选素材标 CC0），动作来自 Mixamo 的 X Bot。`people/` 和成品 GLB 里带着 Mixamo 的骨架和动作，公开前先核对 Mixamo 的条款。
- A 字长大衣（下摆围 164 cm）跑步时有轻微穿模，站和走没有。
- 换别的角色：`src/make_human.py` 把 X Bot 骨架挪到新人体上，输出 `_sim.glb`（模拟用）和 `_show.glb`（显示用）；`build.py` 里藏身体的高度和版型的量身默认值都要跟着改。

## 依赖

- Blender 5.2（全程后台跑）、MPFB 扩展、MakeHuman system assets、`Xbot.glb`、ffmpeg、tmux。
- 换图案要 [Codex CLI](https://github.com/openai/codex) 出图（`src/art_codex.sh`）；用别的出图工具也行，照模板的轮廓画、底色留洋红。
- 截图和录像脚本（`src/qa/`）用的是 ego lite 的 `ego-browser` 命令。没有的话照脚本里的步骤换成 Playwright：打开网页、设机位、逐帧存图。不影响做衣服。

## 来源

- [TY（@dycwjb5992363）](https://x.com/dycwjb5992363)：这件事从 TY 的布料帖开始；裙褶要真的建出来、不靠贴图，也是 TY 说的。
- [FormFabric](https://github.com/nodemode-dev/formfabric)（Apache-2.0）：缝线两侧取同样多的点；`fabric_test.py` 的参考值按它的面料表换算。没有用它的代码。
- [GarmentCode](https://github.com/maria-korosteleva/GarmentCode)（MIT）：最早缝的现成版型。`src/lib/gc_pattern.py` 能读它的 JSON，仓库里没带它的文件。
- 打版资料的出处在 [references/pattern-notes.md](references/pattern-notes.md) 末尾。
- 编辑器里带了 [three.js](https://github.com/mrdoob/three.js)（MIT，许可证在 `assets/workshop/编辑器/vendor/three-LICENSE`）。
