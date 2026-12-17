---
name: webnovel-en-translate
description: >-
  中文网文出海英译、去 AI 味润色、术语规范与 Webnovel 签约审稿全流程技能。
  适用于将中文网文（都市系统、爽文、LitRPG、修仙武侠等）按意翻译为地道英文、
  去除英文机翻腔/AI 味、校验网文专有术语避坑、撰写出海简介（Synopsis），
  或按 Webnovel 官方签约标准与多视角审稿清单体检章节。
---

# Webnovel EN Translate: 中文网文出海英译、去 AI 味与签约审稿

本 Skill 整合了**两步按意翻译法**、**英文去 AI 味编辑规则与模式库**、**中文网文/系统流权威术语表与避坑指南**，以及 **Webnovel 官方签约审核标准与多视角审稿清单**。

## 适用场景

- 将中文网文章节翻译为地道、有网感的英文（非逐字机翻）
- 对已有英文译稿进行**去 AI 味（Humanize）**改写与节奏润色
- 统一都市系统流、爽文、修仙/武侠等专有术语，避开直译陷阱（如积分 ≠ integral、副本 ≠ copy）
- 撰写或体检 Webnovel 签约用的 **Synopsis（简介）** 与 **Story Outline（大纲）**
- 按 Webnovel 编辑六维标准与多视角审稿清单评估英文出海章节

## 核心参考文档（按需读取）

- 去 AI 味规则、词表与两步翻译法：[de-ai-rules.md](./references/de-ai-rules.md)
- 网文英译术语表与系统词避坑：[glossary.md](./references/glossary.md)
- 海外向开篇与黄金三章模板：[opening-templates.md](./references/opening-templates.md)
- Webnovel 签约标准与审稿清单：[webnovel-review.md](./references/webnovel-review.md)
- 连贯性与设定库模板（Story Bible）：[story-bible.md](./references/story-bible.md)

---

## 标准四步工作流

### Step 1：明确上下文与改动幅度（先定锚，再动笔）

动手前先确认 5 个要素（用户未说明时采用默认出海网文设定）：
1. **目标读者与平台**：默认 Webnovel / 英文网文连载读者（手机竖屏阅读、快节奏、强情绪）。
2. **改动幅度**：
   - `轻改`：只修语法、错词与术语错误，尽量不动句式。
   - `中改`（默认）：可重排语序、拆长句、去机翻腔与 AI 词，保持剧情与事实 100% 不变。
   - `重写`：按意思重构英文表达（Translate by meaning, not sentence-by-sentence），保留全部事实、爽点与人物声音。
3. **术语表**：先读取 [glossary.md](./references/glossary.md)，锁定本书核心人名、系统面板、货币、境界与高频网文词。
4. **禁止事项**：不增删原文事实与数字；不加戏说教；不擅自弱化爽点或改写人设。
5. **输出格式**：默认输出最终英文正文 + 关键改动/术语取舍说明表（方便作者快速核对）。

### Step 2：两步按意翻译（先忠实，再地道）

严禁一步到位直接“翻得地道”（容易丢细节或产生 AI 套话），严格分两步：
1. **第一轮（忠实直译 / Meaning Pass）**：
   - 完整还原原文信息、动作因果、潜台词、对话语气与系统提示。
   - 遇到中文成语、网络梗、公文/书面骨架，先剥离字面壳子，提取**真实意图与情绪**。
2. **第二轮（英语母语重构 / Native Flow Pass）**：
   - **按意思翻译而非逐句对应**：合并零碎流水句，拆分中文超长复句，用英语自然的主动语态和动作动词重述。
   - 对话必须口语化、有区分度（符合角色身份），绝不翻译成书面语。
   - 系统提示（HUD / Notifications）统一采用英文 LitRPG / 游戏界面惯例（短促、清晰、用 `[...]` 或规范面板格式）。

### Step 3：去 AI 味多轮扫描（Humanize Pass）

读取 [de-ai-rules.md](./references/de-ai-rules.md)，对英文稿执行强制扫描与清理：
1. **清剿高频 AI 词**：`delve`, `tapestry`, `landscape`, `testament`, `underscore`, `showcase`, `pivotal`, `vibrant`, `foster`, `garner`, `intricate`, `interplay`, `quietly`, `serves as`, `boasts` 等一律换成具体平实的词。
2. **干掉典型 AI 句式**：
   - 禁用滥用破折号（`—` / `–`），改为句号、逗号或重写。
   - 干掉“Not just X, but Y / not merely... but...”虚空打靶句式，直接说重点。
   - 干掉结尾 `-ing` 浅层总结（`..., highlighting / symbolizing / ensuring...`）。
   - 打破三段式排比（Forced triples）与对称清单结构。
   - 删掉假坦诚开头（`Honestly?`, `Here's the thing`）与空洞正能量结尾。
3. **制造节奏起伏（Burstiness）**：刻意混搭 3–5 词的短句（打脸/反转/情绪冲击）与 15–25 词的长句（场景铺垫），避免句长平均。
4. **朗读检验**：默读一遍，卡顿、书面、像说明书或客服的句子立刻改回人话。

### Step 4：术语校验 & 出海签约体检

1. **术语避坑复核**（见 [glossary.md](./references/glossary.md)）：
   - 确认没有把 `积分` 译成 `integral`（应为 `Points`）、`副本` 译成 `copy`（应为 `Dungeon` / `Instance`）、`工作台` 译成 `workdesk`（应为 `Crafting Bench`）等机翻硬伤。
   - 全文同一专有名词拼写与大小写 100% 统一。
2. **签约、开篇与留存自检**（当用户要求审稿、写简介、改写前 6 章或准备投稿 Webnovel 时，读取 [opening-templates.md](./references/opening-templates.md) 与 [webnovel-review.md](./references/webnovel-review.md)）：
   - 对前 3–6 章核对「8 秒/前 3 屏钩子」「第一章三张牌」「黄金三章四问」与「前 6 章钩子公式」。
   - 按 Webnovel 编辑 Roy 六维标准（开篇钩子、剧情、节奏、更新稳定性、人物、简介封面 + 商业潜力）打分挑刺。
   - 检查 Synopsis（给读者的电梯演讲）与 Story Outline（给编辑的故事大纲）是否严格区分。

---

## 交付规范

- **翻译/润色任务**：先给干净可直接发布的英文正文，再附一张精简的 **改动与术语表**（列出最关键的 3–8 处取舍：原文 → 译文 → 理由）。
- **审稿/简介体检任务**：直接指出劝退点与商业潜力短板，给出可直接替换的改写方案，不空泛夸奖。
