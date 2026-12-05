# AnnCheng 求职技能集合

收录 AnnCheng 的求职相关 Skill。

## 程安决策系统

比较 Offer、求职转行或职业发展的选项。可以在对话里做一次分析，也可以在本机长期记录决定和结果。随包提供 627 条程安第二大脑公开资料。

[下载程安决策系统 ZIP](https://raw.githubusercontent.com/mars0216101/AnnCheng-job-search-skills/main/downloads/anncheng-decision.zip)

解压后，把 `anncheng-decision` 文件夹放进 Codex 的 `~/.codex/skills/`。有 Node.js 的用户也可以直接安装：

```sh
npx -y skills add mars0216101/AnnCheng-job-search-skills --skill anncheng-decision --agent codex -g -y
```

在 Codex 的新对话里输入 `$anncheng-decision`，再写下自己的情况。例如：

> $anncheng-decision 我拿到一个工业机器人销售 Offer。现在的岗位比较稳定，但能接触到的项目有限。帮我比较两边，列出答复之前最值得核实的条件。

需要跟踪这个决定时，可以接着说「把这次决定立案，结果出来后我再补」。资料检索使用 Python 3 标准库。

[查看 Skill 目录](skills/anncheng-decision)
