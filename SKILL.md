---
name: webnovel-en-translate
description: >-
  Webnovel 英文网文出海与原创全流程技能 v4.6（仅限英文/出海网文，不用于纯中文去AI味）：
  全自动写一章或一路写到投稿（定爽点 → 写 → 四个智能体同时审 → 改 → 盲比 → 零参考新读者试读 → 交稿），
  中文网文英译（Translate）与英文原创（Original）、男频 ML / 女频 FL、爽点台账、黄金三章检查、
  1~N 章连读诊断与后续剧情推演、英文去 AI 味、书名与章节标题、角色卡、Story Bible 防吃书、
  后台数据分析、签约风险清单与投稿包。
  用户说"webnovel-en-translate""打开英文网文工具箱""自动写下一章""连写3章""写到12000词并投稿""审第5章并改"
  "翻译成英文""用英文写下一章""开一本 Webnovel 新书""审一下黄金三章""接下来怎么写""英文去AI味"
  "启用特殊季节模式""写一章圣诞节""节日章""帮我整理上面这本书""这是我以前写的，接着写""能不能签约""被拒了怎么改""做投稿包""起英文书名""数据分析/哪一章掉读者"时使用。
---

# Webnovel EN v4.6：自动写审改 × 译写双模式 × 男女双频道

## 一、入口：直接做，还是给菜单

- **用户拿来一本写过的书**（给了文件、文件夹、上传了附件、贴了正文，或者说“上面那本”“我以前写的”“帮我整理一下”，怎么说都算）→ 走第四节的「旧书」，不用等他说出“导入”两个字。
- 用户说清了要做什么（「自动写下一章」「翻译第 6 章」「起 5 个书名」）→ **直接做，不弹菜单**。
- 用户只是打开了本 Skill，或者意思不明 → 先看当前目录有没有小说项目（`chapters/`、`正文/`、`book_config.json`），有就附一行状态（书名、章数、总词数），再给菜单，让他回数字或大白话：

```text
📖 Webnovel 英文网文工作台 v4.6 —— 回复数字 [1-9]：

  [1] 🆕 开新书 / 导入旧书  新书：定频道、书名、大纲、人物卡、伏笔；旧书：读完整理好再接着写
  [2] ✍️ 自动写下一章       写 → 四个智能体同时审 → 改 → 新读者试读 → 给你看（想一步步来、翻译中文稿也选这个）
  [3] ⭐ 黄金三章检查       对照官方要求和开篇清单
  [4] 📚 整本连读 + 接下来怎么写
  [5] 🧹 去 AI 味 + 全面检查
  [6] 🏷️ 书名和章节标题
  [7] 🗂️ 角色卡、伏笔、防吃书
  [8] 📝 投稿              签约风险清单 → 简介、申请表、封面提示词 → 投稿包
  [9] 📊 数据分析 / 看板 / 排版 / 存稿
  [s] 🎄 特殊季节模式         挑一个节日，让下一章围绕它写
```

给菜单时如果有小说项目，顺手跑一次 `webnovel.py season <书> --remind`，有输出就转述一句（每个大节只提醒一次）。

收到数字后**最多追问一件事**：`1` 问新书还是旧书；新书问男频还是女频、有什么点子，旧书要文件；`2` 有项目就直接开跑，没有就问点子或要原文；`3` `4` `7` 有项目直接跑；`5` 问哪一章、只标出来还是直接改；`6` 问书名还是章节标题；`8` 直接跑，缺什么再问；`9` 问要看数据（发后台截图就行）、出看板、排版，还是贴差评找原因。

## 二、开关（用户没说就用默认）

| 开关 | 选项 | 默认 |
| :--- | :--- | :--- |
| 模式 | `Translate` 中译英 / `Original` 英文原创 | 有中文原文 → Translate，否则 Original |
| 频道 | `ML` 男频 / `FL` 女频 | 按题材判断，拿不准就问；定了就读 [channels.md](./references/channels.md) |
| 流程 | 自动 / 手动 | 自动。用户说“我自己一步步来”“先看细纲”才走手动 |
| 省不省 | 完整 / `--quick` | 前三章、付费前一章、付费第一章用完整流程；用户嫌慢嫌贵时其他章用 `--quick` |

## 三、自动写作（菜单 `[2]`）

完整说明在 [auto-write.md](./references/auto-write.md)，第一次用先读。核心只有一个循环：

```bash
python3 scripts/webnovel.py auto <书> --chapters 1                 # 写下一章
python3 scripts/webnovel.py auto <书> --chapters 3                 # 连写三章（只说“连写”时最多三章）
python3 scripts/webnovel.py auto <书> --until-words 12000 --submit # 一路写到 12,000 词，做好投稿包
python3 scripts/webnovel.py auto <书> --with-me --chapters 1       # 用户说“关键处问我”：写之前先问他三件事，等他回再写
python3 scripts/webnovel.py auto <书> --chapter 5                  # 已有的章：审完直接改
python3 scripts/webnovel.py auto <书> --chapter 5 --fix 1,3        # 用户回“改 1、3”；自由要求用 --ask "……"
```

1. 跑命令 → 把“告诉用户”那句转述 → 照 `DO NOW` 做 → 再跑同一条命令，直到 `STATE: DONE`（中途再跑时照它给的命令，不带参数）。`BLOCKED` 就把原因告诉用户。`--stop` 停下后，不带参数再跑就接着写；想从头写这一章加 `--rewrite`。
2. 审稿、盲比、新读者**必须是新开的智能体，同一批同时开**，只给它命令里那一行，不加提示、不透露计划。绝不自己代填答案。宿主没有子智能体才加 `--solo`。
3. 写正文和改稿用最强的模型；审稿人用标出的轻量或中档模型。
4. 做完读 `_auto/chNNN/report.md`，用大白话说：新读者会不会点下一章、他的要求、改了哪几处、要用户决定什么，再把正文给他看。
5. 第一次自动写之前告诉用户两件事，只说一次：一章大约开 11–13 个模型任务；Webnovel 不签几乎全由 AI 生成、很少人工修改的书，所以投稿前他得自己读一遍、改一遍。

**特殊季节模式**（用户说“启用特殊季节模式”“写一章圣诞节”）：
1. 没说哪个节 → 跑 `season <书>`，把整张表原样给用户挑；说了就直接选。选的时候传英文名（`--pick "Christmas"`），编号隔天会变。
2. 不知道已经发到第几章就问一句，加 `--published 章数`，它会算这章赶不赶得上节日。来不及要照实说。
3. 照它的 `DO NOW` 读大纲、台账和前两章，用大白话给 3 个点子，每个说清推动哪条线。用户挑了再 `--idea "……"`，说“你定”就选最强的一个并告诉他。
4. 默认第 2 档融入主线；说“点缀”用 `--level 1`，“番外”用 `--level 3`。故事里的季节差太远就建议番外，不硬改时间线。
5. 它说“只是预约”就照常写，到那一章会自动用上；否则跑它给出的 `auto` 命令。写完自动关闭，`--off` 可以提前关。

书还没建好也能跑：命令会列出缺什么（卖点、角色、大纲），补齐再写。

**定细纲时多问六句**（系统文尤其要问，来自一本写到第 19 章的书的实际返工）：
1. 离上一次有分量的返现或收获隔了几章？超过两章就在这章补。书名写了多少倍，读者要看得见通往那个倍数的路。
2. 主角这章有没有当场做一个决定？跑几处说同一件事、每次都答“还不知道”，会掉读者。
3. 主角自己想要什么（金额、期限）？不能只替女主解决问题。
4. 上两章是不是靠手机消息或系统面板收尾？是就换成当面发生的事。
5. 难题是不是刷卡或系统正好送来就没了？让他先想明白、讲价或付出代价。最受试读者喜欢的几处，靠的是配角的本事和小细节。
6. 他有没有约好的时间、答应过的事撞上这一章（例如周四要去诊所）？写到就要提。

**系统弹窗**：好感变化只在升倍率、大跌、关系转折时放，平时靠动作让读者看出来。删旧弹窗以后，核对剩下的数字接不接得上；弹窗原来兼作分场的地方补 `***`。

**审稿要说实话**：用户问“审过没有”，照实说走的是哪套。`--quick` 只查读者感受和事实，**不查英文和剧情逻辑**；要马上上传的章，跑完再请一个智能体查英文、AI 味和逻辑漏洞。定稿后自己又改过句子，也要再查一遍改动处。

**番外**：
- 单独成篇，标题写 `Side Story: ……`，不占正文编号。正文里不提番外的事，下一章主线直接接上一章主线。
- 上一章停在悬念上时，别把番外插在中间；建议单独发，或等这段剧情收完再发。
- 番外会占一个文件号，之后文件号比发布号大 1。交稿时把标题改回发布的章号，跟用户说话也只用发布的章号。

## 四、手动流程

**开新书**（菜单 `[1]`）：定频道 → 拆 1–2 本同类热门书（[deconstruct.md](./references/deconstruct.md)，只记结构）→ 定卖点、书名（`title_check.py` 只当检查清单，分数和票数没关系）、简介、大纲（先填 [web-serials.md](./references/web-serials.md) 第七节的表，再看 [outline-guide.md](./references/outline-guide.md)、[pitch-templates.md](./references/pitch-templates.md)）→ `webnovel.py init`；男频再跑 `webnovel.py peers <书>`，和同类上榜书比开头长度、更新速度、收费章。

建好文件夹以后、写第 1 章之前，跑 `import <书> --setup --idea "用户的点子"`：定 3–6 张人物卡和 3–5 条伏笔（真相先想好）→ 照 `STATE: CONFIRM` 用大白话讲给用户听 → 他点头才 `--confirm` 写进去。

**旧书**（用户自己写过的，写到一半或写完都行）：
1. 先弄清是哪本：“上面的书”指这次对话里给过的文件、贴过的正文，或者当前文件夹里的小说；有好几本才问一句。贴在对话里的正文先原样存成一个 `.txt`，不改字。
2. 自己读开头判断男频女频（拿不准问一句），跑 `import <文件或文件夹> --channel ml|fl --title "书名"`。原稿不动，它复制一份；整本一个文件的按“Chapter N / 第N章”拆开。认得 `.txt`、`.md`、`.docx`。
3. 照 `DO NOW` 开智能体分段读，再合并，直到 `STATE: CONFIRM`。超过 4 段会先报要开几个智能体，**等用户同意**再加 `--yes`。
4. 读 `_import/preview.md`，用大白话讲：有哪些人、哪些伏笔还欠着、哪里前后矛盾、哪里可能掉读者、接下来几条路，再把“要问你的”逐条问他。他说哪里不对就改，**他点头才 `--confirm`**。
5. 写进去以后问他选哪条路线，写成接下来几章的细纲，再 `auto <书> --chapters 1`。他自己写过的人物卡和设定不覆盖，只补空的。

**被拒了 / 申请签约之前**：
1. 先看拒签信全文。写着 “reapplying for a contract is no longer possible” 就是**永久拒绝**：这本不再申请，换个书名重发也没用，把教训用到下一本。
2. 跑 `editor <书>`（稿子在对话里就先 `import`），照 `DO NOW` 开一个没看过大纲的智能体连读。单章检查分数高不算数：有本被拒的书，开头清单是 100 分。
3. 挑最要紧的三条用大白话讲，**先问作者想怎么改**，再动稿。
4. 疑似 AI 被拒的，如实说：再全自动重写一遍解决不了，要作者自己定情节、自己改句子，申请表照实填。不提供躲检测的办法。

**原创一章**：`webnovel.py context <书> --chapter N` 拿任务书 → 细纲（爽点、局面变化、代价、结尾，见 [payoff-engine.md](./references/payoff-engine.md)；第 1–10 章先答 [chart-craft.md](./references/chart-craft.md) 第七节的六问，写明 2–3 个段评点）→ 直接用英语思维写 1,500–2,000 词，以 `book_config.json` 或细纲写的词数为准，**不要先想中文再翻** → 对话过一遍 [dialogue.md](./references/dialogue.md)。

**翻译一章**：任务书自带中文原文、数字和术语 → 按 [localization.md](./references/localization.md) 去水、脱敏 → 第一遍译准意思，第二遍丢掉中文语序重写 → 中文省略主语的句子逐句确认 he / she / they → 跑 `align_check.py`，漏了数字或术语先补。`❓ 未决` 的事实不准脑补。

**写完以后**
- 交付顺序：干净的英文正文（标题不剧透，可直接粘贴）→ 本章状态变化，写进 `追踪/` 或 `tracking/` 的手记，标题带“第N章”或“Ch.N” → 审稿结果。
- 跑 `webnovel.py check <书>`：`[FAIL]` 必须修，`[REVIEW]` 逐条看。章末标 `unclear` 不是毛病（实测 24 章上榜书有 19 章也这样标），自己读一遍，说出它停在七种里的哪一种。**分数只是线索，不决定能不能发，不要为了分数改稿。**
- 跑 `webnovel.py continuity <书> --chapter N`，逐条对照金额和谁知道什么；矛盾要两边各引一句原文才算。
- 按 [webnovel-review.md](./references/webnovel-review.md) 第十节请四个智能体审，规矩和自动流程一样：互相看不到、引原句、不打分。结论写“可发 / 改哪几处（附可替换的句子）/ 重写”。
- 每 10 章压缩一次手记（[story-bible.md](./references/story-bible.md) 第十一节），跑一次 `voice_check.py`。

## 五、专项（菜单 `[3]`–`[9]`）

- **`[3]` 黄金三章**：先对 [golden-three-benchmarks.md](./references/golden-three-benchmarks.md) 开头的官方要求，再跑 `golden3`；自己读完三章再下判断，清单满分不等于好看。想知道陌生读者怎么看，跑 `auto <书> --chapter 1 --chapters 3`。
- **`[4]` 整本连读**：读 [manuscript-analysis.md](./references/manuscript-analysis.md) → `analyze` 拿曲线和分窗 → 按窗口并行开**只读**子智能体（默认轻量模型）精读原文 → 主智能体汇总：最该改的 3 处、读者正等着什么（对照 `thrills`）、接下来 3–5 章的 2–3 条路线。
- **`[5]` 去 AI 味 + 全面检查**：先跑 `check <书>` 看全局，再按 [de-ai-rules.md](./references/de-ai-rules.md)。先查剧情层（讲道理、太顺、没支线、结尾太圆满），再删总结句、解释句，再拆句式，最后换词。档位：`detect` 只标出来 / `edit` 局部改 / **强力**（用户说“强力去 AI 味”“AI 味太重”，或者 `style_habits` 标出三种以上）：跑 `webnovel.py deai <书> --chapter N`，照 `DO NOW` 开新智能体重写，再跑同一条命令直到 `STATE: DONE`；把报告和改后的正文给用户看，**他点头才 `--apply`**。一次先改一章，满意再往下。没有书的文件夹就直接给文件路径。换掉套话时新写的动作也要核对场景：人在不在场、在室内还是街上、穿什么、手里拿着什么。改完把前后各读几段。
- **`[6]` 标题**：[title-naming-guide.md](./references/title-naming-guide.md) + `title_check.py`，给 3–5 个备选。
- **`[7]` 防吃书**：`cards`、`bible_check.py`、`story_graph.py`；发现常驻新角色，问过用户再 `--write`。
- **`[8]` 投稿**：`contract` 出风险清单（对照官方拒签原因，**不打总分、不模拟录用决定**）→ `submit` 补齐并打包 → 用户自己读改一遍 → 上网页填表的规矩见 [auto-write.md](./references/auto-write.md) 第七节。封面看 [cover-guide.md](./references/cover-guide.md)。
- **`[9]` 数据**：用户发来后台截图就抄成 CSV 存进 `数据/`（表头见 `data --template`），报出行数和首尾两行让他核对，看不清的留空，**不许猜数字** → 跑 `data` → 标出的章节亲自读全文再说原因 → 按 [webnovel-review.md](./references/webnovel-review.md) 第十二节给改法，一次只改一样。人太少或章节太新就直说“还看不出来”。

## 六、命令

在本 Skill 的目录里运行，都以 `python3 scripts/webnovel.py` 开头，不用装任何东西。`<书>` 写书文件夹的绝对路径。

| 命令 | 做什么 |
| :--- | :--- |
| `auto <书>` | 自动写、审、改、试读（第三节） |
| `season <书> [--pick 节日] [--level 1\|2\|3] [--idea "……"] [--published N] [--off]` | 特殊季节模式：列节日、选节日，下一章围绕它写 |
| `thrills <书> [--template]` | 爽点台账：读者在等什么、哪件过期、接下来五章先还哪件 |
| `submit <书>` | 查简介和申请表，打投稿包；从不上传 |
| `import <文件或书> [--channel ml\|fl] [--setup --idea "……"] [--yes] [--confirm] [--again]` | 导入旧书：读完建人物卡、伏笔表、每章概要和评估；`--setup` 给新书定人物和伏笔 |
| `init "Title" --channel ml\|fl [--mode translate] [--bind 已有目录]` | 开书或绑定已有项目 |
| `context <书> --chapter N` | 打包这一章的任务书 |
| `check <书> [--published N] [--paywall N] [--strict]` | 全面检查 |
| `golden3 <书>` / `analyze <书> [--range 1-14] [--window 4]` | 前三章清单 / 整本曲线与分窗 |
| `continuity <书> [--chapter N]` / `payouts <书>` | 手记、账本、知情范围 / 系统到账核对 |
| `impact <书> --chapter N [--old 旧稿]` | 改旧章之后，哪些地方还在用旧说法 |
| `compare 旧.md 新.md --out 目录` | 整章盲比；结果用 `blind_compare.py reveal` 揭晓 |
| `cards <书> [--write]` / `titles <书>` | 角色草稿卡 / 书名和章节标题 |
| `editor <书>` | 编辑视角：连读前 30 章，对照真实拒签理由找整本书的毛病，每条带原文 |
| `deai <书> --chapter N [--apply]` | 强力去 AI 味：标出每一处用滥的写法，重写，核对事实，最多三轮 |
| `contract <书>` / `data <书>` | 签约风险清单 / 后台数据 |
| `peers <书> [--per-day N] [--paywall N]` | 和男频上榜书比开头、节奏、收费章、书名 |
| `dashboard <书>` / `doctor <书>` / `menu` | 可视化看板 / 目录体检 / 终端菜单（编号和上面的菜单一样） |

单独的脚本：`qa_check.py`、`align_check.py`、`bible_check.py`、`story_graph.py`、`voice_check.py`、`title_check.py`、`peers.py`、`character_cards.py`、`manuscript_analyze.py`、`reader_data.py`、`format_inkstone.py`（转纯文本）、`schedule.py`（存稿天数）、`build_exports.py`（给网页版 AI 用的打包）。

## 七、参考文件（用到再读，不要一次全读）

| 文件 | 什么时候读 |
| :--- | :--- |
| [official-rules.md](./references/official-rules.md) | 涉及门槛、签约、AI 规定、前三章、简介时。**和别的文件冲突时按它来** |
| [auto-write.md](./references/auto-write.md) | 第一次用自动写作；写完投稿 |
| [payoff-engine.md](./references/payoff-engine.md) | 设计爽点、钩子，排接下来几章 |
| [web-serials.md](./references/web-serials.md) | 定大纲、写前 30 章：六本翻译网文怎么立人物、第几章给宝物、第几章赢、第几章输 |
| [academies.md](./references/academies.md) | 定主线和大情节、想章末切在哪；用户问别的平台（GoodNovel、MegaNovel、Wattpad）或被拒后想投别家 |
| [chart-craft.md](./references/chart-craft.md) | 写第 1–10 章：上榜书怎么开场、放系统、收尾、引评论 |
| [channels.md](./references/channels.md) | 每次开工：男女频的爽点、文风、雷区 |
| [female-lead.md](./references/female-lead.md) | 女频书的大纲、细纲、正文：感情线六步、追妻四级、题材、男主套话 |
| [de-ai-rules.md](./references/de-ai-rules.md)、[dialogue.md](./references/dialogue.md)、[examples.md](./references/examples.md) | 去 AI 味、改对话、看改前改后 |
| [localization.md](./references/localization.md)、[glossary.md](./references/glossary.md) | 翻译模式、术语 |
| [opening-templates.md](./references/opening-templates.md)、[golden-three-benchmarks.md](./references/golden-three-benchmarks.md) | 写或改前 6 章 |
| [outline-guide.md](./references/outline-guide.md)、[deconstruct.md](./references/deconstruct.md)、[title-naming-guide.md](./references/title-naming-guide.md) | 大纲、拆书、起名 |
| [pitch-templates.md](./references/pitch-templates.md)、[cover-guide.md](./references/cover-guide.md)、[webnovel-review.md](./references/webnovel-review.md) | 简介、申请表、封面、审稿、救书 |
| [manuscript-analysis.md](./references/manuscript-analysis.md)、[story-bible.md](./references/story-bible.md) | 整本连读、设定库 |

## 八、铁律

- 不增删原文的事实、数字和信息差；不改作者的人设和剧情走向。想改走向，先列出来问。
- **改稿前必须备份**（自动流程会备份；手动先复制进 `chapters/_old/` 或 `正文/_旧版/`，改完跑 `impact`）。用户只要意见时，不动正文文件。
- 别的章节碰巧用了同一个金额不算错，不要批量替换。
- **全面检查时逐条问**：这句话对方真的说过吗？这件东西现在在谁手里？这个人怎么会知道？账本、余额、好感改了一处，后面几处跟着改了吗？主角已经知道有危险，为什么没提醒别人？
- **交稿**：用户要 txt 就每次给 txt，一章一个文件，内容不带说明，可以直接粘贴；全书合并稿沿用同一个文件名更新。改过已经上线的章，列出哪几章要在后台换成新版。故意写错的线索（例如反派的错别字）要提醒用户别被拼写检查改掉。
- 章节标题不剧透；结尾停在七种写法之一（下一步、收获、余味、威胁、问题、揭露、反转），不连用三章同一种，不写总结。
- 不替用户登录、过人机验证、勾选条款；**点“发布”“提交”之前一定先问**。申请表照实填，不教人隐瞒用了 AI。
- 拆书只记结构，不存原文、不抄句子。
- 模拟读者、分数、风险清单都不等于真实读者和编辑。有后台数据就以数据为准。
