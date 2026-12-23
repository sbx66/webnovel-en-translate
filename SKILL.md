---
name: webnovel-en-translate
description: >-
  Webnovel 英文网文出海与原创全流程技能 v3.7（仅限英文/出海网文，不用于纯中文去AI味）：
  激活后支持交互式功能菜单点选（1-9 号全流程功能）或一句话直达；涵盖中文网文出海英译（Translate）+
  英文原创直写（Original）、男频 ML / 女频 FL 双频道、黄金三章开篇结构检查、
  1~N 章子智能体分窗连读诊断与后续吸睛剧情推演、英文去 AI 味（detect/edit/rewrite）、
  书名与章节标题打分、角色卡自动提取、Story Bible 防吃书与伏笔追踪、可视化看板及 100 分 Inkstone 签约评估。
  用户说"webnovel-en-translate""打开英文网文工具箱""翻译成英文""用英文写下一章""开一本 Webnovel 新书"
  "审一下黄金三章""分析前14章/接下来怎么写""英文去AI味""审一下 Webnovel 能不能签约""起英文书名""数据分析/哪一章掉读者/为什么没人看"时使用。
---

# Webnovel EN v3.7：交互式功能菜单 × 译/写双模式 × 男女双频道

## 零、激活入口路由：菜单点选 vs 一句话直达（必看）

每次本 Skill 被激活时，先判断用户有没有说清具体任务：

- **情况 A（一句话直达）**：用户已经明确说了具体动作（例如「翻译第 6 章」「分析 1–14 章接下来怎么写」「帮我起 5 个书名」），**直接跳到对应模块执行，不要弹菜单挡路**。
- **情况 B（交互式功能选择菜单）**：用户只是激活了本 Skill（例如输入 `/webnovel-en-translate`、「用 webnovel-en-translate」「打开网文工具箱」「有哪些功能」「下一步干嘛」）或意图不明确时：
  1. 先快速扫一眼当前工作目录：如果已经有小说项目（如存在 `chapters/`、`正文/` 或 `book_config.json`），在菜单顶部附一行**当前项目状态**（书名、已写章数、累计词数、距离 4k/12k/20k 节点进度）。
  2. 直接向用户展示下方 **1–9 号功能选择菜单**（若宿主环境提供 `ask_question` 选择控件可同步唤起，同时支持用户直接回复**数字 `1`–`9`** 或大白话）：

```text
📖 Webnovel 英文网文工作台 v3.7 —— 请回复数字 [1-9] 选择你要做的事：

【立项与日常创作】
  [1] 🆕 开新书 / 拆爆款立项      （定男/女频 → 拆同榜爆款 → 定高分书名/简介/大纲 → 一键建目录）
  [2] ✍️ 写下一章 / 翻译中文稿    （自动打包上下文任务书 → Beat Sheet → 正文 → 完稿审核闭环）

【追读诊断与剧情推演】
  [3] ⭐ 黄金三章开篇检查         （前三章抓力、钩子接力、收藏点清单；经验规则，不是平台数据）
  [4] 📚 1~N 章整本连读 & 后续推演（追读心电图 + 并行子智能体精读 + 接下来 3-5 章怎么写最吸睛）

【精修与设定防吃书】
  [5] 🧹 英文去 AI 味精修         （可选：detect 只打分定位 / edit 局部精修 / rewrite 整章重构）
  [6] 🏷️ 英文书名 & 章节标题起名  （0-100 打分 + 42 字符手机截断预览 + 防剧透/去 AI 标题套话）
  [7] 🗂️ 自动提取角色卡 & 防吃书  （自动建配角草稿卡 + 代词锁核查 + 伏笔逾期/连续平淡章检查）

【签约冲榜与发布运营】
  [8] 📝 Inkstone 签约评估 & 包装 （100 分模拟编辑决定书 + 简介 Synopsis + 签约申请表 + 封面提示词）
  [9] 📊 数据分析 / 看板 / 排版    （读者在哪一章走掉、最近涨跌 / dashboard.html / 转 Inkstone 纯文本 / 存稿预警）
```

  3. **收到数字后的极简追问**（只问缺的那 1 个关键信息，绝不连环审问）：
     - 选 `1`：问「男频（ML）还是女频（FL）？大概想写什么点子或对标哪本书？」
     - 选 `2`：若有项目目录，直接默认续写/翻译下一章并问「直接按默认 Normal 档开工，还是先看一眼 Beat Sheet？」；若无目录，让用户贴原文或细纲。
     - 选 `3`：若有项目目录直接开跑 `golden3` 并出报告；否则让用户贴前 3 章。
     - 选 `4`：若有项目目录问「直接分析目前已写的全部章节（1~N），还是指定区间（如 1-14）？」确认后立即启动 `analyze` + 子智能体分窗精读。
     - 选 `5`：问「要处理哪一章？选哪一档：`1` 只打分不改（detect）/ `2` 局部精修（edit，默认）/ `3` 整章重构（rewrite）？」
     - 选 `6`：问「是要起/测**书名**，还是体检现有**章节标题**？」
     - 选 `7`：直接对当前项目跑 `cards`（预览新角色卡）+ `bible_check` + `story_graph`，问用户是否把新发现的角色卡 `--write` 写入文件夹。
     - 选 `8`：问「做 **100 分签约模拟评估**、写**简介 + 申请表**，还是出**封面提示词**？（也可全套一起出）」
     - 选 `9`：问「选哪个：`1` 生成可视化 `dashboard.html` / `2` 导出 Inkstone 纯文本 + 查存稿 / `3` 数据分析（把后台截图或表格发来就行）/ `4` 贴差评做救书诊断？」

---

## 一、全局 4 个开关（用户没说就用默认值）

| 开关 | 选项 | 默认 |
| :--- | :--- | :--- |
| 创作模式 | `Translate`（中译英）/ `Original`（英文原创直写） | 有中文原文 → Translate；否则 Original |
| 频道 | `ML` 男频 / `FL` 女频 | 按题材判断，拿不准就问 |
| 质量档位 | `Quick`（日更赶稿，跳过长审稿）/ `Normal`（正式连载）/ `Refined`（黄金三章、前 10 章、付费卡点章） | Normal；第 1–3 章和付费前一章自动升 Refined |
| 去 AI 味档位 | `detect`（只打分定位，不改稿）/ `edit`（局部精修）/ `rewrite`（整章重构，事实不变） | edit |

频道一定后读取 [channels.md](./references/channels.md) 对应的爽点引擎、文风与雷区。

## 二、参考文档索引（按需读，不要一次全读）

| 文件 | 什么时候读 |
| :--- | :--- |
| [channels.md](./references/channels.md) | 每次开工：男/女频题材、爽点、文风、雷区 |
| [de-ai-rules.md](./references/de-ai-rules.md) | 菜单 `[5]`：去 AI 味、保留红线、四层模型、0–100 评分 |
| [examples.md](./references/examples.md) | 需要对照 Before/After 或从样章提文风时 |
| [glossary.md](./references/glossary.md) | 系统/LitRPG/都市/修仙术语 |
| [localization.md](./references/localization.md) | Translate 模式去水、游戏化转译、雷区脱敏、美式排版 |
| [opening-templates.md](./references/opening-templates.md) | 写/改第 1–6 章、检查章末钩子 |
| [golden-three-benchmarks.md](./references/golden-three-benchmarks.md) | 菜单 `[3]`：**四种常见开篇范式与黄金三章清单（标明来源与经验）** |
| [outline-guide.md](./references/outline-guide.md) | 列全书大纲、分卷纲、单章细纲（Beat Sheet） |
| [title-naming-guide.md](./references/title-naming-guide.md) | 菜单 `[6]`：起英文书名、每章章节标题命名、防剧透与去 AI 标题腔 |
| [deconstruct.md](./references/deconstruct.md) | 菜单 `[1]`：开书前拆爆款、竞品对标 |
| [cover-guide.md](./references/cover-guide.md) | 菜单 `[8]`：封面与生图提示词 |
| [pitch-templates.md](./references/pitch-templates.md) | 菜单 `[8]`：简介、申请表、推流/爆更文案 |
| [webnovel-review.md](./references/webnovel-review.md) | 菜单 `[8][9]`：审稿、签约评估、上线检查、后台数据救书 |
| [manuscript-analysis.md](./references/manuscript-analysis.md) | 菜单 `[4]`：**1~N 章子智能体分窗连读诊断与后续 3–5 章高留存推演** |
| [story-bible.md](./references/story-bible.md) | 菜单 `[7]`：每章写前读、写后回写 Delta、每 10 章压缩 |

### 脚本工具箱（在 Skill 目录下运行，零第三方依赖）

**v3.7 统一总控入口（不带子命令直接运行 `python3 scripts/webnovel.py [项目目录]` 即可打开终端交互菜单）：**
- `python3 scripts/webnovel.py [menu] [项目目录] [--list]`：**终端交互式功能选择菜单**（输入 `1`–`9` 直接执行对应工具）
- `python3 scripts/webnovel.py init "Book Title" --channel ml|fl [--mode original|translate] [--dir 路径 | --bind 已有项目路径]`：一键开书或无损绑定已有项目
- `python3 scripts/webnovel.py golden3 <项目目录> [--channel ml|fl]`：黄金三章连续转化漏斗审计（0–100 分）
- `python3 scripts/webnovel.py analyze <项目目录> [--range 1-14] [--window 4]`：1~N 章全量追读心电图 & 子智能体分窗规划器
- `python3 scripts/webnovel.py context <项目目录> --chapter N`：写/译前自动打包第 N 章上下文任务书（含主角与出场角色卡 + 细纲及其英文字数目标 + 到期伏笔 + **连续性手记里的最新状态** + 邻章结尾）
- `python3 scripts/webnovel.py cards <项目目录> [--min-mentions 3] [--write]`：自动提取漏记活人角色并生成带原话样本的草稿卡
- `python3 scripts/webnovel.py check <项目目录> [--published N] [--paywall 35] [--strict]`：完稿一键全检
- `python3 scripts/webnovel.py continuity <项目目录> [--chapter N] [--template]`：核对 `追踪/` 或 `tracking/` 手记：账本算术、谁提前说漏秘密、手记引用的台词是否还在正文；`--chapter N` 出单章证据页
- `python3 scripts/webnovel.py payouts <项目目录>`：从系统弹窗自动记账：花了多少 × 倍率 = 待到账 → 到账。倍率算错报 `[FAIL]`；一直没到账、金额中途变了、弹窗写法不统一报 `[REVIEW]`。只管系统的钱，日常花销仍靠手记
- `python3 scripts/webnovel.py impact <项目目录> --chapter N [--old 旧稿或整本备份文件夹]`：改完旧章后，列出改掉的金额、时间、人名、台词，以及哪些手记、细纲、设定和其他章节还在用旧说法（默认自动找 `_旧版/` 里最近的一份）
- `python3 scripts/webnovel.py data <项目目录> [--file 表.csv] [--since 改动日期] [--paywall N] [--template]`：读 `数据/` 或 `data/` 里的后台数据，用大白话说出读者在哪一章走掉、最近 7 天和前 7 天比涨跌、改封面书名前后有没有变化；没有数据时会告诉用户怎么准备
- `python3 scripts/webnovel.py compare 旧稿.md 新稿.md --out 新文件夹`：新旧稿盲比（两张顺序相反的阅读单）；投票后跑 `python3 scripts/blind_compare.py reveal 文件夹 --votes 1=A 2=B`
- `python3 scripts/webnovel.py titles <项目目录> [--book-title "Title"]`：英文书名 0–100 打分（42 字符手机截断预览）+ 章节标题检查
- `python3 scripts/webnovel.py contract <项目目录>`：生成 100 分 Inkstone 签约前置体检单
- `python3 scripts/webnovel.py dashboard <项目目录>`：生成零依赖本地可视化 `dashboard.html`
- `python3 scripts/webnovel.py doctor <项目目录>`：目录结构与章节断号/重号健康检查

**单项精细脚本：**
- `qa_check.py` / `manuscript_analyze.py` / `title_check.py` / `character_cards.py` / `story_graph.py` / `bible_check.py` / `align_check.py` / `voice_check.py` / `continuity.py` / `blind_compare.py` / `payouts.py` / `revision_impact.py` / `reader_data.py` / `format_inkstone.py` / `schedule.py` / `build_exports.py`

## 三、Translate 模式（菜单 `[2]` · 中文网文出海）

1. **打包上下文**：能跑脚本时先跑 `webnovel.py context <项目目录> --chapter N`，任务书自带本章中文原文、必须保留的数字和本章用到的中英术语；锁定 Story Bible（代词锁、文风指纹、账本、到期伏笔）+ 术语表。`❓ 未决` 的事实不准脑补。
2. **去水脱敏**（[localization.md](./references/localization.md)）：路人震惊压成 1–2 句，章首复述压成 1 句，面板只贴变动项；欧美雷区按脱敏表处理。
3. **两步按意翻译 + 章节命名**：第一遍忠实还原信息、因果、情绪；第二遍丢掉中文语序，用英语母语网文写法重写，并按 [title-naming-guide.md](./references/title-naming-guide.md) 起一个不剧透、无 AI 套话的 Title Case 章节名。
4. **去 AI 味 + 代词核对**：按档位处理；中文省略主语的句子逐句确认 he/she/they，与 Story Bible 代词锁一致。
5. **对账**：跑 `align_check.py`，数字、术语对不上或比例过低（疑似漏译）必须先修再进入完稿闭环。

## 四、Original 模式（菜单 `[1][2]` · 英文原创直写）

**开书立项**（菜单 `[1]`）：选频道 → 拆 1–2 本同类爆款（[deconstruct.md](./references/deconstruct.md)）→ 定卖点、书名（跑 `title_check.py` ≥ 80 分）、简介、大纲（[pitch-templates.md](./references/pitch-templates.md)）→ 跑 `webnovel.py init` 建项目。

**单章直写**（菜单 `[2]`）：
1. 先跑 `webnovel.py context <项目目录> --chapter N`（若有项目目录），再出 3–4 行 **Beat Sheet**：目标 → 阻碍 → 反转 → 钩子 + 不剧透的章节标题。
2. 用英语思维直接写 1,200–1,800 词（上架后若日更一章并想拿 MGS，要写到 1,500+，MGS 按每日总词数算）。**禁止先想中文再翻**。
3. 按频道包检查爽点/情绪价值，按 [opening-templates.md](./references/opening-templates.md) 检查章末最后 50–150 词的钩子。

## 五、完稿自动闭环（Normal / Refined 每章必出；Quick 只出 Part 1 + 词数 + AI 分）

**Part 1：纯净英文正文**
含符合 Title Case 且不剧透的英文标题 + 手机竖屏排版正文，可直接粘贴进 Inkstone。不夹带任何注释。

**Part 2：章节总结 & Story Bible Delta**（项目有 `追踪/` 或 `tracking/` 时写进那里的手记，标题带“第N章”或“Ch.N”，下一章的任务书会自动读取；改稿后同步手记里引用的台词和金额）
- 一句话本章主线梗概
- 状态增量：时间、地点、资产/数值/伤势、新角色（含 GENDER 代词锁）、新增/回收伏笔（P1–P3）
- 3–5 处关键改动与术语取舍表（原文 → 译文/写法 → 理由）
- 每满 10 章或每卷结束：提示并执行**记忆压缩**（10 条 Delta 合成 1 段 Arc Summary，已回收伏笔归档），模板见 [story-bible.md](./references/story-bible.md)

**Part 3：自动审核**
- 硬错误（必须修）：汉字残留、直译雷区、AI 提示词残留、大段重复、低于字数下限、对账不符、账本算错。跑 `webnovel.py check` 看 `[FAIL]`。字数以本章细纲写的英文词数为准，没写才用全书默认；超出上限只提醒
- 分数只当线索：AI 味和吸引力分数**不决定能不能发**（实测分不出同一章的旧稿和定稿）。分数偏高偏低时去看脚本标出的具体句子，**不要为了分数改稿**
- 章末钩子由你判断：标 `unclear` 的结尾必须读最后 3 段，回答“读者会不会点下一章，为什么”，再决定改不改
- 连续性：跑 `webnovel.py continuity <项目目录> --chapter N`，逐条对照金额、谁知道什么、手记与正文；只报能从两边各引一句原文的矛盾
- 改旧章的顺序：先把旧稿复制进 `正文/_旧版/`（或 `chapters/_old/`），再改；改完跑 `webnovel.py impact <项目目录> --chapter N`，逐条读上下文，确实过期的才更新手记和后文。其他章节碰巧用了同一个金额不算错，不要批量替换
- 大改过的章节（或 Refined 档）：跑 `webnovel.py compare` 做盲比。两张阅读单分给两个互不知情的新会话或子智能体，投票前不看 `key.json`；换了顺序仍选同一稿才算数，不然就算没差别
- `webnovel.py check` 输出里 `[FAIL]` 必须先修，`[REVIEW]` 逐条人工确认（代词冲突里会混入 “Nate gave her the cup” 这类正常句子）
- 一致性与角色建卡：跑 `bible_check.py`、`story_graph.py` 与 `webnovel.py cards`（发现新常驻配角时加 `--write` 自动在角色文件夹建草稿卡），核查代词冲突、逾期伏笔与连续平淡章；每 10 章跑 `voice_check.py` 与 `webnovel.py dashboard`
- 发布：`format_inkstone.py` 转纯文本，`schedule.py` 确认存稿 ≥ 7 天
- 6 视角挑刺（每个视角 1–2 句，只挑问题，不夸）：签约编辑 / 欧美付费老读者（按频道切换）/ 母语文字编辑 / 连载逻辑审计 / 商业变现顾问 / 平台风控
- 判定：`GO`（可发）/ `改`（附 Top 3 必改项 + 可直接替换的句子）/ `重写`
- **节点自动升级**：写到第 3 章、累计 4,000 词（Vetting）、累计 20,000 词（申约节点）时，跑 `webnovel.py contract` 并追加 [webnovel-review.md](./references/webnovel-review.md) 的 **100 分 Inkstone 签约评估 + 模拟决定书**

## 六、专项功能入口（菜单 `[3]`–`[9]`）

- **`[3]` 黄金三章专项打磨 / 体检**：读取 [golden-three-benchmarks.md](./references/golden-three-benchmarks.md)，对照四种常见开篇范式（经验归纳，非平台数据），跑 `webnovel.py golden3 <项目目录>` 出清单，再亲自读三章给出判断；满分只代表清单齐，不代表好看。
- **`[4]` 1~N 章阶段全量连读诊断 & 接下来怎么写（子智能体 Map-Reduce 必走流程）**：读取 [manuscript-analysis.md](./references/manuscript-analysis.md)：
  1. 先跑 `python3 scripts/webnovel.py analyze <项目目录> [--range 1-N]` 获取追读心电图、弃书高危章与自动切好的 `Window 1..K`；
  2. 按窗口**并行调用只读 `research` 子智能体**逐章精读完整原文（严禁主智能体跳读糊弄，也严禁修改原稿）。**子智能体默认指定轻量快速模型**（如 `Model: "flash"`，30+ 章批量精读可用 `flash_lite`；其他平台对应 `haiku` / `mini` 等轻量档，不继承昂贵主模型，除非用户明确指定），只负责按固定模板提取每窗高光点、劝退尿点、读者饥渴点与人物鲜活度；
  3. **主智能体（强模型）**汇总所有窗口笔记（Reduce），交付 **Top 3 必改劝退点 + 读者当前多巴胺饥渴度诊断 + 接下来 3–5 章的 2–3 条差异化吸睛路线与逐章钩子排布表**。
- **`[5]` 只去 AI 味**：按档位执行 [de-ai-rules.md](./references/de-ai-rules.md)，超过 35 分最多迭代 3 轮。改稿顺序固定为：① 砍情绪总结、段尾升华、NPC 过场 → ② 破句式骨架 → ③ 打乱句长节奏 → ④ 最后才换词和标点；每段过一遍信息增量拷问。
- **`[6]` 书名 & 章节标题起名/体检**：读取 [title-naming-guide.md](./references/title-naming-guide.md) 并跑 `title_check.py`（给 3–5 个备选书名逐一算 0–100 分和 42 字符手机截断预览）。
- **`[7]` 自动提取角色卡 & 防吃书全检**：跑 `webnovel.py cards` + `bible_check.py` + `story_graph.py`。
- **`[8]` 签约评估、简介申请表 & 封面**：[webnovel-review.md](./references/webnovel-review.md)、[pitch-templates.md](./references/pitch-templates.md)、[cover-guide.md](./references/cover-guide.md)。
- **`[9]` 数据分析、可视化看板 & 排版导出**：`webnovel.py data`、`webnovel.py dashboard`、`format_inkstone.py`、`schedule.py`。数据分析这样做：
  1. 用户发来后台截图或复制的文字：抄成 CSV 存进 `数据/`（表头见 `--template`），抄完报出行数和首尾两行让用户核对；看不清的格子留空，**不许猜数字**
  2. 跑 `webnovel.py data <项目目录>`。标出的章节必须亲自读那一章全文、下一章开头和评论，再说原因；脚本只知道人在哪走的，不知道为什么走
  3. 按 [webnovel-review.md](./references/webnovel-review.md) 第 5 节对症给改法，一次只改一样，记下日期，两周后用 `--since` 看前后变化
  4. 用大白话汇报：先说结论，再说看哪一章、怎么改；人数太少或章节太新就直说“现在还看不出来”，不要硬给结论

## 七、铁律

- 不增删原文事实、数字和剧情信息差；不改作者人设与剧情走向。
- 审稿时不改作者正文文件，只给报告和改法；改稿前先备份原稿。
- 章节标题不剧透结果、不用 AI 抽象套词；章节结尾落在具体动作或钩子上，不写总结升华。
