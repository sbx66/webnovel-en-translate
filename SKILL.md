---
name: webnovel-en-translate
description: >-
  Webnovel 英文网文出海与原创全流程技能 v3.2（仅限英文/出海网文，不用于纯中文去AI味）：
  中文网文出海英译（Translate）+ 英文原创直写（Original），男频 ML / 女频 FL 双频道，
  Webnovel 榜单实证黄金三章连续转化体检、1~N 章子智能体分窗连读诊断与后续吸睛剧情推演、
  英文去 AI 味（detect/edit/rewrite）、书名与章节标题命名打分、系统术语避坑、本土化脱敏、
  Story Bible 防吃书、角色卡片自动提取与按章注入、伏笔逾期追踪、可视化看板、完稿自动总结 +
  6 视角审核 + 100 分 Inkstone 签约评估，以及拆书、封面、英文简介/申请表和后台数据救书。
  用户说"翻译成英文""用英文写下一章""开一本 Webnovel 新书""审一下黄金三章""分析前14章/接下来怎么写"
  "英文去AI味""审一下 Webnovel 能不能签约""起英文书名/章节名""写 Inkstone 简介/申请表""后台数据不好怎么救"时使用。
---

# Webnovel EN v3.2：译 / 写 双模式 × 男频 / 女频 双频道

## 一、先定 4 个开关（用户没说就用默认值）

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
| [de-ai-rules.md](./references/de-ai-rules.md) | 去 AI 味、保留红线、四层模型、0–100 评分 |
| [examples.md](./references/examples.md) | 需要对照 Before/After 或从样章提文风时 |
| [glossary.md](./references/glossary.md) | 系统/LitRPG/都市/修仙术语 |
| [localization.md](./references/localization.md) | Translate 模式去水、游戏化转译、雷区脱敏、美式排版 |
| [opening-templates.md](./references/opening-templates.md) | 写/改第 1–6 章、检查章末钩子 |
| [golden-three-benchmarks.md](./references/golden-three-benchmarks.md) | **对标 Webnovel 四大榜单打磨黄金三章连续转化漏斗（加书架生死线）** |
| [outline-guide.md](./references/outline-guide.md) | 列全书大纲、分卷纲、单章细纲（Beat Sheet） |
| [title-naming-guide.md](./references/title-naming-guide.md) | 起英文书名、每章章节标题命名、防剧透与去 AI 标题腔 |
| [deconstruct.md](./references/deconstruct.md) | 开书前拆爆款、竞品对标 |
| [cover-guide.md](./references/cover-guide.md) | 封面与生图提示词 |
| [pitch-templates.md](./references/pitch-templates.md) | 简介、申请表、推流/爆更文案 |
| [webnovel-review.md](./references/webnovel-review.md) | 审稿、签约评估、上线检查、后台数据救书 |
| [manuscript-analysis.md](./references/manuscript-analysis.md) | **把已写 1~N 章整本交给子智能体分窗连读诊断，并推演接下来 3–5 章高留存走法** |
| [story-bible.md](./references/story-bible.md) | 每章写前读、写后回写 Delta、每 10 章压缩 |

### 脚本工具箱（在 Skill 目录下运行，零第三方依赖）

**v3.2 统一总控入口（推荐优先使用，自动兼容英文 `chapters/ characters/` 与中文 `正文/ 设定/角色/ 大纲/` 目录结构）：**
- `python3 scripts/webnovel.py init "Book Title" --channel ml|fl [--mode original|translate] [--dir 路径 | --bind 已有项目路径]`：一键开书或无损绑定已有项目
- `python3 scripts/webnovel.py golden3 <项目目录> [--channel ml|fl]`：**黄金三章连续转化漏斗审计（0–100 分）**，把 Ch.1–3 当成连续整体检查前 300 词抓力、外挂/代价落地、跨章钩子接力与 Ch.3 加书架门槛悬念
- `python3 scripts/webnovel.py analyze <项目目录> [--range 1-14] [--window 4]`：**1~N 章全量追读心电图 & 子智能体分窗规划器**（定位弃书高危章、多巴胺走势、到期伏笔，并自动切分 Map-Reduce 子智能体精读窗口）
- `python3 scripts/webnovel.py context <项目目录> --chapter N`：**写/译前必跑**，自动打包第 N 章上下文任务书（字数目标 + 禁用词 + **按章自动抽取的出场角色卡** + 本章细纲 + 到期伏笔 + 上两章结尾衔接）
- `python3 scripts/webnovel.py cards <项目目录> [--min-mentions 3] [--write]`：**自动提取漏记角色卡**（基于对话/称谓/人物动作实锤过滤品牌与地名，自动合并别名、推断代词并摘录原话样本；默认预览，`--write` 自动写入 `characters/` 或 `设定/角色/`，绝不覆盖已有手写卡）
- `python3 scripts/webnovel.py check <项目目录> [--published N] [--paywall 35] [--strict]`：**完稿一键全检**（结构健康 + 双评分质检 + 标题审计 + 漏记角色卡提醒 + Story Bible + 伏笔逾期/爽点冷却 + 声线 + 存稿）
- `python3 scripts/webnovel.py titles <项目目录> [--book-title "Title"]`：英文书名 0–100 打分（含 42 字符手机截断预览）+ 全书章节标题去 AI 套话/防剧透/Title Case 检查
- `python3 scripts/webnovel.py contract <项目目录>`：生成 100 分 Inkstone 签约前置体检单
- `python3 scripts/webnovel.py dashboard <项目目录>`：生成零依赖本地可视化 `dashboard.html`（AI 味/吸引力/词数曲线、伏笔债、声线矩阵）
- `python3 scripts/webnovel.py doctor <项目目录>`：检查目录结构、章节断号/重号与设定表健康度

**单项精细脚本：**
- `python3 scripts/qa_check.py <文件或目录> [--glossary 术语表] [--channel ml|fl] [--json] [--strict]`：质检 + 0–100 AI 味 + 0–100 频道感知吸引力 + MATTR 词汇丰富度 + 感官落地 + 统一钩子分类
- `python3 scripts/manuscript_analyze.py <项目目录> [--range 1-14] [--golden3]`：黄金三章连续漏斗 & 阶段多章追读遥测与子智能体分窗器
- `python3 scripts/title_check.py [chapters/] [--book-title "Title"] [--channel ml|fl]`：书名与章节标题专项审计
- `python3 scripts/character_cards.py <chapters/> [--bible 设定/] [--cards-dir 设定/角色] [--write]`：自动发现未建卡的活人角色并生成带原话样本的草稿卡片
- `python3 scripts/story_graph.py <设定文件或目录> <chapters/> [--outline 大纲/]`：伏笔逾期/临期追踪、连续 3 章平淡冷却预警、常驻角色掉线检查
- `python3 scripts/bible_check.py <story-bible.md 或 设定/> <chapters/>`：漏记角色、代词与 GENDER LOCK 冲突、已故角色诈尸检查
- `python3 scripts/align_check.py source_zh/ chapters/ [--glossary glossary.json]`：Translate 模式数字、术语与漏译对账
- `python3 scripts/voice_check.py chapters/ [--narrator 主角名]`：角色声线区分度（支持第一人称 `I` 与 `Mrs./Mr.` 称谓）
- `python3 scripts/format_inkstone.py chapters/ [--keep-italic]`：转 Inkstone 纯文本（可选保留 `*斜体*` 心理/字条）
- `python3 scripts/schedule.py chapters/ --published N [--paywall 40]`：存稿天数、MGS 字数与签约节点倒计时
- `python3 scripts/build_exports.py`：导出网页端 AI 可用的 `exports/system-prompt.md` 与 `exports/knowledge-pack.md`

## 三、Translate 模式（中文网文出海）

1. **打包上下文**：能跑脚本时先跑 `webnovel.py context <项目目录> --chapter N`，锁定 Story Bible（代词锁、文风指纹、账本、到期伏笔）+ 术语表。`❓ 未决` 的事实不准脑补。
2. **去水脱敏**（[localization.md](./references/localization.md)）：路人震惊压成 1–2 句，章首复述压成 1 句，面板只贴变动项；欧美雷区按脱敏表处理。
3. **两步按意翻译 + 章节命名**：第一遍忠实还原信息、因果、情绪；第二遍丢掉中文语序，用英语母语网文写法重写，并按 [title-naming-guide.md](./references/title-naming-guide.md) 起一个不剧透、无 AI 套话的 Title Case 章节名。
4. **去 AI 味 + 代词核对**：按档位处理；中文省略主语的句子逐句确认 he/she/they，与 Story Bible 代词锁一致。
5. **对账**：跑 `align_check.py`，数字、术语对不上或比例过低（疑似漏译）必须先修再进入完稿闭环。

## 四、Original 模式（英文原创直写）

**开书立项**（一次性）：选频道 → 拆 1–2 本同类爆款（[deconstruct.md](./references/deconstruct.md)）→ 定卖点、书名（跑 `title_check.py` ≥ 80 分）、简介、大纲（[pitch-templates.md](./references/pitch-templates.md)）→ 跑 `webnovel.py init` 建项目。

**单章直写**：
1. 先跑 `webnovel.py context <项目目录> --chapter N`（若有项目目录），再出 3–4 行 **Beat Sheet**：目标 → 阻碍 → 反转 → 钩子 + 不剧透的章节标题。
2. 用英语思维直接写 1,200–1,800 词。**禁止先想中文再翻**。
3. 按频道包检查爽点/情绪价值，按 [opening-templates.md](./references/opening-templates.md) 检查章末最后 50–150 词的钩子。

## 五、完稿自动闭环（Normal / Refined 每章必出；Quick 只出 Part 1 + 词数 + AI 分）

**Part 1：纯净英文正文**
含符合 Title Case 且不剧透的英文标题 + 手机竖屏排版正文，可直接粘贴进 Inkstone。不夹带任何注释。

**Part 2：章节总结 & Story Bible Delta**
- 一句话本章主线梗概
- 状态增量：时间、地点、资产/数值/伤势、新角色（含 GENDER 代词锁）、新增/回收伏笔（P1–P3）
- 3–5 处关键改动与术语取舍表（原文 → 译文/写法 → 理由）
- 每满 10 章或每卷结束：提示并执行**记忆压缩**（10 条 Delta 合成 1 段 Arc Summary，已回收伏笔归档），模板见 [story-bible.md](./references/story-bible.md)

**Part 3：自动审核**
- 硬指标：词数（对照 1,200–1,800）、AI 味评分 0–100（≤ 25）、**频道感知读者吸引力评分 0–100（日常 ≥ 70 / B 级；黄金三章与付费卡点章 ≥ 85 / A 级）**、章节标题合规度、章末钩子类型与落点（能跑脚本就跑 `webnovel.py check` 或 `qa_check.py` + `title_check.py`）
- 一致性与角色建卡：跑 `bible_check.py`、`story_graph.py` 与 `webnovel.py cards`（发现新常驻配角时加 `--write` 自动在角色文件夹建草稿卡并补齐角色功能），核查代词冲突、逾期伏笔与连续平淡章；每 10 章跑 `voice_check.py` 与 `webnovel.py dashboard`
- 发布：`format_inkstone.py` 转纯文本，`schedule.py` 确认存稿 ≥ 7 天
- 6 视角挑刺（每个视角 1–2 句，只挑问题，不夸）：签约编辑 / 欧美付费老读者（按频道切换）/ 母语文字编辑 / 连载逻辑审计 / 商业变现顾问 / 平台风控
- 判定：`GO`（可发）/ `改`（附 Top 3 必改项 + 可直接替换的句子）/ `重写`
- **节点自动升级**：写到第 3 章、累计 4,000 词（Vetting）、累计 20,000 词（申约节点）时，跑 `webnovel.py contract` 并追加 [webnovel-review.md](./references/webnovel-review.md) 的 **100 分 Inkstone 签约评估 + 模拟决定书**

## 六、其他任务入口

- **黄金三章专项打磨 / 体检**：读取 [golden-three-benchmarks.md](./references/golden-three-benchmarks.md)，对照 Webnovel 四大榜单（Power Ranking / Golden Ticket / Potential Starlet 新人榜 / 女频畅销榜）三章连读范式，并跑 `webnovel.py golden3 <项目目录>` 核查三次流失悬崖与 Ch.3 加书架门槛钩子。
- **1~N 章阶段全量连读诊断 & 接下来怎么写（子智能体 Map-Reduce 必走流程）**：读取 [manuscript-analysis.md](./references/manuscript-analysis.md)：
  1. 先跑 `python3 scripts/webnovel.py analyze <项目目录> [--range 1-N]` 获取追读心电图、弃书高危章与自动切好的 `Window 1..K`；
  2. 按窗口**并行调用只读 `research` 子智能体**逐章精读完整原文（严禁主智能体跳读糊弄，也严禁修改原稿），收集每窗高光点、劝退尿点、读者饥渴点与人物鲜活度；
  3. 主智能体汇总交付 **Top 3 必改劝退点 + 读者当前多巴胺饥渴度诊断 + 接下来 3–5 章的 2–3 条差异化吸睛路线与逐章钩子排布表**。
- **书名 & 章节标题起名/体检**：读取 [title-naming-guide.md](./references/title-naming-guide.md) 并跑 `title_check.py`（给 3–5 个备选书名逐一算 0–100 分和 42 字符手机截断预览）。
- **只去 AI 味**：按档位执行 [de-ai-rules.md](./references/de-ai-rules.md)，超过 35 分最多迭代 3 轮。改稿顺序固定为：① 砍情绪总结、段尾升华、NPC 过场 → ② 破句式骨架 → ③ 打乱句长节奏 → ④ 最后才换词和标点；每段过一遍信息增量拷问。
- **拆书 / 竞品对标**：[deconstruct.md](./references/deconstruct.md)
- **封面**：[cover-guide.md](./references/cover-guide.md)
- **简介、申请表、推流文案**：[pitch-templates.md](./references/pitch-templates.md)
- **读者评论分析、数据救书、一星差评预演、上线检查**：[webnovel-review.md](./references/webnovel-review.md)

## 七、铁律

- 不增删原文事实、数字和剧情信息差；不改作者人设与剧情走向。
- 审稿时不改作者正文文件，只给报告和改法；改稿前先备份原稿。
- 章节标题不剧透结果、不用 AI 抽象套词；章节结尾落在具体动作或钩子上，不写总结升华。
