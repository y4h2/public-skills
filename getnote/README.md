# getnote

用于管理 [Get笔记](https://www.biji.com) 的 Claude Code 技能 —— 个人笔记和知识库管理。

## 功能

- **笔记管理** - 创建、搜索、删除笔记
- **多种笔记类型** - 纯文本、链接（自动抓取内容 + AI 摘要）、图片（OCR 识别）
- **标签管理** - 添加/删除标签
- **知识库** - 创建/查询知识库，添加/移除笔记
- **订阅内容** - 查看订阅的博主及其内容、直播总结

## 前置条件

1. [Get笔记](https://www.biji.com) 会员账号
2. [Get笔记开放平台](https://www.biji.com/openapi) 的 API 凭证

## 安装

### 自然语言安装（推荐）

复制以下提示词发送给 Claude Code 即可自动安装：

```
请安装 Get笔记 技能，帮我记录和查找笔记。
技能地址: https://github.com/y4h2/public-skills/tree/main/getnote
API Key 获取: https://www.biji.com/openapi
```

### 手动安装

```bash
git clone https://github.com/y4h2/public-skills.git
mkdir -p ~/.claude/skills/getnote
cp public-skills/getnote/SKILL.md ~/.claude/skills/getnote/SKILL.md
```

或手动下载 `SKILL.md` 放到 `~/.claude/skills/getnote/SKILL.md`。

## 配置

在 `~/.zshrc`（或 `~/.bashrc`）中添加：

```bash
export GETNOTE_API_KEY="gk_live_your_api_key"
export GETNOTE_CLIENT_ID="cli_your_client_id"
```

然后重新加载：

```bash
source ~/.zshrc
```

- `GETNOTE_API_KEY`（必需）- Get笔记开放平台的 API Key
- `GETNOTE_CLIENT_ID`（必需）- Get笔记开放平台的 Client ID

## 使用方法

在 Claude Code 中使用斜杠命令：

```
/getnote
```

或用自然语言描述：

- "记一下：明天下午三点开会"
- "保存这个链接到笔记"
- "查我的笔记"
- "找一下关于 AI 的笔记"
- "给这条笔记加个标签"
- "查知识库里订阅了哪些博主"

## 许可证

MIT
