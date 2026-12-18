---
name: webnovel-en-translate
description: >-
  Webnovel 英文网文出海与原创全流程技能 v2.3（仅限英文/出海网文，不用于纯中文去AI味）：
  中文网文出海英译（Translate）+ 英文原创直写（Original），男频 ML / 女频 FL 双频道，
  英文去 AI 味（detect/edit/rewrite）、系统术语避坑、本土化脱敏、Story Bible 防吃书与记忆压缩、
  完稿自动总结 + 6 视角审核 + 100 分 Inkstone 签约评估，以及拆书、封面、英文简介/申请表和后台数据救书。
  用户说"翻译成英文""用英文写下一章""开一本 Webnovel 新书""英文去AI味""审一下 Webnovel 能不能签约"
  "写 Inkstone 简介/申请表""拆 Webnovel 爆款""做 Webnovel 封面提示词""后台数据不好怎么救"时使用。
---

# Webnovel EN v2.3：译 / 写 双模式 × 男频 / 女频 双频道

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
| [de-ai-rules.md](./references/de-ai-rules.md) | 去 AI 味、保留红线、0–100 评分 |
| [examples.md](./references/examples.md) | 需要对照 Before/After 或从样章提文风时 |
| [glossary.md](./references/glossary.md) | 系统/LitRPG/都市/修仙术语 |
| [localization.md](./references/localization.md) | Translate 模式去水、游戏化转译、雷区脱敏、美式排版 |
| [opening-templates.md](./references/opening-templates.md) | 写/改第 1–6 章、检查章末钩子 |
| [outline-guide.md](./references/outline-guide.md) | 列全书大纲、分卷纲、单章细纲（Beat Sheet） |
| [deconstruct.md](./references/deconstruct.md) | 开书前拆爆款、竞品对标 |
| [cover-guide.md](./references/cover-guide.md) | 封面与生图提示词 |
| [pitch-templates.md](./references/pitch-templates.md) | 书名、简介、章节名、申请表、推流/爆更文案 |
| [webnovel-review.md](./references/webnovel-review.md) | 审稿、签约评估、上线检查、后台数据救书 |
| [story-bible.md](./references/story-bible.md) | 每章写前读、写后回写 Delta、每 10 章压缩 |

脚本（在 Skill 目录下运行）：
- `python3 scripts/init_book.py "Book Title" --mode translate|original --channel ml|fl [--dir 路径]`：一键开书脚手架
- `python3 scripts/qa_check.py <文件或目录> [--glossary glossary.json] [--json] [--strict]`：质检 + 0–100 AI 味评分 + 0–100 读者吸引力评分（开头/章末钩子/爽点密度/对白占比/手机可读性）+ 重复短语、-ly 副词、平淡结尾检查
- `python3 scripts/bible_check.py story-bible.md chapters/`：查漏记角色、代词与 GENDER LOCK 冲突、久未出场角色（每章写完、回写 Delta 前跑）
- `python3 scripts/align_check.py source_zh/ chapters/ [--glossary glossary.json]`：Translate 模式对账，查数字、术语漏译与大段漏译（glossary.json 用 `{"中文": "English"}` 格式）
- `python3 scripts/voice_check.py chapters/`：角色声线对比，找出说话听起来一样的角色
- `python3 scripts/format_inkstone.py chapters/`：一键转成可直接粘贴进 Inkstone 的纯文本（输出到 `chapters/inkstone/`）
- `python3 scripts/schedule.py chapters/ --published N [--paywall 40]`：存稿天数、断更风险、MGS 字数、签约节点和付费章倒计时
- `python3 -m unittest discover tests`：改脚本后跑，确认没改坏
- `python3 scripts/build_exports.py`：导出网页端 AI 可用的 `exports/system-prompt.md` 与 `exports/knowledge-pack.md`

## 三、Translate 模式（中文网文出海）

1. **读设定**：本书 Story Bible（代词锁、文风指纹、账本、伏笔）+ 术语表。`❓ 未决` 的事实不准脑补。
2. **去水脱敏**（[localization.md](./references/localization.md)）：路人震惊压成 1–2 句，章首复述压成 1 句，面板只贴变动项；欧美雷区按脱敏表处理。
3. **两步按意翻译**（翻译前先砍原稿的情绪解释、连接词流水线、NPC 空动作，见 [de-ai-rules.md](./references/de-ai-rules.md) 第八节）：第一遍忠实还原信息、因果、情绪；第二遍丢掉中文语序，用英语母语网文作者的写法重写。对话贴合角色声线。
4. **去 AI 味 + 代词核对**：按档位处理；中文省略主语的句子逐句确认 he/she/they，与 Story Bible 代词锁一致。
5. **对账**：跑 `align_check.py`，数字、术语对不上或比例过低（疑似漏译）必须先修再进入完稿闭环。

## 四、Original 模式（英文原创直写）

**开书立项**（一次性）：选频道 → 拆 1–2 本同类爆款（[deconstruct.md](./references/deconstruct.md)）→ 定卖点、书名、简介、大纲（[pitch-templates.md](./references/pitch-templates.md)）→ 跑 `init_book.py` 建 Story Bible。

**单章直写**：
1. 先出 3–4 行 **Beat Sheet**：目标 → 阻碍 → 反转 → 钩子。同时写清本章的具体事实和 POV 角色此刻的偏见；Story Bible 里有 `SampleChapter` 就以它为 Voice Anchor。
2. 用英语思维直接写 1,200–1,800 词。**禁止先想中文再翻**。
3. 按频道包检查爽点/情绪价值，按 [opening-templates.md](./references/opening-templates.md) 检查章末最后 50–150 词的钩子。

## 五、完稿自动闭环（Normal / Refined 每章必出；Quick 只出 Part 1 + 词数 + AI 分）

**Part 1：纯净英文正文**
手机竖屏排版，可直接粘贴进 Inkstone。不夹带任何注释。

**Part 2：章节总结 & Story Bible Delta**
- 一句话本章主线梗概
- 状态增量：时间、地点、资产/数值/伤势、新角色（含 GENDER 代词锁）、新增/回收伏笔（P1–P3）
- 3–5 处关键改动与术语取舍表（原文 → 译文/写法 → 理由）
- 每满 10 章或每卷结束：提示并执行**记忆压缩**（10 条 Delta 合成 1 段 Arc Summary，已回收伏笔归档），模板见 [story-bible.md](./references/story-bible.md)

**Part 3：自动审核**
- 硬指标：词数（对照 1,200–1,800）、AI 味评分 0–100、**读者吸引力评分 0–100（目标 ≥70 / B 级；黄金三章和付费卡点章 ≥85 / A 级）**、章末钩子类型与落点（能跑脚本就跑 `qa_check.py`，按它给的改进提示逐条修）
- 一致性：跑 `bible_check.py`，新角色先补进 Story Bible 和 GENDER LOCK 再出 Delta；每 10 章跑一次 `voice_check.py` 和整卷 `qa_check.py chapters/`（看趋势、字数波动、钩子类型重复）
- 发布：`format_inkstone.py` 转纯文本，`schedule.py` 确认存稿 ≥ 7 天
- 6 视角挑刺（每个视角 1–2 句，只挑问题，不夸）：签约编辑 / 欧美付费老读者（按频道切换）/ 母语文字编辑 / 连载逻辑审计 / 商业变现顾问 / 平台风控
- 判定：`GO`（可发）/ `改`（附 Top 3 必改项 + 可直接替换的句子）/ `重写`
- **节点自动升级**：写到第 3 章、累计 4,000 词（Vetting）、累计 20,000 词（申约节点）时，追加 [webnovel-review.md](./references/webnovel-review.md) 的 **100 分 Inkstone 签约评估 + 模拟决定书**

## 六、其他任务入口

- **只去 AI 味**：按档位执行 [de-ai-rules.md](./references/de-ai-rules.md)，超过 35 分最多迭代 3 轮。改稿顺序固定为：① 砍情绪总结、段尾升华、NPC 过场 → ② 破句式骨架 → ③ 打乱句长节奏 → ④ 最后才换词和标点；每段过一遍信息增量拷问。
- **拆书 / 竞品对标**：[deconstruct.md](./references/deconstruct.md)
- **封面**：[cover-guide.md](./references/cover-guide.md)
- **书名、简介、申请表、推流文案**：[pitch-templates.md](./references/pitch-templates.md)
- **读者评论分析**（贴评论 → 归类 → Top 3 改法）、**数据救书、一星差评预演、上线检查**：[webnovel-review.md](./references/webnovel-review.md)

## 七、铁律

- 不增删原文事实、数字和剧情信息差；不改作者人设与剧情走向。
- 审稿时不改作者正文文件，只给报告和改法；改稿前先备份原稿。
- 结尾落在具体动作或钩子上，不写总结升华。
