---
name: ai-creature-rig
description: 从一张概念图做出「能动的 3D 生物」：Codex 出图 → Tripo 图生 3D → 云 GPU 上跑 UniRig 自动绑骨 → Blender 重算蒙皮权重 → 脚本按骨骼链生成待机/扇翅膀等循环动画 → three.js 测试页预览。适合龙、鸟、四足动物、怪物这类 Mixamo 管不了的非人形。附省钱清单（先在本机把模型准备好再开 GPU、一次批量绑、用完立刻 Terminate）、一键装环境脚本（已修好所有坑）、Runpod 代理 SSH 传文件脚本。Triggers：AI 绑骨、自动绑骨、auto rig、UniRig、SkinTokens、非人形绑骨、龙/鸟/四足绑骨、翅膀动画、扇翅膀、待机动画、蒙皮权重不对、身体跟着翅膀动、Tripo 模型做动画、图生 3D 做动作、云 GPU 跑模型、Runpod、4090 租卡、three.js 预览骨骼动画。
---

# ai-creature-rig

一条从「一张图」到「会动的 3D 生物 GLB」的流水线。2026-11-26 用一条龙实测跑通；UniRig 原权重版翅膀会扯皱、拖动身体，Blender 重算权重版明显更好。

![dragon flap](assets/dragon_flap.gif)

## 用到的平台

| 环节 | 平台 | 花费 | 备注 |
|---|---|---|---|
| 概念图 | Codex CLI（ChatGPT 订阅自带的出图） | 订阅内 | 任何出图工具都行，关键是姿势（见步骤 1） |
| 图生 3D | Tripo Studio 网页（studio.tripo3d.ai） | Best Quality 60 积分（黑五价，原价 130）；**导出不扣积分** | 已登录账号；免费版产物非商用且公开 |
| 绑骨 | UniRig（github.com/VAST-AI-Research/UniRig，MIT）跑在 Runpod RTX 4090 | $0.89/h，实测约 1.5h ≈ $1.3（含排坑）；照本 skill 做应 < 20 分钟 | Mac 跑不了：spconv 无 Mac 包、flash_attn 只支持 NVIDIA |
| 重算权重、做动画、减面、渲染检查 | 本机 Blender 5.x（后台脚本） | 免费 | `/Applications/Blender.app/Contents/MacOS/Blender -b --python ...` |
| 预览 | 本机 three.js 测试页（`viewer/`） | 免费 | 必须用 http 打开，双击 file:// 读不到模型 |
| 浏览器操作 | 任意浏览器（实测用 Ego Lite 自动化） | 免费 | Tripo 上传/生成/导出、看测试页 |
| 没用上的 | Hugging Face Space（社区 UniRig 页全坏）、HF 付费 GPU（贵一倍且不能登录调试）、Lambda/Modal | — | 见下方「为什么选 Runpod」 |

## 省钱清单（最重要）

GPU 按秒计费，**只在 UniRig 那一步需要它**。其余全部在本机或网页上做完，再开机。

1. **先准备好所有模型再开 GPU。** 顺序：出概念图 → Tripo 生成 → 在 Tripo 点 Export 拿到下载链接（不扣积分）→ 在本机 Blender 预览确认没问题。这些都不花 GPU 钱。
2. **一次开机批量绑。** `rig.sh` 支持一次传多个模型；每个模型一分钟内出结果。不要绑一个关一次（每次开机装环境 ~5 分钟）。
3. **环境一次装好，不现场排坑。** `scripts/pod/setup.sh` 已包含这次踩过的所有修复（LFS、OPT 配置、weights_only、libEGL、hf_transfer），这次排坑花了 1 小时多，照脚本 5 分钟。
4. **选便宜卡。** 推理只要 ≥8GB 显存的 NVIDIA：RTX 3090 / A5000 / 4000 Ada 都够，4090 只是没货时的选择。On-Demand，不要 Spot（装到一半被收回白装）。AMD（MI300X 等）不能用。
5. **不加 Persistent volume。** Container disk 50GB 够用；volume 停机也收存储费。
6. **用完立刻 Terminate，不是 Stop。** Container disk 停机就清空，Stop 没好处。`runpod.sh terminate <podId>`。
7. **文件别从本机往上推。** Runpod 代理 SSH 只给交互终端，上传要一行行灌 base64，23MB 跑了 10 分钟都没传完。让 Pod 自己从 URL 下载（Tripo 导出链接就行），下行用 `pull.sh`（25MB 约 1 分钟）。
8. **大模型在 Pod 上减面也行，但要温和。** Tripo Best Quality 出 490 万面；一刀减到几万面会把 UV 搞乱，出现满身黑斑（这次没修）。宁可减到 15–20 万面，或先在 Tripo 里用重拓扑/Smart Mesh（可能扣积分，没实测）。
9. **不要在 Tripo 里点 Auto Rig**（要用 UniRig 时），省积分；**不开** Generate in Parts / 8K（会员功能，用不上）。

## 流程

### 0. 前提
- 本机：Blender 5.x；SSH **公钥**（`~/.ssh/id_ed25519.pub`）贴到 Runpod Settings → SSH Public Keys（最好开机前贴；实测开机后贴，代理 SSH 也立即生效）。
- `RUNPOD_API_KEY`：Runpod 新版「Developer API」key，只认 REST v2 `https://api.runpod.io/v2`（GraphQL 回空错误，`rest.runpod.io` 解析不到）。

### 1. 概念图（本机）
提示词要点：单个生物、全身、**四足站立 + 翅膀完全展开 + 尾巴伸直**（绑骨友好的 T-pose）、3/4 前视、纯白背景、无地面阴影、不裁切。
用你习惯的出图工具（实测用 Codex CLI），英文提示词效果更稳。

### 2. Tripo 图生 3D（网页）
studio.tripo3d.ai → 首页上传图片（`setInputFiles("input[type=file]")`）→ Best Quality → Generate（约 6–8 分钟）→ Export → GLB / 2k 贴图。点导出时用 `waitForEvent("download")` 拿到 `d.url()`：这个签名链接就是给 Pod 下载用的。

### 3. 开 Runpod Pod（用户在网页点）
Pods → GPU（≥8GB NVIDIA，最便宜有货的）→ 模板 **PyTorch 2.8.0（CUDA 12.8）** → On-Demand → Container disk 50GB，不加 volume → SSH 打开。
`runpod.sh list` 拿到 proxy SSH 地址，`export POD_SSH=<podid>-<hash>@ssh.runpod.io`。

### 4. 装环境 + 绑骨（Pod，后台跑）
把脚本 base64 后用 `r.sh` 写到 Pod，`nohup` 后台跑，轮询日志：
```bash
B=$(base64 -i scripts/pod/setup.sh | tr -d '\n'); r.sh "echo $B | base64 -d > /root/setup.sh && (nohup bash /root/setup.sh > /root/setup.log 2>&1 &)"
# 等到 SETUP_DONE；然后
B=$(base64 -i scripts/pod/rig.sh | tr -d '\n'); r.sh "echo $B | base64 -d > /root/rig.sh; chmod +x /root/rig.sh"
r.sh "(nohup /root/rig.sh dragon '<Tripo 链接>' bird '<链接2>' > /root/rig.log 2>&1 &)"
pull.sh /workspace/UniRig/results/dragon_rigged.glb ~/gen-image-out/dragon_rigged.glb
runpod.sh terminate <podId>
```
URL 里有 `&`，写进 r.sh 命令前先 base64 一次再在 Pod 上解开，避免引号问题。

### 5. 重算蒙皮权重（本机 Blender）—— 不要直接用 UniRig 的权重
UniRig 的**骨架**可用，**权重**在翅膀上很差：龙左肩一根骨带了 3.6 万个身体顶点（一扇翅膀躯干被拽走），翅根翅膜被扯皱。
```bash
$B -b --factory-startup --python scripts/blender/reweight.py -- in_rigged.glb out_reweighted.glb
```
做法：删掉合并时混进来的无蒙皮 Icosphere → 体素重建一个封闭替身 → **放大 100 倍**（模型 0.6m 时 Blender Bone Heat 全部失败）→ 自动权重 → Data Transfer 按最近面插值传回原网格 → 归一化。

### 6. 程序动画（本机 Blender）
```bash
$B -b --factory-startup --python scripts/blender/anim.py -- in.glb out_anim.glb report.json
```
- 按骨骼链自动分类：翅膀（左右）、尾巴、脖子、腿、身体。规则在世界坐标下判断（导入后骨架对象自带旋转），只用有蒙皮的网格算包围盒。
- 根链永远算身体；尾巴先于腿判断（尾巴末端常贴地）；翅膀的父链横向走向时算肩；腿、尾巴不会被翅膀覆盖。
- **自动排除「超过 40% 顶点在身体上」的翅膀骨**（真肩骨 75%+，上臂约 32%），不然扇翅膀会拖着身体。
- 生成 `idle`（3 秒：呼吸起伏、尾巴慢摆、转头、翅膀微动）和 `flap`（1 秒：翅膀 ±38° 上下、外段相位滞后、身体反向起伏、腿后收）。
- 检查分类：`kinds.py` 出彩色骨架三视图；检查权重溢出：`wcheck.py`。

### 7. 预览
```bash
cp -R viewer ~/gen-image-out/rig-test && cd ~/gen-image-out/rig-test
echo '[{"name":"龙","file":"dragon_anim.glb"}]' > models.json
python3 -m http.server 8765 --bind 127.0.0.1   # 打开 http://127.0.0.1:8765/
```
测试页：切模型、显示骨架/半透明/线框、点骨头看权重（红=受影响）、播动画、单根骨头滑块。


## 安全注意

- **密钥只放环境变量**（`RUNPOD_API_KEY` 写在 `~/.zshrc`），脚本只读变量，不打印、不写文件、不进 git。Runpod 新版 key 可按资源勾权限：只用到 Pods 读写，别的不勾最安全。
- **只上传 SSH 公钥**（`.pub`），私钥永远不离开本机。
- **Tripo 导出链接是带签名的临时凭证**（URL 里有 Policy/Signature），能直接下载你的模型：只传给自己的 Pod，不要贴到聊天、日志、仓库或推文里；它会过期。
- **Pod 是别人机房里的机器**：不要在上面放个人文件或长期密钥；做完立刻 Terminate，Container disk 随之销毁。
- **预览服务只绑本机**：`python3 -m http.server 8765 --bind 127.0.0.1`，不要绑 0.0.0.0 暴露到局域网。
- **从网上拿的模型和脚本先看再跑**：UniRig 的 setup 会从 GitHub / PyPI / Hugging Face 拉代码和权重，只在一次性 Pod 上跑，不在本机跑。
- **Tripo 免费版产物公开且非商用**：要商用或保密先看清条款、用付费版。

## 已知问题（实测还没解决）

1. **UniRig 蒙皮权重不能直接用**：翅膀这类细长结构权重会溢到身体（实测一根肩骨带了 3.6 万个身体顶点），翅根被扯皱。必须走步骤 5 用 Blender 重算。
2. **翅膀骨头太少**：每只翅膀只有 1 根主骨 + 1 根分叉，扇翅膀够用；收翅贴背、翅膜单独折叠做不了。要手动补骨或试 SkinTokens（未实测）。
3. **减面出黑斑**：Tripo Best Quality 490 万面，一次减到约 6 万面会把 UV 弄乱，满身黑斑。实测没修好；建议温和减面（15–20 万面）或 Tripo 重拓扑后再绑。
4. **骨头没有标准命名**（bone_0…）：不能直接套 Mixamo 等动作库，动作只能程序生成或手调。
5. **只做了待机和扇翅膀**：四足走路要 IK + 步态，没做。
6. **骨骼链分类是规则判断**：按位置、方向、长度和权重分翅膀/尾巴/腿/脖子，只在一条龙和一只长颈鹿上验证过，换体型（蛇、蜘蛛、多翼）可能要调阈值；先用 `kinds.py` 出彩色骨架图检查。
7. **Mac 本机跑不了 UniRig**：必须租 NVIDIA GPU。
8. **Runpod 代理 SSH 上传极慢**：只适合下载结果；输入文件要让 Pod 从 URL 拉。

## UniRig 装环境踩过的坑（setup.sh 已全部处理）
- 浅克隆没拉 LFS，`examples/*.glb` 是指针文件 → `Bad glTF: json error`
- OPT-350m 配置下载不完整（Pod 默认 `HF_HUB_ENABLE_HF_TRANSFER=1` 但没装 hf_transfer）→ 回落 12 头 → `embed_dim must be divisible by num_heads (1024, 12)`
- PyTorch ≥ 2.6 默认 `weights_only=True` → `Unsupported global: box.box.Box`，设 `TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1`
- merge 缺 `libEGL.so.1` → `apt install libegl1`
- `bpy==4.2` 只有 cp311 包 → venv 必须 Python 3.11
