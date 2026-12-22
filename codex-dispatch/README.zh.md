# codex-dispatch

[English](./README.md)

一个 Claude Code 技能：Claude 拆任务、验收，Codex（gpt-6.3-astra）一次只做一件边界清楚的事。

## 为什么

模型每调用一次，都要把整段对话重读一遍。有一次我让 Astra 自己看渲染图、自己接着改，上下文从 2 万 token 涨到了 24.5 万：

| | 放手跑的一个会话 | 派出去的 20 单 |
|---|---|---|
| 模型调用 | 163 次 | 152 次 |
| 输入 token | 2156 万 | 352 万 |
| 平均每次的上下文 | 13.2 万 | 2.3 万 |
| 按 API 价折算 | 约 $13 | 约 $6.6 |

两边做的活不一样，这里比的是单次调用的成本，不能当跑分看。缓存 token 便宜，所以 token 少了 6 倍，折成钱只省一半左右。Claude 写任务单、验收的花费没算在表里。

20 单里没有一单碰到上限。省在任务拆得小、每单开新会话，上限只是保险。

## 试一下

```bash
git clone https://github.com/y4h2/public-skills.git
cp -R public-skills/codex-dispatch ~/.claude/skills/
cd ~/.claude/skills/codex-dispatch

python3 scripts/session_usage.py                 # 看你自己的 Codex token 花在哪
bash examples/slugify/check.sh                   # 不通过：bug 还在
python3 scripts/dispatch.py run examples/slugify # 会用掉一点 Codex 额度
```

之后跟 Claude Code 说「把这个派给 Codex」就行。

- [SKILL.md](./SKILL.md)：哪些活适合派、步骤、上限、安全注意（英文）
- [templates/](./templates/)：任务单模板，和每单前面都带的规则
- [examples/slugify/](./examples/slugify/)：一张完整的小任务单
