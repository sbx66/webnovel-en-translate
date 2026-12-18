<div align="center">

# 📖 webnovel-en-translate

**面向 Webnovel / Inkstone 的英文网文 Agent Skill**

中文网文出海翻译 · 英文原创直写 · 男频 / 女频双频道

从开书、写作、去 AI 味、防吃书，到签约评估、包装运营，一条龙搞定

<br>

![version](https://img.shields.io/badge/version-2.3-4F46E5?style=for-the-badge)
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

**② 开一本书**

```bash
cd ~/.gemini/config/skills/webnovel-en-translate
python3 scripts/init_book.py "My System Novel" --mode original --channel ml --dir ~/Desktop
```

自动生成 `story-bible.md`、`outline.md`、`pitch-pack.md`、`glossary.json`、`book_config.json` 和 `chapters/` 目录。

**③ 在对话里说**

> 💬 用 webnovel-en-translate 写第 1 章，男频都市系统，先给 Beat Sheet

**④ 写完自检**

```bash
python3 scripts/qa_check.py ~/Desktop/my-system-novel/chapters/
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
- **双模式**：`Translate` 去水脱敏 → 两步按意翻译 → 去 AI 味与代词核对；`Original` Beat Sheet → 英语思维直写 1,200–1,800 词
- **双频道**：`ML` 男频 / `FL` 女频，各有题材、爽点、文风和雷区
- **档位**：质量 `Quick / Normal / Refined`；去 AI 味 `detect / edit / rewrite`

</td>
<td width="50%" valign="top">

#### 🔍 质检
- **AI 味评分** + **读者吸引力评分**，各 0–100
- **整卷体检**：分数趋势、字数波动、钩子重复
- **翻译对账**：数字、术语、漏译
- **一致性**：Story Bible 漏记角色、代词冲突、角色声线雷同

</td>
</tr>
<tr>
<td width="50%" valign="top">

#### 📚 防吃书
- **Story Bible**：代词锁、文风指纹、账本、伏笔
- 每章回写 Delta，每 10 章记忆压缩
- **完稿闭环**：正文 → 章节总结 → 6 视角审核 → GO / 改 / 重写

</td>
<td width="50%" valign="top">

#### 📈 签约与运营
- 第 3 章、4,000 词、20,000 词节点自动做 **100 分 Inkstone 签约评估**
- 一键转 Inkstone 纯文本，存稿与断更预警
- 拆书、封面、书名、简介、申请表、推流文案、读者评论分析、后台数据救书

</td>
</tr>
</table>

---

<a id="flow"></a>

## 🔄 每章标准流程

```mermaid
flowchart LR
    A[📖 读 Story Bible] --> B[✍️ 写 / 译正文]
    B --> C{翻译模式?}
    C -- 是 --> D[🔢 align_check<br>数字术语对账]
    C -- 否 --> E
    D --> E[🔍 qa_check<br>AI 味 ≤ 25<br>吸引力 ≥ 70]
    E --> F[🧩 bible_check<br>新角色 / 代词]
    F --> G[📝 回写 Delta]
    G --> H[📄 format_inkstone]
    H --> I[🚀 发布]
```

| 频率 | 要做的事 |
| :--- | :--- |
| 🗓️ 每天发布前 | 跑 `schedule.py`，存稿保持 **7 天以上** |
| 🔟 每 10 章 | 整卷 `qa_check.py chapters/` + `voice_check.py`；让 AI 做一次记忆压缩 |
| ⭐ 前 3 章 / 付费卡点章 | 用 `Refined` 档，吸引力要到 **85 分（A 级）** |

---

## 💬 对话示例

| 你想做的事 | 可以这样说 |
| :--- | :--- |
| 🆕 开新书 | 「用 webnovel-en-translate 开一本男频都市系统新书」 |
| 🌐 翻译 | 「翻译第 12 章，女频，Refined 档」 |
| ✍️ 英文直写 | 「用英文直写下一章，先给 Beat Sheet」 |
| 🤖 只查 AI 味 | 「这章去 AI 味，只打分不改（detect）」 |
| 📝 签约评估 | 「按 100 分签约评估审一下前 3 章」 |
| 🎨 写包装 | 「帮我写 Inkstone 申请表 / 简介 / 书名」 |
| 💭 分析评论 | 「这是第 10–15 章的评论，帮我分析该改什么」 |
| 🩺 救数据 | 「曝光高点击低怎么救」 |

---

<a id="tools"></a>

## 🛠️ 脚本工具箱

所有脚本都在技能目录下运行，点击展开查看用法。

| 脚本 | 用途 | 什么时候用 |
| :--- | :--- | :--- |
| `init_book.py` | 一键开书 | 开新书时 |
| `qa_check.py` | 质检 + 双评分 + 整卷体检 | 每章写完 |
| `align_check.py` | 中英对账 | 翻译模式每章 |
| `bible_check.py` | Story Bible 一致性 | 每章回写 Delta 前 |
| `voice_check.py` | 角色声线对比 | 每 10 章 |
| `format_inkstone.py` | 转 Inkstone 纯文本 | 发布前 |
| `schedule.py` | 日更、存稿、签约节点 | 每天 |
| `build_exports.py` | 导出给网页端 AI | 用 ChatGPT 等网页版时 |

<details>
<summary><b>📁 init_book.py</b>：一键开书</summary>

```bash
python3 scripts/init_book.py "Book Title" --mode original --channel ml
python3 scripts/init_book.py "Book Title" --mode translate --channel fl --dir ~/Desktop
```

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
Words: 196 [SHORT]  |  AI score: 0/100 [PASS]  |  Dashes/1k: 0.0
Sentences: 19  mean 10.3  stdev 5.23 (<4.5 = too uniform)
Dialogue ratio: 18%  |  -ly adverbs/1k: 0.0
Reader appeal: 93/100 [A]  opening 20  ending 25  payoff 20  dialogue 8  mobile 20
    * Dialogue: 18% of words; 25-60% keeps mobile readers scrolling
RESULT: NEEDS WORK
```

全部检查项：

| 类别 | 检查项 |
| :--- | :--- |
| 🔴 硬性错误（直接不合格） | 汉字 / 全角残留、直译雷区（integral、copy dungeon 等）、AI 提示词残留（"Certainly! Here is the next chapter"） |
| 🤖 AI 句式 | not just…but、wasn't…it was、not because…but because、Not X. Not Y. Just Z.、自问自答（The worst part? He knew.）、镜像对称句、强行三连、自夸洞察（That's the real unlock）、句尾 -ing 从句 |
| 👁️ 视角与信息密度 | 情绪贴标签（a mix of anger and…、a flicker of doubt）、Then / Meanwhile 等连接词开头过密 |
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
<summary><b>🎭 voice_check.py</b>：角色声线对比</summary>

```bash
python3 scripts/voice_check.py chapters/
```

按对话标签（"…" Ivy said）把台词归到角色，统计句长、缩写、问句、感叹、脏话和口头禅，找出说话听起来一样的角色。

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
- 低于每日 1,500 词（MGS 要求）的章节
- 离 4,000 / 12,000 / 20,000 词节点和付费章还差多少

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
| ≤ 25 | 🟢 PASS | 可以发 |
| 26–35 | 🟡 EDIT | 局部精修 |
| > 35 | 🔴 REWRITE | 整章重构，事实不变 |

</td>
<td width="60%" valign="top">

#### 🎣 读者吸引力（越高越好）

| 维度 | 满分 | 怎么拿满分 |
| :--- | :---: | :--- |
| 开头钩子 | 20 | 前两段出现冲突、对白或具体数字 |
| 章末钩子 | 25 | 结尾落在威胁、揭秘、反问或系统提示上 |
| 爽点密度 | 20 | 每千词至少 3 个：奖励、数值上涨、旁人震惊、打脸 |
| 对白占比 | 15 | 对白占 25%–60% |
| 手机可读性 | 20 | 段落短，没有文字墙 |

**A** ≥ 85（前 3 章 / 付费卡点章）· **B** ≥ 70（日常合格线）· **C** ≥ 55 · **D** < 55

</td>
</tr>
</table>

> [!NOTE]
> 两个分数都由脚本按规则估算，用来快速发现问题。最终判断以 6 视角审核为准。

---

## 📂 目录结构

<details>
<summary>点击展开</summary>

```text
webnovel-en-translate/
├── SKILL.md                    # 主入口：双模式 + 双频道 + 完稿闭环
├── README.md                   # 中文说明
├── README.en.md                # English README
├── .github/workflows/test.yml  # 每次 push 自动跑测试
├── LICENSE                     # MIT
├── scripts/
│   ├── init_book.py            # 一键开书
│   ├── qa_check.py             # 质检 + AI 味评分 + 读者吸引力评分
│   ├── bible_check.py          # Story Bible 一致性
│   ├── align_check.py          # 中英对账（数字 / 术语 / 漏译）
│   ├── voice_check.py          # 角色声线对比
│   ├── format_inkstone.py      # 转 Inkstone 纯文本
│   ├── schedule.py             # 日更、存稿与签约节点
│   └── build_exports.py        # 导出网页端 AI 用的提示词和知识包
├── tests/
│   ├── sample_chapter.md       # 埋雷样章
│   ├── clean_chapter.md        # 干净对照样章
│   ├── test_qa_check.py        # 质检脚本测试
│   └── test_tools.py           # 其他脚本测试
└── references/                 # AI 按需读取，不会一次全读
    ├── channels.md             # 男频 / 女频规则包
    ├── de-ai-rules.md          # 去 AI 味规则（含 2026 新特征）、评分标尺
    ├── examples.md             # Before / After 对照
    ├── glossary.md             # 术语表与直译避坑
    ├── localization.md         # 去水、游戏化转译、雷区脱敏、美式排版
    ├── opening-templates.md    # 黄金三章、前 6 章钩子、章末清单
    ├── outline-guide.md        # 全书大纲、分卷纲、单章 Beat Sheet
    ├── deconstruct.md          # 爆款拆书与竞品对标
    ├── cover-guide.md          # 封面规格与生图提示词
    ├── pitch-templates.md      # 申请表、书名、简介、章节名、推流文案
    ├── webnovel-review.md      # 签约标准、审核、100 分评估、评论分析、救书表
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

截至 2026 年 12 月，没查到 Webnovel / Inkstone 针对作者 AI 写作的公开条款，以 Inkstone 后台公告为准。真正的风险是读者在评论区说"AI 味"，所以每章都要过质检。详见 [webnovel-review.md](references/webnovel-review.md)。

</details>

<details>
<summary><b>多少字可以申请签约？</b></summary>

满 12,000 词即可在 Inkstone 申请，建议攒到 20,000–30,000 词再申，过签率更高。

</details>

<details>
<summary><b>脚本报的问题一定要改吗？</b></summary>

🔴 硬性错误必须改。其他项是提示，比如代词冲突、AI 名字，确认没问题可以保留。

</details>

---

## 📝 更新记录

| 版本 | 内容 |
| :--- | :--- |
| **v2.3** <sub>2026-12</sub> | 去 AI 味升级为四层模型（词表 → 句式 → 节奏 → 叙事信息密度）和活人感工作流；质检新增镜像句、强行三连、自夸洞察、情绪贴标签、节拍器节奏、连接词开头、夹心破折号 7 项检查；测试增至 47 个 |
| **v2.2** <sub>2026-12</sub> | 新增翻译对账 `align_check.py`、角色声线 `voice_check.py`、一键排版 `format_inkstone.py`、日更存稿 `schedule.py`；`qa_check.py` 新增整卷体检并读取 `book_config.json`；新增读者评论分析流程；测试增至 40 个 |
| **v2.1** <sub>2026-12</sub> | 新增读者吸引力评分和 `bible_check.py`；按 2026 年资料更新 AI 味特征；新增提示词残留、平淡结尾、重复短语、副词密度检查；修复误报；加入 23 个自动测试 |
| **v2.0** | Translate / Original 双模式、ML / FL 双频道、完稿自动审核、100 分 Inkstone 签约评估 |

---

## 📚 参考来源

技能内容综合了以下资料，各参考文档末尾也列有对应来源。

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
- [Wattpad Creators：冲突与钩子强度](https://creators.wattpad.com/writing-resources/conflict-storycoaster-and-cliffhangers)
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
