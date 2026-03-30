# getnote-obsidian-sync

Claude Code skill for syncing [Get笔记](https://www.biji.com) (Get Note) to a local Obsidian vault as `.md` files.

## Features

- **Incremental sync** - only fetches new notes, skips already synced ones
- **Obsidian-compatible Markdown** - frontmatter with id, title, tags, timestamps
- **Multiple note types** - plain text, links (with AI summary + original content), audio/meeting recordings (with transcription)
- **Auto-classification** - organizes notes into folders by type (`链接收藏/`, `会议录音/`, `个人录音/`, `文本笔记/`)
- **Topic sub-classification** - link notes further sorted into topics (AI, startup, gaming, frontend, etc.) by keyword matching
- **Audio transcription** - optionally fetches full transcription via detail API for audio/meeting notes
- **Big integer safe** - uses Python for JSON parsing to avoid 64-bit integer precision loss

## Prerequisites

1. A [Get笔记](https://www.biji.com) account with membership
2. API credentials from [Get笔记 Open Platform](https://www.biji.com/openapi)

## Installation

Clone the repo and copy the skill file to your Claude Code skills directory:

```bash
git clone https://github.com/your-username/public-skills.git
mkdir -p ~/.claude/skills/getnote-obsidian-sync
cp public-skills/getnote-obsidian-sync/SKILL.md ~/.claude/skills/getnote-obsidian-sync/SKILL.md
```

Or manually: download `SKILL.md` and place it at `~/.claude/skills/getnote-obsidian-sync/SKILL.md`.

### Optional: Install the getnote skill

If you also want full Get笔记 API access (create notes, manage tags, knowledge bases, etc.):

```bash
mkdir -p ~/.claude/skills/getnote
cp public-skills/getnote/SKILL.md ~/.claude/skills/getnote/SKILL.md
```

## Configuration

Add the following to your `~/.zshrc` (or `~/.bashrc`):

```bash
export GETNOTE_API_KEY="gk_live_your_api_key"
export GETNOTE_CLIENT_ID="cli_your_client_id"
export GETNOTE_SYNC_DIR="/path/to/your/obsidian/vault/getnote"  # optional
```

Then reload:

```bash
source ~/.zshrc
```

- `GETNOTE_API_KEY` (required) - Your API key from Get笔记 Open Platform
- `GETNOTE_CLIENT_ID` (required) - Your client ID from Get笔记 Open Platform
- `GETNOTE_SYNC_DIR` (optional) - Target directory for synced notes. If not set, you'll be prompted each time

## Usage

In Claude Code, use the slash command:

```
/getnote-obsidian-sync
```

Or describe what you want naturally:

- "同步Get笔记到Obsidian"
- "把Get笔记同步到本地"
- "sync getnote to obsidian"

### Common workflows

**Sync new notes:**
```
/getnote-obsidian-sync
```

**Organize synced notes into folders:**
> "帮我整理归类笔记"

**Fetch full transcription for audio/meeting notes:**
> "帮我补充录音的转写原文"

## Output structure

```
getnote/
├── 收藏/              # Newly synced notes (uncategorized)
├── 文本笔记/          # Plain text notes
├── 个人录音/          # Personal audio recordings
├── 会议录音/          # Meeting recordings
└── 链接收藏/          # Link bookmarks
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

## Markdown format

Each note is saved as a `.md` file with YAML frontmatter:

```yaml
---
id: "123456789012345678"
title: "Note title"
note_type: plain_text
tags:
  - tag1
  - tag2
source_url: "https://..."       # link type only
created_at: "2025-01-15 10:30:00"
updated_at: "2025-01-15 11:00:00"
synced_at: "2025-01-16 08:00:00"
---

# Note title

Note content here...
```

## API limits

- **List API**: 20 notes per page, no daily limit
- **Detail API**: 1000 calls per day - used only for link original content and audio transcription
- **Rate limit**: 1 second between API calls; 10 second retry on 429 errors

## License

MIT
