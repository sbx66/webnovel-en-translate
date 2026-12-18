# webnovel-en-translate

> 面向 Webnovel / Inkstone 的英文网文 Agent Skill：**中文网文出海翻译** + **英文原创直写**，男频 / 女频双频道。
> 覆盖开书、写作、去 AI 味、防吃书、签约评估、包装和后台数据救书的全流程。

![version](https://img.shields.io/badge/version-2.1-blue) ![python](https://img.shields.io/badge/python-3.8%2B-green) ![deps](https://img.shields.io/badge/dependencies-none-brightgreen) ![license](https://img.shields.io/badge/license-MIT-lightgrey)

- **适合谁**：想把中文网文翻译到 Webnovel 的作者，或直接用英文写网文的作者
- **不适合**：纯中文网文的去 AI 味（请用中文写作类技能）
- **支持的 AI**：Gemini CLI、Claude Code 等支持 Skill 的 Agent；ChatGPT / Gemini / DeepSeek / Kimi 网页端可以用导出包

---

## 目录

- [快速开始](#快速开始)
- [能做什么](#能做什么)
- [每章的标准流程](#每章的标准流程)
- [对话示例](#对话示例)
- [脚本](#脚本)
- [评分标准](#评分标准)
- [目录结构](#目录结构)
- [常见问题](#常见问题)
- [更新记录](#更新记录)
- [参考来源](#参考来源)

---

## 快速开始

**1. 安装**（任选一个，放进你的 Agent 的 skills 目录）

```bash
# Gemini CLI
git clone https://github.com/sbx66/webnovel-en-translate.git ~/.gemini/config/skills/webnovel-en-translate
```

```bash
# Claude Code
git clone https://github.com/sbx66/webnovel-en-translate.git ~/.claude/skills/webnovel-en-translate
```

**2. 开一本书**

```bash
cd ~/.gemini/config/skills/webnovel-en-translate
python3 scripts/init_book.py "My System Novel" --mode original --channel ml --dir ~/Desktop
```

会生成 `story-bible.md`、`outline.md`、`pitch-pack.md`、`glossary.json` 和 `chapters/` 目录。

**3. 在对话里说**

> 用 webnovel-en-translate 写第 1 章，男频都市系统，先给 Beat Sheet

**4. 写完自检**

```bash
python3 scripts/qa_check.py ~/Desktop/my-system-novel/chapters/
```

脚本只用 Python 标准库，**不需要安装任何依赖**。

---

## 能做什么

| 模块 | 内容 |
| :--- | :--- |
| 双模式 | `Translate`：去水脱敏 → 两步按意翻译 → 去 AI 味与代词核对<br>`Original`：Beat Sheet → 用英语思维直写 1,200–1,800 词 |
| 双频道 | `ML` 男频 / `FL` 女频，各有题材、爽点、文风和雷区规则 |
| 档位 | 质量 `Quick / Normal / Refined`；去 AI 味 `detect / edit / rewrite` |
| 完稿闭环 | 每章输出：正文 → 章节总结与 Story Bible Delta → 6 视角审核，给出 GO / 改 / 重写 |
| 签约评估 | 写到第 3 章、4,000 词、20,000 词时，自动追加 100 分 Inkstone 签约评估和模拟决定书 |
| 防吃书 | Story Bible：代词锁、文风指纹、账本、伏笔，每 10 章做一次记忆压缩 |
| 自动质检 | AI 味评分、读者吸引力评分、Story Bible 一致性检查 |
| 包装运营 | 拆书、封面、书名、简介、申请表、章节名、推流文案、一星差评预演、后台数据救书 |

---

## 每章的标准流程

```text
读 Story Bible ──► 写 / 译正文 ──► qa_check.py ──► bible_check.py ──► 回写 Delta ──► 发布
                                   │                │
                                   ├ AI 味 ≤ 25      ├ 新角色补进 GENDER LOCK
                                   └ 吸引力 ≥ 70     └ 代词冲突逐条核对
```

- 前 3 章和付费卡点章用 `Refined` 档，吸引力要达到 **85 分（A 级）**。
- 每满 10 章，让 AI 做一次记忆压缩，避免 Story Bible 越写越长。

---

## 对话示例

| 你想做的事 | 可以这样说 |
| :--- | :--- |
| 开新书 | 「用 webnovel-en-translate 开一本男频都市系统新书」 |
| 翻译 | 「翻译第 12 章，女频，Refined 档」 |
| 英文直写 | 「用英文直写下一章，先给 Beat Sheet」 |
| 只检查 AI 味 | 「这章去 AI 味，只打分不改（detect）」 |
| 签约评估 | 「按 100 分签约评估审一下前 3 章」 |
| 写包装 | 「帮我写 Inkstone 申请表 / 简介 / 书名」 |
| 救数据 | 「曝光高点击低怎么救」 |

---

## 脚本

所有脚本都在技能目录下运行。

### `init_book.py`：一键开书

```bash
python3 scripts/init_book.py "Book Title" --mode original --channel ml
python3 scripts/init_book.py "Book Title" --mode translate --channel fl --dir ~/Desktop
```

目标文件夹已存在且不为空时会拒绝执行，不会覆盖你的稿子。

### `qa_check.py`：质检打分

```bash
python3 scripts/qa_check.py chapter.md                          # 单章
python3 scripts/qa_check.py chapters/                           # 整个目录，并显示累计字数和签约节点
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

<details>
<summary>全部检查项（点击展开）</summary>

| 类别 | 检查项 |
| :--- | :--- |
| 硬性错误（直接不合格） | 汉字 / 全角残留、直译雷区（integral、copy dungeon 等）、AI 提示词残留（"Certainly! Here is the next chapter"） |
| AI 句式 | not just…but、wasn't…it was、not because…but because、Not X. Not Y. Just Z.、自问自答（The worst part? He knew.）、句尾 -ing 从句 |
| AI 用词 | delve、tapestry、quietly、jaw worked 等高频词；Elara、Lyra、Voss 等 AI 爱用的名字 |
| 节奏 | 句长标准差、假爽短句、破折号密度、重复四词短语、-ly 副词密度 |
| 排版 | 文字墙、冒号引对话、引号外标点、连续 3 段无标签对话 |
| 一致性 | 短段落 he/she 混用、术语表大小写与禁用词 |
| 读者吸引力 | 开头钩子、章末钩子、平淡结尾、爽点密度、对白占比、手机可读性 |

</details>

### `bible_check.py`：Story Bible 一致性

```bash
python3 scripts/bible_check.py story-bible.md chapters/
```

- 正文里出现 3 次以上、但 Story Bible 没记的名字
- 和 GENDER LOCK 锁定性别不一致的代词（初筛，需要人工确认）
- Story Bible 里有、但这几章没出场的角色

### `build_exports.py`：导出给网页端 AI

```bash
python3 scripts/build_exports.py
```

生成两个文件：
- `exports/system-prompt.md`：贴进 ChatGPT / Gemini / DeepSeek / Kimi 的系统提示或自定义指令
- `exports/knowledge-pack.md`：作为知识文件上传

### 测试

```bash
python3 -m unittest discover tests
```

改了脚本之后跑一遍，确认没有改坏。

---

## 评分标准

**AI 味（0–100，越低越好）**

| 分数 | 判定 | 怎么办 |
| :--- | :--- | :--- |
| ≤ 25 | PASS | 可以发 |
| 26–35 | EDIT | 局部精修 |
| > 35 | REWRITE | 整章重构，事实不变 |

**读者吸引力（0–100，越高越好）**

| 维度 | 满分 | 怎么拿满分 |
| :--- | :--- | :--- |
| 开头钩子 | 20 | 前两段出现冲突、对白或具体数字 |
| 章末钩子 | 25 | 结尾落在威胁、揭秘、反问或系统提示上 |
| 爽点密度 | 20 | 每千词至少 3 个：奖励、数值上涨、旁人震惊、打脸 |
| 对白占比 | 15 | 对白占 25%–60% |
| 手机可读性 | 20 | 段落短，没有文字墙 |

A ≥ 85（前 3 章和付费卡点章的要求）、B ≥ 70（日常连载合格线）、C ≥ 55、D < 55。

> 两个分数都由脚本按规则估算，用来快速发现问题。最终判断以 6 视角审核为准。

---

## 目录结构

```text
webnovel-en-translate/
├── SKILL.md                    # 主入口：双模式 + 双频道 + 完稿闭环
├── README.md
├── LICENSE                     # MIT
├── scripts/
│   ├── init_book.py            # 一键开书
│   ├── qa_check.py             # 质检 + AI 味评分 + 读者吸引力评分
│   ├── bible_check.py          # Story Bible 一致性
│   └── build_exports.py        # 导出网页端 AI 用的提示词和知识包
├── tests/
│   ├── sample_chapter.md       # 埋雷样章
│   ├── clean_chapter.md        # 干净对照样章
│   └── test_qa_check.py        # 自动回归测试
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
    ├── webnovel-review.md      # 签约标准、审核、100 分评估、救书表
    └── story-bible.md          # Story Bible 模板与记忆压缩
```

---

## 常见问题

**Q：干净样章为什么显示 NEEDS WORK？**
样章只有约 200 词，低于 1,200 词的单章下限。字数够了就会通过，测试里有专门验证。

**Q：Webnovel 禁止用 AI 写作吗？**
截至 2026 年 12 月，没查到 Webnovel / Inkstone 针对作者 AI 写作的公开条款，以 Inkstone 后台公告为准。真正的风险是读者在评论区说"AI 味"，所以每章都要过质检。详见 [webnovel-review.md](references/webnovel-review.md)。

**Q：多少字可以申请签约？**
满 12,000 词即可在 Inkstone 申请，建议攒到 20,000–30,000 词再申，过签率更高。

**Q：脚本报的问题一定要改吗？**
硬性错误必须改。其他项是提示，比如代词冲突、AI 名字，确认没问题可以保留。

---

## 更新记录

- **v2.1（2026-12）**：新增读者吸引力评分和 `bible_check.py`；按 2026 年资料更新 AI 味特征；新增提示词残留、平淡结尾、重复短语、副词密度检查；修复误报；加入 23 个自动测试
- **v2.0**：Translate / Original 双模式、ML / FL 双频道、完稿自动审核、100 分 Inkstone 签约评估

---

## 参考来源

技能内容综合了以下资料。各参考文档末尾也列有对应来源。

**去 AI 味**
- humanize-writing、Maisa Korhonen、LearnAIMindset、blader/humanizer、vibe-studio/humanizer、Biegao 两步翻译法
- [tropes.fyi：AI 写作套路清单](https://gist.github.com/ossa-ma/f3baa9d25154c33095e22272c631f5a1)
- [Current AI Tells（含小说专章）](https://ehprybylski.substack.com/p/current-ai-tells)
- [Graphite 研究：AI 写作特征的变化](https://www.newsbytesapp.com/news/science/study-reveals-ai-tells-in-writing-like-overusing-certain-words/story)
- [Reuters Institute：AI 文字与人类写作的差异](https://reutersinstitute.politics.ox.ac.uk/news/how-ai-generated-prose-diverges-human-writing-and-why-it-matters)

**翻译与本土化**
- [DITING：网文翻译评测框架（arXiv 2510.09116）](https://arxiv.org/abs/2510.09116)：成语、一词多义、术语、时态、零代词、文化安全 6 维
- [WMT 2024 成语翻译任务（ACL Anthology）](https://aclanthology.org/2024.wmt-1.95.pdf)
- [BWB 中英网文平行语料（arXiv 2210.14667）](https://arxiv.org/abs/2210.14667)
- [篇章级机器翻译评测（arXiv 2305.11142）](https://arxiv.org/abs/2305.11142)

**术语**
- TeaNovel、NovelVerba、Wuxiaworld、NovelSail（MIT）
- Wuxiaworld 作品术语表示例：[First Immortal of the Sword](https://www.wuxiaworld.com/page/first-immortal-of-the-sword/glossary)、[Talisman Emperor](https://www.wuxiaworld.com/page/talisman-emperor/glossary)
- [Writer's Digest：修仙小说解析](https://www.writersdigest.com/cultivation-novels-explained)
- [World Anvil：LitRPG 写法](https://www.worldanvil.com/academy/what-is-litrpg-and-how-to-write-it)
- [Wikipedia：Progression fantasy](https://en.wikipedia.org/wiki/Progression_fantasy)、[LitRPG](https://en.wikipedia.org/wiki/LitRPG)、[Xianxia](https://en.wikipedia.org/wiki/Xianxia)

**开篇与章末钩子**
- Novelinery、ZenStory、ReadNovaX、MaLiangWriter、PlotWrite
- [The Write Practice：钩子是两半](https://thewritepractice.com/cliffhanger-meaning/)
- [Wattpad Creators：冲突与钩子强度](https://creators.wattpad.com/writing-resources/conflict-storycoaster-and-cliffhangers)
- [MasterClass：Dan Brown / R.L. Stine 的钩子技巧](https://masterclass.com/articles/tips-for-writing-enthralling-cliffhangers)
- [Indie Author Magazine：连载小说的节奏](https://indieauthormagazine.com/the-intentional-craft-of-successful-serialized-fiction)
- [World Anvil：如何写连载小说](https://academy.worldanvil.com/blog/how-to-write-serial-fiction)

**审稿与设定库**
- 审稿：Chinese-WebNovel-Master、rhythm-review、novel-review、Story Rater、Pruitt、LITERYS
- 设定库：Knacco、Seabell、GeekArt、novel-assistant、novel-master

**签约、合同与行业动态**
- Webnovel Inkstone Academy
- [Webnovel 社区作者指南](https://docs.google.com/document/u/0/d/1F2lsxutI4g2LQucUS0-WGtCDtm_5Uxl_TiEhxMPZeDI/mobilebasic)（非官方）
- [Writer Beware：Webnovel 合同分析](https://writerbeware.blog/2023/01/20/bad-contract-alert-webnovel/)
- [Rest of World：中国平台整治 AI 网文（2026）](https://restofworld.org/2026/china-ai-web-novels/)

## License

[MIT](LICENSE)
