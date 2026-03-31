# Public Skills

一组用于个人效率的 [Claude Code](https://docs.anthropic.com/en/docs/claude-code) 技能。

## 可用技能

| 技能 | 说明 |
|------|------|
| [getnote](./getnote/) | Get笔记 API - 创建、搜索、管理笔记和知识库 |
| [getnote-obsidian-sync](./getnote-obsidian-sync/) | 将 Get笔记 同步到本地 Obsidian vault |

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

### 一键安装（所有技能）

```bash
git clone https://github.com/y4h2/public-skills.git
cd public-skills

# 安装所有技能
for skill in getnote getnote-obsidian-sync; do
  mkdir -p ~/.claude/skills/$skill
  cp $skill/SKILL.md ~/.claude/skills/$skill/SKILL.md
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

两个技能都需要 Get笔记 API 凭证。在 `~/.zshrc`（或 `~/.bashrc`）中添加：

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
