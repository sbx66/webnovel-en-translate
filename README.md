<div align="center">

# 📖 webnovel-en-translate

**面向 Webnovel / Inkstone 的英文网文 Agent Skill**

全自动写审改 · 中文网文出海翻译 · 英文原创直写 · 男频 / 女频双频道

一句话写完一章：自己定爽点、自己写、四个智能体同时审、自己改，再请没看过的新读者试读，最后打包投稿

<br>

![version](https://img.shields.io/badge/version-4.7-4F46E5?style=for-the-badge)
![python](https://img.shields.io/badge/python-3.9+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![deps](https://img.shields.io/badge/依赖-零-22C55E?style=for-the-badge)
[![Tests](https://img.shields.io/github/actions/workflow/status/sbx66/webnovel-en-translate/test.yml?branch=main&style=for-the-badge&label=tests)](https://github.com/sbx66/webnovel-en-translate/actions/workflows/test.yml)
![license](https://img.shields.io/badge/license-MIT-64748B?style=for-the-badge)

<br>

**简体中文** · [English](README.en.md)

[🚀 快速开始](#start) · [✨ 功能](#features) · [🔄 流程](#flow) · [🛠️ 脚本](#tools) · [📊 评分](#scoring) · [❓ 问题](#faq)

</div>

<br>

<table>
<tr>
<td width="33%" valign="top">

### 👤 适合谁
想把中文网文翻译到 Webnovel 的作者，或直接用英文写网文的作者

</td>
<td width="33%" valign="top">

### 🚫 不适合
纯中文网文的去 AI 味<br>（请用中文写作类技能）

</td>
<td width="33%" valign="top">

### 🤖 支持的 AI
Gemini CLI、Claude Code 等支持 Skill 的 Agent；ChatGPT / Gemini / DeepSeek / Kimi 网页端用导出包

</td>
</tr>
</table>

---

<a id="start"></a>

## 🚀 快速开始

**① 安装**：放进你的 Agent 的 skills 目录，任选一个

```bash
# Gemini CLI
git clone https://github.com/sbx66/webnovel-en-translate.git ~/.gemini/config/skills/webnovel-en-translate
```

```bash
# Claude Code
git clone https://github.com/sbx66/webnovel-en-translate.git ~/.claude/skills/webnovel-en-translate
```

以后想更新到最新版：进到这个文件夹，运行 `git pull`。你写的书不在里面，不受影响。

**② 开一本书**

```bash
# 先进到刚才安装的文件夹：用 Claude Code 的是这个
cd ~/.claude/skills/webnovel-en-translate
# 用 Gemini CLI 的改成：cd ~/.gemini/config/skills/webnovel-en-translate

python3 scripts/init_book.py "My System Novel" --mode original --channel ml --dir ~/Desktop
```

自动生成 `story-bible.md`、`outline.md`、`pitch-pack.md`、`glossary.json`、`book_config.json` 和 `chapters/` 目录。

**③ 在对话里直接唤起功能菜单（也可以一句话直达）**

> 💬 打开 `webnovel-en-translate`（弹出功能菜单，回 **0–9** 或 **s** 即可）
>
> 💬 或者一句话直达：「自动写下一章」「写到 12000 词，写完做投稿包」「审第 5 章，有问题直接改」

**④ 终端交互式菜单 / 写完一键全检（统一 CLI）**

```bash
# 不带子命令直接运行，打开中文功能菜单（编号和对话里的一样：0-9，0 是签约后，s 是季节模式）
python3 scripts/webnovel.py ~/Desktop/my-system-novel

# 自动写下一章（它说一步，智能体做一步，再跑它给出的命令，直到 STATE: DONE）
python3 scripts/webnovel.py auto ~/Desktop/my-system-novel --chapters 1

# 自己写：先打包上下文任务书（大纲 + 术语 + 出场角色卡 + 伏笔 + 邻章衔接）
python3 scripts/webnovel.py context ~/Desktop/my-system-novel --chapter 1

# 写完一键全检（质检 + 书名/章节名 + 设定防吃书 + 伏笔债 + 声线 + 存稿）
python3 scripts/webnovel.py check ~/Desktop/my-system-novel

# 生成本地可视化进度与质量看板 dashboard.html
python3 scripts/webnovel.py dashboard ~/Desktop/my-system-novel
```

> [!TIP]
> 所有脚本只用 Python 标准库，**不需要安装任何依赖**。

---

<a id="features"></a>

## ✨ 功能一览

<table>
<tr>
<td width="50%" valign="top">

#### ✍️ 写作
- **全自动写审改**（`webnovel.py auto`）：3 个爽点挑 1 个 → 写 → 读者、剧情、事实、英文四个智能体同时审，互相看不到 → 只改有依据的地方 → 两个不知情的读者逐处盲比，没变好就退回 → 交稿页
- **零参考新读者**：只拿到正文的陌生人从第 1 章读起，说出在哪想走、接下来想看什么，他的要求进下一章的计划
- **双模式**：`Translate` 去水脱敏 → 两步按意翻译 → 去 AI 味与代词核对；`Original` 细纲 → 英语思维直写，新书默认 1,500–2,000 词
- **双频道**：`ML` 男频 / `FL` 女频，各有题材、爽点、文风和雷区
- **爽点台账**（`webnovel.py thrills`）：读者在等什么、哪件过期没还、接下来五章先还哪件；男频女频各有爽点库
- **特殊季节模式**（`webnovel.py season`）：列出约 40 个节日让你挑，下一章围绕它写；算得出赶不赶得上节日当天发
- **档位**：完整 / `--quick`；去 AI 味 `detect / edit / rewrite`

</td>
<td width="50%" valign="top">

#### 🔍 质检
- **新旧稿盲比**（`webnovel.py compare`）：同一章两稿匿名、换序各读一次，换了顺序仍被选中才算更好
- **AI 味评分** + **频道感知读者吸引力评分**（各 0–100）+ **MATTR 词汇丰富度**
- **书名 & 章节标题审计**：手机截断预览、和榜单书名对比 + 章节标题防剧透 / 去 AI 套话 / Title Case
- **整卷体检 & 可视化看板**：分数趋势、字数波动、钩子轮换、独立 `dashboard.html`
- **翻译对账 & 一致性**：数字术语漏译、Story Bible（支持分目录角色卡）、第一人称与配角声线对比

</td>
</tr>
<tr>
<td width="50%" valign="top">

#### 📚 防吃书
- **开新书先定人物和伏笔**（`webnovel.py import <书> --setup`）：3–6 张人物卡、3–5 条伏笔，你点头才写进去；每写完一章，有变化的人物卡自动加一行
- **导入旧书**（`webnovel.py import <文件>`）：几个智能体分段读完，整理出人物卡、伏笔表（还欠着的 / 已揭开的）、每章概要，再告诉你哪里好看、哪里矛盾、接下来怎么写；每条都要在原文里找得到出处
- **角色草稿卡 & 按章抽卡**（`webnovel.py cards`）：凭对话、称谓、动作找出还没记下来的角色，摘录原话生成草稿卡（性别是脚本猜的，会猜错，身份和动机留空，都要核对）；写新章时按细纲自动抽取当章角色卡注入上下文
- **Story Bible & 伏笔图谱**（`story_graph.py`）：追踪逾期/临期伏笔、连续 3 章平淡预警、角色掉线与诈尸；自动写作揭开了哪条伏笔，会在你的伏笔表里标成已回收
- **连续性核对**（`webnovel.py continuity`）：写下一章前自动带上你手记里的最新状态；核对账本算术、谁提前说漏秘密、手记引用的台词还在不在正文
- **改稿影响检查**（`webnovel.py impact`）：改完旧章，列出哪些手记、细纲和章节还在用旧的金额、时间、人名、台词
- **弹窗自动记账**（`webnovel.py payouts`）：从系统弹窗读出每笔花销 × 倍率 = 到账，算错的、没到账的直接指出来
- **写完自动回写**：每章的状态、钱、谁知道什么、埋下的伏笔自动记进手记，下一章开写前自动读

</td>
<td width="50%" valign="top">

#### 📈 签约与运营
- **从上榜书学来的写法**（[chart-craft.md](references/chart-craft.md)）：实读 6 本男频上榜书后提炼的开场、系统登场、七种章末、段评点和动笔前六问，写前 10 章时自动用上
- **同类书对比**（`webnovel.py peers`）：和 Webnovel 上榜的同类书比开头长短、系统多早出现、从第几章收费、日更几章、书名和标签
- **数据分析**（`webnovel.py data`）：把后台截图或表格给 AI，用大白话告诉你读者在哪一章走掉、最近是涨是跌、换封面书名有没有用
- **黄金三章漏斗**（`webnovel.py golden3`）：按四种常见开篇范式检查前三章的抓力、钩子接力和收藏点（经验规则，不是平台数据）
- **1~N 章子智能体连读总诊 & 后续推演**（`webnovel.py analyze`）：追读心电图 + 并行子智能体精读 + 接下来 3–5 章高留存走法处方
- **编辑视角**（`webnovel.py editor`）：一个没看过大纲的智能体连读前 30 章，对照真实拒签信的理由，找单章检查看不出的毛病：书名的承诺多久没兑现、同一种场面写了几遍、哪些人物说话一个样、读者可能在哪一章放下。每条带原文，不打分
- **签约后**（`webnovel.py signed`）：算好上架、保底、Win-win 的日子和存稿缺口，说清先做哪几件；看读者在哪一章走掉；整理评论、起草回复和作者的话，发不发由作者定；讲怎么留住老读者、怎么拉新读者。规则都标来源和年份
- **强力去 AI 味**（`webnovel.py deai`）：拿作者被拒的稿子和一百多章真人网文对比，数出十几种用滥的写法（摆弄小东西、碎句、停顿、没人会数的数字……），标出每一处、整章重写、再数一遍，最多三轮；数字、面板、人名不许丢，原稿留底。目标是读着顺，不是骗过检测
- **签约风险清单**（`webnovel.py contract`）：逐条对照官方公布的拒签原因，不打总分、不假装能预测结果
- **投稿包**（`webnovel.py submit`）：简介、申请表三栏、标签、封面提示词逐项查规则，正文转成可直接粘贴的纯文本；从不替你上传
- 官方门槛、AI 规定、前三章要求整理成一页，每条带链接和日期

</td>
</tr>
</table>

---

<a id="flow"></a>

## 🔄 自动写一章的流程

```mermaid
flowchart LR
    A["🎯 定爽点<br>3 选 1，结尾 3 选 1"] --> B["✍️ 写正文"]
    B --> C["🔍 四个智能体同时审<br>读者 / 剧情 / 事实 / 英文"]
    C --> D["🛠️ 改<br>有依据的才改"]
    D --> E["⚖️ 盲比<br>没变好就退回"]
    E --> F["👤 零参考新读者<br>前三章请 3 个"]
    F -- 两人卡在同一处 / 过半想走 --> D
    F --> G["📒 记台账和手记<br>出交稿页"]
    G -- 新读者的要求 --> A
    G --> H["📦 投稿包"]
```

- 直接改的：查实的错误、两个以上的人指出的同一处。**只有一个人提的列给你决定**，回“改 1、3”就行。
- 每条意见必须引用原句，在正文里找不到的作废；不打总分。
- 最多改两轮，改稿时新加的场景会再核对一次；旧稿自动备份；中途断了再跑同一条命令就接着来。
- 一个目标做完后再跑，只会告诉你做完了，不会自己开新章（防止误跑白花钱）。写下一章加 `--chapters 1`。
- 一章大约 11–13 个模型任务（前三章多，因为请 3 个新读者），`--quick` 约 6 个。

手动写也行：`context` 打包任务书 → 写或译 → 翻译的跑 `align_check` → `check` → 回写手记 → `format_inkstone`。

| 频率 | 要做的事 |
| :--- | :--- |
| 🗓️ 每天发布前 | 跑 `schedule.py`，存稿保持 **7 天以上** |
| 🔟 每 10 章 | 整卷 `qa_check.py chapters/` + `voice_check.py`；`thrills` 看有没有欠着没还的；让 AI 做一次记忆压缩 |
| ⭐ 前 3 章 / 付费前后两章 | 跑完整流程，别用 `--quick`；最好再找一个真人读 |

---

## 💬 对话示例

| 你想做的事 | 可以这样说 |
| :--- | :--- |
| 🧭 **打开功能菜单自己选** | **「打开 `webnovel-en-translate`」（弹出菜单，回 0–9 或 s 点选）** |
| 🆕 开新书 | 「用 webnovel-en-translate 开一本男频都市系统新书」 |
| 📥 **整理旧书** | 把文件发过去，随便怎么说：「帮我整理上面这本书」「这是我以前写的，接着写」 |
| 🌐 翻译 | 「翻译第 12 章，女频」 |
| 🤖 **全自动写** | **「自动写下一章」「连写 3 章」「写到 12000 词，写完做投稿包」** |
| 🎄 **写节日章** | **「启用特殊季节模式」**（列出约 40 个节日让你挑），或「写一章圣诞节」「写个万圣节番外」 |
| 🛠️ 审完直接改 | 「审第 5 章，有问题直接改」，看完交稿页回「改 1、3」 |
| ✍️ 自己一步步来 | 「用英文写下一章，先给我看细纲」 |
| 🧹 只查 AI 味 | 「这章去 AI 味，只打分不改（detect）」 |
| ⭐ 黄金三章体检 | 「对标 Webnovel 榜单审一下我的黄金三章能不能留住人加书架」 |
| 📚 阶段全量诊断 & 后续怎么写 | 「把我写的 1–14 章交给子智能体连读分析，看看哪掉读者、接下来怎么写最吸睛」 |
| 📝 准备投稿 | 「看看这本书签约有什么风险」「做投稿包」 |
| 🎨 写包装 / 起书名 | 「帮我起 5 个英文书名并跑 title_check 打分」「帮我写 Inkstone 申请表 / 简介」 |
| 💭 分析评论 | 「这是第 10–15 章的评论，帮我分析该改什么」 |
| 🩺 救数据 | 「曝光高点击低怎么救」 |

---

<a id="tools"></a>

## 🛠️ 脚本工具箱

所有脚本都在技能目录下运行，点击展开查看用法。

| 脚本 | 用途 | 什么时候用 |
| :--- | :--- | :--- |
| **`webnovel.py`** | **统一总控 CLI & 交互菜单（`auto / import / editor / deai / signed / season / thrills / submit / menu / init / doctor / check / golden3 / analyze / cards / titles / context / dashboard / contract / continuity / payouts / impact / data / peers / compare`）** | **日常首选入口** |
| **`auto_write.py`** | **自动写审改的流程控制：排步骤、核对引用、合并意见、盲比、退回、交稿页** | **写每一章** |
| **`season.py`** | **特殊季节模式：节日列表、日期、赶不赶得上发布，下一章围绕节日写** | **过节前两周** |
| **`thrills.py`** | **爽点台账：读者在等什么、过期没还、接下来五章的安排** | **定下一章之前** |
| **`submit_pack.py`** | **查简介和申请表，打投稿包** | **投稿前** |
| `manuscript_analyze.py` | **黄金三章连续转化漏斗（0–100）+ 1~N 章追读心电图 & 子智能体分窗器** | **前三章打磨 / 阶段复盘卡文** |
| `init_book.py` | 一键建好书的文件夹，或 `--bind` 绑定已有项目（只加配置文件） | 开新书 |
| `qa_check.py` | 质检 + 双评分 + MATTR + 整卷体检 | 每章写完 |
| **`import_book.py`** | **导入旧书（读完建人物卡、伏笔表、评估），或给新书定人物和伏笔** | **接入旧书 / 开新书** |
| **`editor_check.py`** | **编辑视角：连读前 30 章，对照真实拒签理由** | **申请签约前 / 被拒后** |
| **`deai.py`** | **强力去 AI 味：标出用滥的写法、重写、核对数字和人名、复查，最多三轮，原稿留底** | **读着像 AI 写的时候** |
| **`signed.py`** | **签约后：上架、保底的日子，存稿和加更，读者在哪走掉，整理评论，备作者的话** | **签约以后，每周一次** |
| `character_cards.py` | 自动发现漏记角色并在 `characters/` 或 `设定/角色/` 生成草稿卡片 | 有新配角出场时 |
| `title_check.py` | 书名检查清单（手机截断预览；分数只当参考）+ 章节标题防剧透/去 AI 腔 | 开书起名 & 每章命名 |
| `story_graph.py` | 伏笔逾期/临期追踪、连续平淡章冷却、常驻角色掉线 | 每章 / 每卷 |
| `align_check.py` | 中英对账 | 翻译模式每章 |
| `bible_check.py` | Story Bible 一致性（支持单文件或 `设定/` 目录 + 诈尸检测） | 每章回写 Delta 前 |
| `continuity.py` | 手记、账本、谁知道什么的核对，单章证据页 | 每章写完 |
| `payouts.py` | 从系统弹窗自动记账，核对倍率和到账 | 系统 / 返现文每章 |
| `revision_impact.py` | 改完旧章，找出还在用旧说法的地方 | 每次改旧章 |
| `reader_data.py` | 后台数据分析：哪一章掉读者、周对周涨跌、改动前后 | 上线满 2 周后，每周一次 |
| `peers.py` | 和 Webnovel 同类上榜书对比 | 开书、写完前 3 章、定收费章时 |
| `blind_compare.py` | 新旧稿盲比 | 大改之后 |
| `voice_check.py` | 角色声线对比（支持第一人称 `--narrator` 与称谓） | 每 10 章 |
| `format_inkstone.py` | 转 Inkstone 纯文本（支持 `--keep-italic`） | 发布前 |
| `schedule.py` | 日更、存稿、签约节点 | 每天 |
| `build_exports.py` | 导出给网页端 AI | 用 ChatGPT 等网页版时 |

<details open>
<summary><b>🤖 webnovel.py auto</b>：全自动写、审、改、试读</summary>

```bash
python3 scripts/webnovel.py auto 书的文件夹 --chapters 1                  # 写下一章
python3 scripts/webnovel.py auto 书的文件夹 --chapters 3                  # 连写三章
python3 scripts/webnovel.py auto 书的文件夹 --until-words 12000 --submit  # 写到够申请签约，再打投稿包
python3 scripts/webnovel.py auto 书的文件夹 --chapter 5                   # 已有的章，审完直接改
python3 scripts/webnovel.py auto 书的文件夹 --chapter 5 --fix 1,3         # 按交稿页的编号改
python3 scripts/webnovel.py auto 书的文件夹 --chapter 5 --ask "结尾换成他没追上"
python3 scripts/webnovel.py auto 书的文件夹 --status                      # 写到哪了
```

- 脚本自己不调用模型，也不联网；它把每一步写成任务单，由你的 AI 去做，再检查结果
- 交稿页在 `_auto/ch005/report.md`：新读者怎么说、改了哪几句（新旧对照）、需要你决定什么
- 加 `--quick` 大约省一半；你用的工具开不了子智能体就加 `--solo`
- 一章样稿实测（2026-12-23，改了两轮）：三个新读者都会点下一章，改了 8 处，另有 1 处盲比没赢，自动退回

详细说明见 [auto-write.md](references/auto-write.md)。

</details>

<details>
<summary><b>📥 webnovel.py import</b>：导入旧书 / 新书的人物和伏笔</summary>

```bash
python3 scripts/webnovel.py import 我的旧书.docx --channel fl            # 整本一个文件：自动按章拆开
python3 scripts/webnovel.py import 旧书的文件夹 --channel ml --title "书名"  # 一章一个文件也行
python3 scripts/webnovel.py import 书的文件夹                            # 下一步，照提示做，直到让你确认
python3 scripts/webnovel.py import 书的文件夹 --confirm                  # 看过没问题，写进书里
python3 scripts/webnovel.py import 新书的文件夹 --setup --idea "离婚当天，她用一块钱买下前夫家最值钱的船"
```

- 认得 `.txt`、`.md`、`.docx`；原稿不动，复制一份再处理
- 大约每 10 章开一个智能体读，再加一个汇总；超过 4 段会先问你
- 每条都附原文，脚本找不到出处的会扔掉；猜的标“待确认”；但读漏、看错还是可能的，所以要你点头
- 你自己写过的人物卡和设定不会被覆盖，只补空着的
- 中文旧书也能导入，整理好以后按翻译模式接着做

</details>

<details>
<summary><b>🎄 webnovel.py season</b>：特殊季节模式</summary>

```bash
python3 scripts/webnovel.py season 书的文件夹                                    # 列出节日，从近到远
python3 scripts/webnovel.py season 书的文件夹 --pick "Christmas" --published 12  # 选节日，算出排在第几章
python3 scripts/webnovel.py season 书的文件夹 --idea "他准备了礼物，她却已经走了"     # 记下你挑的点子
python3 scripts/webnovel.py season 书的文件夹 --pick Halloween --level 3         # 1 点缀 / 2 融入主线（默认）/ 3 番外
python3 scripts/webnovel.py season 书的文件夹 --custom "开山节"                   # 书里自创的节日
python3 scripts/webnovel.py season 书的文件夹 --off                              # 不要了
```

- 选好以后照常跑 `auto`；写完那一章自动关闭
- 故事里的时间对不上会停下来问你，不会硬跳时间线；异世界没有圣诞节，就写它自己的节日
- 大节前 14 天提醒一次，不会自己开启；翻译模式不能用

</details>

<details>
<summary><b>🧭 webnovel.py</b>：统一总控 CLI</summary>

```bash
# 1. 开新书，或无损绑定已有中文/英文小说目录（自动识别 正文/ 设定/ 大纲/）
python3 scripts/webnovel.py init "My System Novel" --channel ml --dir ~/Desktop
python3 scripts/webnovel.py init "Lost and Found" --channel ml --bind ~/Desktop/我的书 --narrator Owen

# 2. 写/译第 16 章前，一键生成上下文任务书（细纲 + 禁用词 + 到期伏笔 + 前两章结尾）
python3 scripts/webnovel.py context ~/Desktop/my-system-novel --chapter 16

# 3. 黄金三章连续漏斗体检 & 1~14 章全量追读遥测（配合子智能体连读推演后续剧情）
python3 scripts/webnovel.py golden3 ~/Desktop/my-system-novel
python3 scripts/webnovel.py analyze ~/Desktop/my-system-novel --range 1-14

# 4. 完稿一键全检 + 自动发现/生成缺失的角色卡 + 书名/章节标题检查
python3 scripts/webnovel.py check ~/Desktop/my-system-novel --paywall 35
python3 scripts/webnovel.py cards ~/Desktop/my-system-novel --write
python3 scripts/webnovel.py titles ~/Desktop/my-system-novel --book-title "100x Crit Fishing System"

# 5. 签约风险清单、投稿包 & 零依赖可视化看板 dashboard.html
python3 scripts/webnovel.py contract ~/Desktop/my-system-novel
python3 scripts/webnovel.py submit ~/Desktop/my-system-novel
python3 scripts/webnovel.py dashboard ~/Desktop/my-system-novel
```

</details>

<details>
<summary><b>🏷️ title_check.py & story_graph.py</b>：书名/章节名打分 & 伏笔节奏图谱</summary>

```bash
# 英文书名检查（42 字符手机截断预览 + 题材词 + AI 套话拦截，分数只是提示）& 全书章节标题体检
python3 scripts/title_check.py chapters/ --book-title "Every Fish I Catch Comes Back as Gold" --channel ml

# 伏笔逾期/临期追踪 + 连续 3 章平淡预警 + 常驻角色 10 章掉线提醒
python3 scripts/story_graph.py story-bible.md chapters/ --outline outline.md
```

</details>

<details>
<summary><b>📁 init_book.py</b>：一键开书</summary>

```bash
python3 scripts/init_book.py "Book Title" --mode original --channel ml
python3 scripts/init_book.py "Book Title" --mode translate --channel fl --dir ~/Desktop
```

- 文件夹名跟着书名走，中文书名也行
- 目标文件夹已存在且不为空时会拒绝执行，不会覆盖你的稿子
- 生成的 `book_config.json` 里的单章字数范围，`qa_check.py` 会自动读取

</details>

<details>
<summary><b>🔍 qa_check.py</b>：质检打分</summary>

```bash
python3 scripts/qa_check.py chapter.md                          # 单章
python3 scripts/qa_check.py chapters/                           # 整个目录：累计字数、签约节点和整卷体检表
python3 scripts/qa_check.py chapters/ --glossary glossary.json  # 带术语表（也支持 .md）
python3 scripts/qa_check.py chapters/ --json                    # 输出 JSON
python3 scripts/qa_check.py chapters/ --strict                  # 有不合格章节时退出码为 1
```

输出示例：

```text
=== tests/clean_chapter.md ===
Words: 174 [SHORT]  |  AI score: 0/100 [PASS]  |  Dashes/1k: 0.0  |  MATTR: 0.781
Sentences: 22  mean 7.9  stdev 6.58 (<4.5 = too uniform)
Dialogue ratio: 21%  |  -ly adverbs/1k: 0.0  |  Hook: system
Reader appeal (ML): 100/100 [A]  opening 20  ending 25  payoff 20  dialogue 15  mobile 20
RESULT: NEEDS WORK          # 只因为样章太短；分数不影响结果
```

全部检查项：

| 类别 | 检查项 |
| :--- | :--- |
| 🔴 硬性错误（直接不合格） | 汉字 / 全角残留、直译雷区（integral、copy dungeon 等）、AI 提示词残留（"Certainly! Here is the next chapter"）、大段重复、低于字数下限 |
| 🟡 可能是直译（只提醒） | cleared the copy、golden finger、return cash、workdesk：正常英文里也会出现，看一眼再决定 |
| 💗 女频专项（只提醒） | 写男主的套话（his eyes darkened、smirked、sparks shot）过多、女主原谅他的那一句、强迫场面 |
| 🤖 AI 句式 | not just…but、wasn't…it was、not because…but because、Not X. Not Y. Just Z.、自问自答（The worst part? He knew.）、镜像对称句、强行三连、自夸洞察（That's the real unlock）、句尾 -ing 从句 |
| 👁️ 视角与信息密度 | 套话式情绪标签（a mix of anger and…、a flicker of doubt）、身体反应和气味写太多、旁白替读者总结意义、Then / Meanwhile 等连接词开头过密 |
| 💬 对话 | 念双方都知道的设定（As you know…）、反复叫对方名字 |
| 🤖 AI 用词 | delve、tapestry、quietly、jaw worked 等高频词；Elara、Lyra、Voss 等 AI 爱用的名字 |
| 🎵 节奏 | 节拍器节奏（连续 6 句都在 15–25 词）、句长标准差、假爽短句、破折号密度与夹心破折号、重复四词短语、-ly 副词密度 |
| 📱 排版 | 文字墙、冒号引对话、引号外标点、连续 3 段无标签对话 |
| 🧩 一致性 | 短段落 he/she 混用、术语表大小写与禁用词 |
| 🎣 读者吸引力 | 开头钩子、章末钩子、平淡结尾、爽点密度、对白占比、手机可读性 |
| 📊 整卷体检（目录模式） | AI 分与吸引力分趋势、单章字数波动、钩子类型连续重复、无钩子章节 |

</details>

<details>
<summary><b>🔢 align_check.py</b>：翻译对账（Translate 模式）</summary>

```bash
python3 scripts/align_check.py source_zh/ch12.md chapters/ch12.md --glossary glossary.json
python3 scripts/align_check.py source_zh/ chapters/ --glossary glossary.json   # 按文件名里的章节号自动配对
```

- 中文里的数字（含"三千五百""两万""1.5万"）在译文里找不到就报出来，成语里的数字自动忽略
- `glossary.json` 用 `{"中文": "English"}` 格式，中文术语出现了、英文译名却没出现就报漏译
- 英文词数 ÷ 中文字数的比例过低，或某一段落区间比例骤降，提示可能漏译

</details>

<details>
<summary><b>🧩 bible_check.py</b>：Story Bible 一致性</summary>

```bash
python3 scripts/bible_check.py story-bible.md chapters/
```

- 正文里出现 3 次以上、但 Story Bible 没记的名字
- 和 GENDER LOCK 锁定性别不一致的代词（初筛，需要人工确认）
- Story Bible 里有、但这几章没出场的角色

</details>

<details>
<summary><b>🧾 continuity.py</b>：手记、账本、谁知道什么</summary>

```bash
python3 scripts/webnovel.py continuity 书的文件夹               # 全书核对
python3 scripts/webnovel.py continuity 书的文件夹 --chapter 18  # 单章证据页：正文里的金额 + 相关手记
python3 scripts/webnovel.py continuity 书的文件夹 --template    # 打印账本表和知情表，贴进手记就能自动核对
```

- 读 `追踪/` 或 `tracking/` 里的 `.md`，标题写“第18章”或“Ch.18”即可；只读，不改你的书
- 账本算错判不合格；说漏秘密、手记引用的台词不在正文、哪章没写手记、状态卡过期，都列出来让你确认

</details>

<details>
<summary><b>💰 payouts.py</b>：弹窗自动记账</summary>

```bash
python3 scripts/webnovel.py payouts 书的文件夹
```

认得这样的弹窗，不用手工填表：

```text
[Spent: $20.00. Source: own money.]
[Tier: Low Tide (100x). Pending: $2,000.00.]
[Rebate credited.]
```

- 花销 × 倍率和弹窗金额对不上：判不合格
- 过了 3 章还没到账、待到账金额变了但正文没解释、同一种弹窗有几种写法：列出来让你确认
- 只管系统的钱；房租、吃饭这类花销弹窗里没有，还是记在手记里

</details>

<details>
<summary><b>🔁 revision_impact.py</b>：改稿影响检查</summary>

```bash
python3 scripts/webnovel.py impact 书的文件夹 --chapter 18                    # 自动找最近的备份来比
python3 scripts/webnovel.py impact 书的文件夹 --chapter 18 --old 旧稿.md      # 指定旧稿
python3 scripts/webnovel.py impact 书的文件夹 --old 正文/_旧版/整本备份/       # 整本一起比
```

- 改之前先把旧稿放进 `正文/_旧版/`（也认 `_old/`、`_backup/`、`backups/`），没有旧稿就没法比
- 手记里的 `15:05` 和正文的 `3:05 PM`、`$40` 和 `forty dollars` 会当成同一个
- 列出来的都是“去看一眼”，不是错误；只读，不会替你改

</details>

<details>
<summary><b>📉 reader_data.py</b>：后台数据分析</summary>

```bash
python3 scripts/webnovel.py data 书的文件夹                      # 读 数据/ 里的表
python3 scripts/webnovel.py data 书的文件夹 --since 2026-03-08   # 换封面、改书名前后对比
python3 scripts/webnovel.py data 书的文件夹 --template           # 打印两张空表
```

下面是虚构的数字：

```text
一句话：先看第 7 章：读完它的人只有 78% 点开第 8 章，附近几章一般是 94%，多走了大约 326 人。
```

- 最省事的用法：把后台截图发给 AI，让它抄成表放进 `数据/`；中英文表头都认，没认出的列会告诉你
- 只和自己比：一章和前后几章比，一周和前一周比。Inkstone 没有公开合格线，所以不给“达标 / 不达标”
- 不乱下结论：读者不到 100 人不判断；最新几章读者还没追到，不算；付费墙掉人单独看（在 `book_config.json` 里写 `"paywall": 41`，或加 `--paywall 41`）
- 只告诉你去看哪一章，不告诉你为什么；改之前先读那一章和评论
- “至少 100 次阅读才可靠”参考 [Episode 官方说明](https://pocketgems-support.helpshift.com/hc/en/10-episode-writer-s-portal/faq/182-episode-explained-reader-retention)（另一个连载平台），其余判断规则是经验，不是 Webnovel 官方规则

</details>

<details>
<summary><b>📚 peers.py</b>：和同类书对比</summary>

```bash
python3 scripts/webnovel.py peers 书的文件夹
python3 scripts/webnovel.py peers 书的文件夹 --book-title "英文书名" --per-day 2 --paywall 31
```

自带样本取自 2026-12-23 的 Webnovel 公开页面：60 本男频上榜书的书名和标签、8 本书的目录、7 本书前 3 章的结构数字。**只存数字，不存任何正文。**

| 量了什么 | 同类书的情况 |
| :--- | :--- |
| 前 3 章每章词数 | 850–2,186，中间值 1,329 |
| 从第几章开始收费 | 第 21–93 章，8 本里 7 本在第 21–35 章 |
| 每天更几章 | 1.1–6.8 章，中间值 2.1 章 |
| 书名长度 | 9–70 字符，60 本里 40 本超过 42 字符 |

- 样本小，而且只有上榜的书，所以只能说明“大家这么写”，不能说明“这么写就会火”
- 不含女频：女频书跑 `peers` 会先说明这一点，不拿男频数字下结论；样本超过 120 天会提醒你更新，也可以把自己取的表放进 `对标/同类书/` 替换（取样规则见 [deconstruct.md](references/deconstruct.md)）

</details>

<details>
<summary><b>⚖️ blind_compare.py</b>：新旧稿盲比</summary>

```bash
python3 scripts/webnovel.py compare 旧稿.md 新稿.md --out compare_ch5
# 把 read_1.md 和 read_2.md 分给两位读者或两个新开的 AI 会话，都答完再揭晓
python3 scripts/blind_compare.py reveal compare_ch5 --votes 1=A 2=B
```

两张单子内容相同、顺序相反。只有换了顺序仍选同一稿才算赢；票数少于 6 票只当参考。

</details>

<details>
<summary><b>🎭 voice_check.py</b>：角色声线对比</summary>

```bash
python3 scripts/voice_check.py chapters/
```

按对话标签（"…" Tess said）把台词归到角色，统计句长、缩写、问句、感叹、脏话和口头禅，找出说话听起来一样的角色。

</details>

<details>
<summary><b>📄 format_inkstone.py</b>：一键排版</summary>

```bash
python3 scripts/format_inkstone.py chapters/            # 输出到 chapters/inkstone/*.txt
python3 scripts/format_inkstone.py ch12.md --stdout     # 直接打印
```

去掉 Markdown 标记，统一引号和省略号，段间空一行，系统面板单独成行；发现汉字或 AI 残留会警告。

</details>

<details>
<summary><b>🗓️ schedule.py</b>：日更与存稿</summary>

```bash
python3 scripts/schedule.py chapters/ --published 18 --paywall 40
```

- 存稿还能撑几天：少于 3 天 🔴 高风险，少于 7 天 🟡 中风险
- 哪几天的更新总量低于 1,500 词（MGS 按**天**算，不按章算；日更两章就把两章加起来；全检用的是 `book_config.json` 里的 `"chapters_per_day": 2`）
- 离 4,000 词（初筛）、12,000 词（可申请签约）和付费章还差多少

</details>

<details>
<summary><b>📦 build_exports.py</b>：导出给网页端 AI</summary>

```bash
python3 scripts/build_exports.py
```

- `exports/system-prompt.md`：贴进 ChatGPT / Gemini / DeepSeek / Kimi 的系统提示或自定义指令
- `exports/knowledge-pack.md`：作为知识文件上传

</details>

<details>
<summary><b>🧪 测试</b></summary>

```bash
python3 -m unittest discover tests
```

改了脚本之后跑一遍，确认没有改坏。

</details>

---

<a id="scoring"></a>

## 📊 评分标准

<table>
<tr>
<td width="40%" valign="top">

#### 🤖 AI 味（越低越好）

| 分数 | 判定 | 怎么办 |
| :--- | :--- | :--- |
| ≤ 25 | 🟢 PASS | 没有明显信号（不等于好看） |
| 26–35 | 🟡 EDIT | 看标出的句子，确实别扭再改 |
| > 35 | 🔴 REWRITE | 信号很多，通读一遍再决定 |

</td>
<td width="60%" valign="top">

#### 🎣 读者吸引力（越高越好）

| 维度 | 满分 | 怎么拿满分 |
| :--- | :---: | :--- |
| 开头钩子 | 20 | 前两段出现冲突、对白或具体数字 |
| 章末钩子 | 25 | 没有把场景收死；看不出类型时不扣分，交给人读 |
| 爽点密度 | 20 | 有系统弹窗的章每千词至少 3 个，其他章至少 1 个：奖励、数值上涨、旁人震惊、打脸 |
| 对白占比 | 15 | 男频 10%–70%，女频 25%–60% |
| 手机可读性 | 20 | 段落短，没有文字墙 |

**A** ≥ 85 · **B** ≥ 70 · **C** ≥ 55 · **D** < 55

</td>
</tr>
</table>

> [!IMPORTANT]
> **分数只是线索，不决定能不能发。** 拿一本 19 章的真实连载试过：16 份旧稿和对应定稿比，AI 味分数一半升一半降，分不出改稿前后。脚本只对硬错误判不合格；好不好看，靠自己读、盲比和 Inkstone 后台的真实数据。

> [!NOTE]
> 两个分数都由脚本按规则估算，用来快速发现问题。最终判断看多角度审稿、盲比和真人读者。

---

## 📂 目录结构

<details>
<summary>点击展开</summary>

```text
webnovel-en-translate/
├── SKILL.md                    # 主入口：菜单 + 自动写作 + 手动流程 + 铁律
├── README.md                   # 中文说明
├── README.en.md                # English README
├── .github/workflows/test.yml  # 每次 push 自动跑测试
├── LICENSE                     # MIT
├── scripts/
│   ├── webnovel.py             # 统一总控 CLI
│   ├── auto_write.py           # 自动写审改：步骤、核对、合并、盲比、交稿页
│   ├── auto_packs.py           # 每一步的任务单
│   ├── thrills.py              # 爽点台账
│   ├── submit_pack.py          # 投稿包
│   ├── manuscript_analyze.py   # 黄金三章连续转化漏斗 + 1~N 章追读心电图与子智能体分窗器
│   ├── init_book.py            # 一键开书 / --bind 绑定现有目录
│   ├── import_book.py          # 导入旧书 / 新书的人物和伏笔
│   ├── editor_check.py         # 编辑视角：整本连读，对照拒签理由
│   ├── deai.py                 # 强力去 AI 味：重写一章并复查
│   ├── signed.py               # 签约后：日子、存稿、留人、评论
│   ├── qa_check.py             # 质检 + AI 味评分 + 频道感知吸引力 + MATTR
│   ├── character_cards.py      # 自动发现未建卡角色并生成带原话样本的草稿卡片
│   ├── season.py               # 特殊季节模式：节日表、日期、节日章规则
│   ├── title_check.py          # 英文书名打分 + 章节标题去 AI 腔/防剧透/Title Case
│   ├── story_graph.py          # 伏笔逾期追踪 + 爽点冷却矩阵 + 角色掉线检测
│   ├── bible_check.py          # Story Bible 一致性（支持单文件与 设定/ 目录）
│   ├── align_check.py          # 中英对账（数字 / 术语 / 漏译）
│   ├── continuity.py           # 手记 / 账本 / 谁知道什么
│   ├── payouts.py              # 从系统弹窗自动记账
│   ├── revision_impact.py      # 改稿影响检查
│   ├── reader_data.py          # 后台数据分析
│   ├── peers.py                # 和同类上榜书对比
│   ├── blind_compare.py        # 新旧稿盲比
│   ├── voice_check.py          # 角色声线对比（支持第一人称 --narrator）
│   ├── format_inkstone.py      # 转 Inkstone 纯文本（支持 --keep-italic）
│   ├── schedule.py             # 日更、存稿与签约节点
│   └── build_exports.py        # 导出网页端 AI 用的提示词和知识包
├── tests/
│   ├── sample_chapter.md       # 埋雷样章
│   ├── clean_chapter.md        # 干净对照样章
│   ├── test_qa_check.py        # 质检脚本测试
│   ├── test_tools.py           # 工具箱测试
│   ├── test_v3.py              # 总控 CLI、伏笔、标题等回归测试
│   ├── test_v34.py             # v3.4 误报 / 漏报回归测试
│   ├── test_v35.py             # v3.5 真实连载里发现的问题
│   ├── test_v36.py             # v3.6 自动记账与改稿影响
│   ├── test_v37.py             # v3.7 数据分析
│   ├── test_v38.py             # v3.8 同类书对比、按上榜书校准的规则
│   ├── test_v40_auto.py        # v4.0 自动写作：一章从头到尾、各种意外
│   ├── test_v40_book.py        # v4.0 连写、旧书接入、按编号改、翻译模式
│   ├── test_v40_tools.py       # v4.0 台账、新质检项、投稿包、菜单和文档
│   ├── test_v41.py             # v4.1 答非所问、停下再接、不重号、不覆盖
│   ├── test_v42.py             # v4.2 弯引号、误判、重音字母、女频
│   ├── test_v43_season.py      # v4.3 特殊季节模式
│   ├── test_v44.py             # v4.4 新用户试用发现的问题
│   ├── test_v45_import.py      # v4.5 导入旧书、新书人物和伏笔
│   ├── test_v46_real_book.py   # v4.6 真稿子里碰到的错：性别、同一个人、到账面板
│   ├── test_v46_author.py      # v4.6 关键处问作者、投稿前对照拒签信
│   ├── test_v47_signed.py      # v4.7 签约后
│   ├── test_v46_deai.py        # v4.6 强力去 AI 味
│   ├── test_v46_editor.py      # v4.6 编辑视角
│   └── auto_agents.py          # 测试用的假智能体
└── references/                 # AI 按需读取，不会一次全读
    ├── official-rules.md       # 官方规则一页：门槛、AI、前三章、简介、拒签原因（带链接和日期）
    ├── auto-write.md           # 自动写作怎么跑、要花多少、怎么投稿
    ├── payoff-engine.md        # 爽点引擎：五步、男频女频爽点库、章末钩子、热门书结构
    ├── dialogue.md             # 对话专项
    ├── channels.md             # 男频 / 女频规则包
    ├── female-lead.md          # 女频手册：感情线六步、追妻四级、六种题材、男主套话
    ├── de-ai-rules.md          # 去 AI 味规则：剧情层、句式、情绪写法、评分标尺
    ├── examples.md             # Before / After 对照
    ├── glossary.md             # 术语表与直译避坑
    ├── localization.md         # 去水、游戏化转译、雷区脱敏、美式排版
    ├── opening-templates.md    # 黄金三章、前 6 章钩子、章末清单
    ├── web-serials.md          # 网文高手怎么写：六本翻译网文的前 30 章节拍
    ├── after-contract.md       # 签约以后：上架、特权章节、保底、留人、拉新人
    ├── academies.md            # 各家作者学院教什么：主线一句话、打脸怎么搭、章末切在哪、投别家
    ├── chart-craft.md          # 上榜书实读笔记：开场、系统登场、章末、段评点
    ├── golden-three-benchmarks.md # 黄金三章四种开篇范式与加书架漏斗（标明来源与经验）
    ├── outline-guide.md        # 全书大纲、分卷纲、单章 Beat Sheet
    ├── title-naming-guide.md   # 书名公式、手机截断法则、章节标题命名与 5 大死穴
    ├── deconstruct.md          # 爆款拆书与竞品对标
    ├── cover-guide.md          # 封面规格与生图提示词
    ├── pitch-templates.md      # 申请表、书名、简介、章节名、推流文案
    ├── webnovel-review.md      # 签约标准、四人审稿、风险清单、评论分析、救书表
    ├── manuscript-analysis.md  # 1~N 章子智能体分窗连读诊断与后续 3-5 章高留存推演规程
    └── story-bible.md          # Story Bible 模板与记忆压缩
```

</details>

---

<a id="faq"></a>

## ❓ 常见问题

<details>
<summary><b>干净样章为什么显示 NEEDS WORK？</b></summary>

样章只有约 200 词，低于 1,200 词的单章下限。字数够了就会通过，测试里有专门验证。

</details>

<details>
<summary><b>Webnovel 禁止用 AI 写作吗？</b></summary>

不是全禁，但有底线。官方编辑 2026-09-20 的说法是：查语法、想点子、推剧情可以用 AI；**几乎全由 AI 生成、很少人工修改的书不予签约**（[访谈原文](https://inkstone.webnovel.com/academy/article/969358232751636480)）。“疑似 AI”也是官方列出的拒签原因（[被拒之后](https://inkstone.webnovel.com/academy/article/769937348758011904)）。

（旧版这里写的是“没查到公开条款”，是错的，v4.0 更正。）

所以自动写出来的是**草稿**：投稿前自己从头读一遍，把不像你写的地方改掉，申请表照实填。这个技能去的是读者会嫌弃的写法，不帮人骗过检测。更多见 [official-rules.md](references/official-rules.md)。

</details>

<details>
<summary><b>自动写完能直接投稿吗？</b></summary>

能一路做到投稿包：`auto --until-words 12000 --submit`。正文、简介、申请表都整理成可以直接粘贴的样子。最后几步得你来：读一遍改一遍、登录 Inkstone、过人机验证、点提交。你的 AI 有浏览器的话可以代填，填完停在提交按钮前等你点头。

</details>

<details>
<summary><b>自动写一章要花多少？</b></summary>

前三章约 13 个模型任务，其他章约 11 个，需要第二轮修改再加几个；`--quick` 约 6 个。实测一个审稿或试读智能体约 5.5 万 token，大头是工具自带的说明，和你用什么工具关系很大。前三章和付费前后跑完整流程，其他章可以用 `--quick`。

</details>

<details>
<summary><b>新读者都说好看，是不是就稳了？</b></summary>

不是。AI 读者比真人客气，几乎都会说“会点下一章”。有用的是他指出的具体地方：哪一句看不懂、哪一段走神、接下来想看什么。上线后以后台数据和评论为准。

</details>

<details>
<summary><b>多少字可以申请签约？</b></summary>

官方门槛是满 12,000 词，只写三四章别交；满 4,000 词会先进初筛。申请期间至少每两天更新一次，所以手里有几章存稿再申更稳（这句是经验，没有官方数据）。

</details>

<details>
<summary><b>怎么更新到最新版？</b></summary>

进到装技能的文件夹，运行 `git pull`。你写的书放在别处，不受影响。

</details>

<details>
<summary><b>已经写了一半的旧书能用吗？</b></summary>

能。把文件发给你的 AI，说“帮我整理这本书”就行。它会读完全书，建好人物卡和伏笔表，给你看过、你点头以后再接着写。原稿不动，你写过的设定也不会被覆盖。

20 章左右要开 3–4 个智能体；章数多的会先告诉你要开几个。

</details>

<details>
<summary><b>脚本报的问题一定要改吗？</b></summary>

🔴 硬性错误必须改。其他项是提示，比如代词冲突、AI 名字，确认没问题可以保留。

</details>

---

## 📝 更新记录

| 版本 | 内容 |
| :--- | :--- |
| **v4.7** <sub>2026-12</sub> | **签约以后怎么办**：新增 `signed` 和菜单 `[0]`：上架和保底日历、存稿够不够、能不能加更、哪几天没发满、读者评论整理、作者的话；新增 [after-contract.md](references/after-contract.md) |
| **v4.6** <sub>2026-12</sub> | **拿真实的拒签信改检查**：一本被拒的书在旧检查里开头 100 分，说明单章检查看不出整本书的毛病。新增 `editor` 编辑视角；去 AI 味多查五种用滥的写法（段尾金句、想象比喻、“看了看”、“Not X.” 碎句、用不说话代替反应），自动写作时先提醒、写完再改；可以放一份作者自己的 `样章.md`，正文照作者的语气写；自动写作记住每章的骨架，不再反复写同一种场面，书名里有倍数的会提醒多久没兑现；拿两本真稿子把所有功能跑了一遍，修了认错性别、一个人建几张卡、番外粘进正文、对着两封真拒签信补了三样：写之前先问作者三件事（`--with-me`）、每章写一件只有这个主角才会做的事、投稿清单列出作者亲手改了多少和有没有自己撞自己；再拿第四本被拒的修仙稿补了一批整本书的检查：倍数到顶太早、多久没升级、名字太像、每章靠什么过关；读了六本翻译网文共 105 章和三本英文连载，把前 30 章的节拍写进开书步骤（[web-serials.md](references/web-serials.md)），并按它们放宽两条误报的提醒线；读了 Wattpad、GoodNovel、MegaNovel 的作者教程和 WebNovel 的系统文、男女频文章（[academies.md](references/academies.md)），开新书要先写清系统的限制和三个不同的对手，每章要有一件平时不会发生的事；新增 `deai` 强力去 AI 味和六项从真稿子里量出来的写法检查；把三本真稿子的毛病和最好的写法写进定方案、写正文和开新书的要求，新增三项套话检查（全场安静/炸锅、过了好一会儿、声音很低）和收尾方式检查；看不懂“Ding! 到账”和“拒绝就到账”两种面板，新增好感度和账户余额对账；签约清单写明分数高不代表能签、什么样的信是永久拒绝 |
| **v4.5** <sub>2026-12</sub> | **导入旧书，新书先定人物和伏笔**：新增 `import`，整本 txt / md / docx 自动拆章，智能体分段读完，整理出人物卡、伏笔表、每章概要和评估，每条都核对原文，你点头才写进书里；`--setup` 给新书定人物卡和伏笔；写完一章自动更新人物卡；脚本猜角色时不再把 Captain 这类称呼当成人，性别没把握就写待确认 |
| **v4.4** <sub>2026-12</sub> | **从零试用一遍后修的问题**：写完的章会把设定集里揭开的伏笔标成已回收；中文书名各有各的文件夹；`analyze` 写错范围不再报一堆代码，爽点、对白标准和质检一致，结尾用同一套七种名字；两个菜单编号对上，终端菜单改成中文并加上季节模式；节日认得“xmas”“过年”等叫法，打错会提示；爽点排期不再超过期限；改稿时新加的场景会再核对一次；段落太长会说是哪一段；船名、公司名不再当成漏记的人；已经改掉的句子不再问你 |
| **v4.3** <sub>2026-12</sub> | **特殊季节模式**：新增 `season`，约 40 个节日按日期列表，选一个，下一章就围绕它写（点缀 / 融入主线 / 番外）；方案必须写清故事里是几号、去掉节日会少什么；算出赶不赶得上节日当天发；大节前 14 天提醒一次；写完自动关闭。同时修复：节日名被当成人名、书名里的 Don't 被当成黑帮题材词 |
| **v4.2** <sub>2026-12</sub> | **修漏报和误判，女频加强**：弯引号（’）的稿子不再漏掉大半 AI 句式；`cleared the copy`、`golden finger`、`return cash`、`workdesk` 这类有歧义的词改为提醒，不再判不合格；章末“危险”不再只看一个词；`José` 这类带重音的名字能认了。女频：爽点不再把 Alpha、Luna、mate、contract 当爽点；新增 [female-lead.md](references/female-lead.md)、两种爽点（挽回代价、立规矩）、感情线停滞和原谅太快的提醒、男主套话检查、大纲里的感情线表；`auto` 的写手和审稿人按女频规则写和审；`peers` 不再拿男频样本评女频书 |
| **v4.1** <sub>2026-12</sub> | **把上榜书的写法并进自动写作，修掉五处卡死**：新增 `peers`（和 60 本男频上榜书比开头、节奏、收费章、书名）和 `chart-craft.md`（24 章实读笔记，只有数字和方法，不含正文）；结尾细分成七种，不再逼着章章有危险；`auto` 遇到格式不对的回答会重试而不是崩溃，审完最后一章能接着写，`--stop` 后不带参数就接着写，不覆盖已有的章；爽点台账不再重号；没写字数配置的书按官方建议 1,500–2,000 词写；删掉一个失效链接 |
| **v4.0** <sub>2026-12</sub> | **全自动写审改，写完直接打投稿包**：新增 `auto`（定爽点 → 写 → 四个智能体同时盲审 → 改 → 逐处盲比、没变好退回 → 零参考新读者试读 → 交稿页，可连写、可断点续跑、可回“改 1、3”）、`thrills`（爽点台账）、`submit`（投稿包）；新增官方规则、爽点引擎、对话专项、自动写作四份指南；**更正**：Webnovel 有公开的 AI 规定（旧版写“没查到”）；去掉 100 分评估表和模拟录用决定书，改成对照官方拒签原因的风险清单；情绪规则重写（可以直说，少写身体反应和气味）；新增剧情层检查；新书默认每章 1,500–2,000 词；`SKILL.md` 精简；修正导出纯文本时分场符 `***` 和章内小标题丢失、按卷命名的文件（`vol1_ch12`）认错章号 |
| **v3.7** <sub>2026-12</sub> | **数据分析**：新增 `data`，读后台数据，用大白话说出读者在哪一章走掉（并引出那章结尾）、周对周涨跌、改动前后变化；人太少、章节太新、付费墙都不会误判成写得差 |
| **v3.6** <sub>2026-12</sub> | **改稿不留尾巴，系统的钱自动记**：新增 `impact`（改完旧章，找出手记、细纲、其他章节里还在用的旧金额、时间、人名和台词）和 `payouts`（从弹窗核对花销 × 倍率 = 到账）；`check` 会报倍率算错，下一章任务书自带系统到账情况 |
| **v3.5** <sub>2026-12</sub> | **按真实连载校准**：任务书自动带上连续性手记、主角卡和细纲字数；新增 `continuity`（账本、知情、手记与正文核对）和 `compare`（新旧稿盲比）；分数降为线索，不再决定合格；修正段落间没空行时误判和导出粘连、安静的章末钩子被判“无钩子”、超字数判不合格、术语表允许的 Host 被拦、7 列伏笔表读错列 |
| **v3.4** <sub>2026-12</sub> | **误报 / 漏报大修**：`check` 会列出每条不合格原因，包括翻译对账、代词锁反了、章节重复；新增章内和跨章重复检测，重复文字不再拿高分；翻译任务书自带本章中文原文和中英术语；对账认得 twenty-five、五千、百分之三十、三千五等写法；修正 “Certainly!”“the host”“integral to” 误判、章末钩子过宽、伏笔 “not resolved” 被当成已回收；分清单章 1,200 词下限和 MGS 每日 1,500 词；黄金三章文档标明哪些有来源、哪些是经验 |
| **v3.3** <sub>2026-12</sub> | **交互式功能选择菜单 + 子智能体轻量模型路由**：激活 Skill 未指定任务时自动检测当前书目进度并展示 1–9 号分组功能菜单（回复数字即可点选，一句话明确任务则直达不啰嗦）；`python3 scripts/webnovel.py [目录]` 默认启动终端 1–9 号交互式选择菜单（支持 `--list` 与 `--choice N`）；Map-Reduce 分窗精读子智能体默认路由至轻量低成本模型（`flash` / `flash_lite`），强模型留给主智能体做全局诊断与后续剧情推演 |
| **v3.2** <sub>2026-12</sub> | **榜单实证黄金三章 & 阶段全量连读推演引擎**：新增 `golden-three-benchmarks.md`（拆解 Webnovel Power Ranking / Golden Ticket / 新人潜力榜 / 女频畅销榜四大开篇范式与三次流失悬崖）；新增 `manuscript_analyze.py` 与 `manuscript-analysis.md`（`webnovel.py golden3` 0–100 加书架连续漏斗审计 + `webnovel.py analyze --range 1-N` 全量追读心电图、弃书高危章定位、Map-Reduce 子智能体分窗连读调度与后续 3–5 章高留存剧情推演规程） |
| **v3.1** <sub>2026-12</sub> | 新增角色卡片自动提取与按章注入 `character_cards.py`（`webnovel.py cards [--write]`）：基于对话/称谓/动作实锤过滤品牌与地名，自动合并别名、推断性别代词、摘录原话生成中/英文草稿卡且绝不覆盖手写卡；`webnovel.py context` 支持按本章细纲与邻章动态抽取当章出场角色卡 |
| **v3.0** <sub>2026-12</sub> | **大版本架构升级**：新增统一总控 CLI `webnovel.py`（`init / doctor / check / titles / context / dashboard / contract`，原生兼容中英文双目录结构）；新增书名与章节标题工程 `title_check.py` + `title-naming-guide.md`（0–100 书名打分、42 字符手机截断预览、AI 标题套话/剧透/Title Case 拦截）；新增伏笔债与节奏冷却引擎 `story_graph.py`；新增按章上下文任务书打包与零依赖 SVG 可视化看板 `dashboard.html`；`qa_check.py` 升级统一钩子分类、ML/FL 频道感知爽点、MATTR 词汇丰富度与感官落地；`voice_check.py` 支持第一人称主角与稀疏维度距离；`bible_check.py` 支持 `设定/` 角色卡目录与已故角色复出检测 |
| **v2.3** <sub>2026-12</sub> | 去 AI 味升级为四层模型（词表 → 句式 → 节奏 → 叙事信息密度）和活人感工作流；质检新增镜像句、强行三连、自夸洞察、情绪贴标签、节拍器节奏、连接词开头、夹心破折号 7 项检查；测试增至 47 个 |
| **v2.2** <sub>2026-12</sub> | 新增翻译对账 `align_check.py`、角色声线 `voice_check.py`、一键排版 `format_inkstone.py`、日更存稿 `schedule.py`；`qa_check.py` 新增整卷体检并读取 `book_config.json`；新增读者评论分析流程；测试增至 40 个 |
| **v2.1** <sub>2026-12</sub> | 新增读者吸引力评分和 `bible_check.py`；按 2026 年资料更新 AI 味特征；新增提示词残留、平淡结尾、重复短语、副词密度检查；修复误报；加入 23 个自动测试 |
| **v2.0** | Translate / Original 双模式、ML / FL 双频道、完稿自动审核、100 分 Inkstone 签约评估 |

---

## 📚 参考来源

技能内容综合了以下资料，各参考文档末尾也列有对应来源。

<details>
<summary><b>🧭 v4.0：官方规则、自动审稿、爽点</b></summary>

- WebNovel 作家学院（链接和日期都在 [official-rules.md](references/official-rules.md)）
- [StoryScope（arXiv 2604.03136）](https://arxiv.org/abs/2604.03136)：约 6 万篇短篇的对比，差别主要在故事怎么走，不在用词
- [LLM Review（arXiv 2601.08003）](https://arxiv.org/abs/2601.08003)：审稿人互相看不到，结果更好
- [AI 评委偏爱 AI 故事（arXiv 2608.23705）](https://arxiv.org/abs/2608.23705)：所以不看总分，看具体引用
- [修改几轮就够（arXiv 2605.29625）](https://arxiv.org/abs/2605.29625)
- 看过做法、没有复制代码：[autonovel](https://github.com/NousResearch/autonovel)、[InkOS](https://github.com/Narcooo/inkos)、[webnovel-writer](https://github.com/lingfengQAQ/webnovel-writer)、[chinese-novelist-skill](https://github.com/PenglongHuang/chinese-novelist-skill)、[Claude-Book](https://github.com/ThomasHoussin/Claude-Book)、[oh-story](https://github.com/zenstory-ai/oh-story)

</details>

<details>
<summary><b>🤖 去 AI 味</b></summary>

- humanize-writing、Maisa Korhonen、LearnAIMindset、blader/humanizer、vibe-studio/humanizer、Biegao 两步翻译法
- [tropes.fyi：AI 写作套路清单](https://gist.github.com/ossa-ma/f3baa9d25154c33095e22272c631f5a1)
- [Current AI Tells（含小说专章）](https://ehprybylski.substack.com/p/current-ai-tells)
- [Graphite 研究：AI 写作特征的变化](https://www.newsbytesapp.com/news/science/study-reveals-ai-tells-in-writing-like-overusing-certain-words/story)
- [Reuters Institute：AI 文字与人类写作的差异](https://reutersinstitute.politics.ox.ac.uk/news/how-ai-generated-prose-diverges-human-writing-and-why-it-matters)

</details>

<details>
<summary><b>🌐 翻译与本土化</b></summary>

- [DITING：网文翻译评测框架（arXiv 2510.09116）](https://arxiv.org/abs/2510.09116)：成语、一词多义、术语、时态、零代词、文化安全 6 维
- [WMT 2024 成语翻译任务（ACL Anthology）](https://aclanthology.org/2024.wmt-1.95.pdf)
- [BWB 中英网文平行语料（arXiv 2210.14667）](https://arxiv.org/abs/2210.14667)
- [篇章级机器翻译评测（arXiv 2305.11142）](https://arxiv.org/abs/2305.11142)

</details>

<details>
<summary><b>📖 术语</b></summary>

- TeaNovel、NovelVerba、Wuxiaworld、NovelSail（MIT）
- Wuxiaworld 作品术语表示例：[First Immortal of the Sword](https://www.wuxiaworld.com/page/first-immortal-of-the-sword/glossary)、[Talisman Emperor](https://www.wuxiaworld.com/page/talisman-emperor/glossary)
- [Writer's Digest：修仙小说解析](https://www.writersdigest.com/cultivation-novels-explained)
- [World Anvil：LitRPG 写法](https://www.worldanvil.com/academy/what-is-litrpg-and-how-to-write-it)
- [Wikipedia：Progression fantasy](https://en.wikipedia.org/wiki/Progression_fantasy)、[LitRPG](https://en.wikipedia.org/wiki/LitRPG)、[Xianxia](https://en.wikipedia.org/wiki/Xianxia)

</details>

<details>
<summary><b>🎣 开篇与章末钩子</b></summary>

- Novelinery、ZenStory、ReadNovaX、MaLiangWriter、PlotWrite
- [The Write Practice：钩子是两半](https://thewritepractice.com/cliffhanger-meaning/)
- [MasterClass：Dan Brown / R.L. Stine 的钩子技巧](https://masterclass.com/articles/tips-for-writing-enthralling-cliffhangers)
- [Indie Author Magazine：连载小说的节奏](https://indieauthormagazine.com/the-intentional-craft-of-successful-serialized-fiction)
- [World Anvil：如何写连载小说](https://academy.worldanvil.com/blog/how-to-write-serial-fiction)

</details>

<details>
<summary><b>🔍 审稿与设定库</b></summary>

- 审稿：Chinese-WebNovel-Master、rhythm-review、novel-review、Story Rater、Pruitt、LITERYS
- 设定库：Knacco、Seabell、GeekArt、novel-assistant、novel-master

</details>

<details>
<summary><b>📈 签约、合同与行业动态</b></summary>

- Webnovel Inkstone Academy
- [Webnovel 社区作者指南](https://docs.google.com/document/u/0/d/1F2lsxutI4g2LQucUS0-WGtCDtm_5Uxl_TiEhxMPZeDI/mobilebasic)（非官方）
- [Writer Beware：Webnovel 合同分析](https://writerbeware.blog/2023/01/20/bad-contract-alert-webnovel/)
- [Rest of World：中国平台整治 AI 网文（2026）](https://restofworld.org/2026/china-ai-web-novels/)

</details>

---

<div align="center">

**[MIT License](LICENSE)** · 如果这个技能帮到了你，欢迎点个 ⭐

</div>
