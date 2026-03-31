# getnote-obsidian-sync

用于将 [Get笔记](https://www.biji.com) 同步到本地 Obsidian vault 的 Claude Code 技能，生成 `.md` 文件。

## 功能

- **增量同步** - 仅拉取新笔记，跳过已同步的
- **Obsidian 兼容 Markdown** - 包含 id、标题、标签、时间戳的 frontmatter
- **多种笔记类型** - 纯文本、链接（含 AI 摘要 + 原文）、录音/会议（含转写）
- **自动分类** - 按类型分文件夹（`链接收藏/`、`会议录音/`、`个人录音/`、`文本笔记/`）
- **主题细分** - 链接笔记按关键词进一步分入主题子文件夹（AI、创业、游戏、前端等）
- **录音转写** - 可选通过详情接口获取录音/会议笔记的完整转写
- **大整数安全** - 使用 Python 解析 JSON，避免 64 位整数精度丢失

## 前置条件

1. [Get笔记](https://www.biji.com) 会员账号
2. [Get笔记开放平台](https://www.biji.com/openapi) 的 API 凭证

## 安装

### 自然语言安装（推荐）

复制以下提示词发送给 Claude Code 即可自动安装：

```
请安装 Get笔记同步 技能，帮我把 Get笔记 同步到本地 Obsidian。
技能地址: https://github.com/y4h2/public-skills/tree/main/getnote-obsidian-sync
API Key 获取: https://www.biji.com/openapi
```

### 手动安装

克隆仓库并将技能文件复制到 Claude Code 技能目录：

```bash
git clone https://github.com/y4h2/public-skills.git
mkdir -p ~/.claude/skills/getnote-obsidian-sync
cp public-skills/getnote-obsidian-sync/SKILL.md ~/.claude/skills/getnote-obsidian-sync/SKILL.md
```

或手动下载 `SKILL.md` 放到 `~/.claude/skills/getnote-obsidian-sync/SKILL.md`。

### 可选：安装 getnote 技能

如果还需要完整的 Get笔记 API 能力（创建笔记、管理标签、知识库等）：

```bash
mkdir -p ~/.claude/skills/getnote
cp public-skills/getnote/SKILL.md ~/.claude/skills/getnote/SKILL.md
```

## 配置

在 `~/.zshrc`（或 `~/.bashrc`）中添加：

```bash
export GETNOTE_API_KEY="gk_live_your_api_key"
export GETNOTE_CLIENT_ID="cli_your_client_id"
export GETNOTE_SYNC_DIR="/path/to/your/obsidian/vault/getnote"  # 可选
```

然后重新加载：

```bash
source ~/.zshrc
```

- `GETNOTE_API_KEY`（必需）- Get笔记开放平台的 API Key
- `GETNOTE_CLIENT_ID`（必需）- Get笔记开放平台的 Client ID
- `GETNOTE_SYNC_DIR`（可选）- 同步目标目录。未设置时每次运行会询问你要同步到哪个文件夹，不会使用默认值

## 使用方法

在 Claude Code 中使用斜杠命令：

```
/getnote-obsidian-sync
```

或用自然语言描述：

- "同步Get笔记到Obsidian"
- "把Get笔记同步到本地"

### 常用操作

**同步新笔记：**
```
/getnote-obsidian-sync
```

**整理归类已同步的笔记：**
> "帮我整理归类笔记"

**补充录音的转写原文：**
> "帮我补充录音的转写原文"

## 输出目录结构

```
getnote/
├── 收藏/              # 新同步的笔记（未分类）
├── 文本笔记/          # 纯文本笔记
├── 个人录音/          # 个人录音
├── 会议录音/          # 会议录音
└── 链接收藏/          # 链接收藏
    ├── AI编程与工具/
    ├── AI应用与趋势/
    ├── 创业与商业/
    ├── 游戏开发/
    ├── 内容与营销/
    ├── 前端与开发/
    ├── 产品与设计/
    ├── 个人成长/
    └── 其他/
```

## Markdown 格式

每条笔记保存为带 YAML frontmatter 的 `.md` 文件：

```yaml
---
id: "123456789012345678"
title: "笔记标题"
note_type: plain_text
tags:
  - 标签1
  - 标签2
source_url: "https://..."       # 仅链接类型
created_at: "2025-01-15 10:30:00"
updated_at: "2025-01-15 11:00:00"
synced_at: "2025-01-16 08:00:00"
---

# 笔记标题

笔记内容...
```

## API 限制

- **列表接口**：每页 20 条，无每日限制
- **详情接口**：每天 1000 次 —— 仅用于获取链接原文和录音转写
- **频率限制**：API 调用间隔 1 秒；遇到 429 错误时等待 10 秒重试

## 许可证

MIT
