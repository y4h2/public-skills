# Public Skills

一组用于个人效率的 [Claude Code](https://docs.anthropic.com/en/docs/claude-code) 技能。

## 可用技能

| 技能 | 说明 |
|------|------|
| [getnote](./getnote/) | Get笔记 API - 创建、搜索、管理笔记和知识库 |
| [getnote-obsidian-sync](./getnote-obsidian-sync/) | 将 Get笔记 同步到本地 Obsidian vault |
| [dispatch-week](./dispatch-week/) | 每周一个「调度台」主 session：只派活、收汇报，要拍板的事集中到一张待决策页 |
| [ai-creature-rig](./ai-creature-rig/) | 一张图做出会动的 3D 生物：Tripo 图生 3D → 云 GPU 跑 UniRig 绑骨 → Blender 重算权重 → 自动生成待机/扇翅膀动画，含省钱清单、安全注意和已知问题 |
| [task-kickoff](./task-kickoff/) | 开工前一次问清目标、做到什么算完、哪些不能碰和预算，写成任务卡；用到八成汇报，到上限就停 |
| [codex-dispatch](./codex-dispatch/) | Claude 拆任务、验收，Codex（gpt-6.3-astra）一次做一件边界清楚的事；token、调用次数、时长、看图张数都有上限 |
| [anime-hair-3d](./anime-hair-3d/) | 照原画用代码做动漫角色的 3D 头发：改原图、分层、放片、绑骨、导出 GLB，带露头皮和穿插检查。做过高马尾和短碎发 |
| [sewn-garments](./sewn-garments/) | 给 3D 角色做衣服：画平面版型，在 Blender 里缝好、跑布料模拟，导出 three.js 能播的 GLB。带网页编辑器、打版笔记和让 Codex 在裁片上画图案的脚本（[English](./sewn-garments/README.md)） |

## 安装

### 自然语言安装（推荐）

复制以下提示词发送给 Claude Code 即可自动安装：

**安装 getnote：**

```
请安装 Get笔记 技能，帮我记录和查找笔记。
技能地址: https://github.com/y4h2/public-skills/tree/main/getnote
API Key 获取: https://www.biji.com/openapi
```

**安装 getnote-obsidian-sync：**

```
请安装 Get笔记同步 技能，帮我把 Get笔记 同步到本地 Obsidian。
技能地址: https://github.com/y4h2/public-skills/tree/main/getnote-obsidian-sync
API Key 获取: https://www.biji.com/openapi
```

**安装 dispatch-week：**

```
请安装调度台技能，帮我用一个主 session 管理每周派出的多个 session。
技能地址: https://github.com/y4h2/public-skills/tree/main/dispatch-week
装好后把 SKILL.md 里的待决策页链接换成我自己的。
```

**安装 ai-creature-rig：**

```
请安装 AI 生物绑骨技能，帮我把 AI 生成的 3D 生物绑骨并做动画。
技能地址: https://github.com/y4h2/public-skills/tree/main/ai-creature-rig
需要：本机 Blender 5.x、Runpod 账号（租 NVIDIA GPU）、RUNPOD_API_KEY 环境变量。
```

![dragon flap](./ai-creature-rig/assets/dragon_flap.gif)

**安装 anime-hair-3d：**

```
请安装动漫头发技能，帮我照原画做角色的 3D 头发。
技能地址: https://github.com/y4h2/public-skills/tree/main/anime-hair-3d
需要：Node 20+、Chrome、playwright-core；改原图和出分束图用 Codex CLI 或别的图片工具。
```

![anime hair](./anime-hair-3d/assets/motion.gif)

**安装 sewn-garments：**

```
请安装做衣服技能，帮我从平面版型给 3D 角色缝衣服。
技能地址: https://github.com/y4h2/public-skills/tree/main/sewn-garments
需要：macOS、Blender 5.2 + MPFB 扩展、MakeHuman system assets、three.js 示例里的 Xbot.glb、ffmpeg、tmux。
```

![six patterns](./sewn-garments/assets/six-patterns.gif)

### 一键安装（所有技能）

```bash
git clone https://github.com/y4h2/public-skills.git
cd public-skills

# 安装所有技能
for skill in getnote getnote-obsidian-sync dispatch-week ai-creature-rig task-kickoff codex-dispatch anime-hair-3d sewn-garments; do
  mkdir -p ~/.claude/skills/$skill
  cp -R $skill/. ~/.claude/skills/$skill/   # ai-creature-rig、anime-hair-3d、sewn-garments 带脚本和测试页，要整个目录
done
```

### 安装单个技能

```bash
git clone https://github.com/y4h2/public-skills.git

# 示例：仅安装 getnote
mkdir -p ~/.claude/skills/getnote
cp public-skills/getnote/SKILL.md ~/.claude/skills/getnote/SKILL.md
```

### 手动安装

下载对应技能文件夹中的 `SKILL.md`，放到以下路径：

```
~/.claude/skills/<技能名称>/SKILL.md
```

## 配置

getnote 和 getnote-obsidian-sync 需要 Get笔记 API 凭证（dispatch-week 不需要；ai-creature-rig 需要 `RUNPOD_API_KEY`，见其 SKILL.md 的「安全注意」）。在 `~/.zshrc`（或 `~/.bashrc`）中添加：

```bash
export GETNOTE_API_KEY="gk_live_your_api_key"
export GETNOTE_CLIENT_ID="cli_your_client_id"
```

前往 [Get笔记开放平台](https://www.biji.com/openapi) 获取凭证。

然后重新加载 shell：

```bash
source ~/.zshrc
```

## 使用方法

安装后，可在 Claude Code 中通过斜杠命令或自然语言使用：

```
/getnote                    # 管理笔记和知识库
/getnote-obsidian-sync      # 同步笔记到本地 Obsidian vault
```

也可以直接描述你想做的事：

- "记一下：明天下午开会"
- "同步Get笔记到Obsidian"
- "查我的笔记"

## 许可证

MIT
