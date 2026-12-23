# Webnovel 书名、标签、简介与编辑大纲填空模板

直接用于 Inkstone 建书与签约申请表，严格区分 **给读者的 Synopsis** 和 **给编辑的 Story Outline**。

写进书的 `pitch-pack.md`，然后跑 `webnovel.py submit <书>`：它会逐项查字数、占位符、和大纲重复，合格后打包成可以直接复制的投稿包。官方编辑说过认得出没改过的 AI 文案，所以**简介和申请表都要用自己的话改一遍再贴**（出处见 [official-rules.md](./official-rules.md)）。

---

## 一、爆款英文书名公式（都市系统 / 神豪 / 爽文）

原则：**绝不文艺抽象，一眼看懂题材 + 金手指 + 爽点预期**。

- **公式 A（金手指 + 核心机制）**：`[Core Cheat]: [Absurd Multiplier / Trigger]`
  - 例：`10,000x Tip Rebate: I Became a Trillionaire Overnight`
- **公式 B（反差身份 + 逆袭钩子）**：`From [Low Status] to [Apex Status] with [System Name]`
  - 例：`From Broke Delivery Rider to Hidden Billionaire: The Rebate System`
- **公式 C（极短钩子句）**：`My [System/Cheat] Pays Me [X] Whenever [Action]`
  - 例：`Every Tip I Give Returns Ten Thousand Times`

### 常用高转化 Tags（按题材选 5–8 个核心标签）
- 都市系统/神豪：`System`, `Urban`, `Billionaire`, `Face-Slapping`, `Weak to Strong`, `Modern`, `Rags to Riches`, `Overpowered`, `Slice of Life`, `Romance`

---

## 二、3 段式 Synopsis（简介）填空模板 — 给读者看

> 电梯演讲（Elevator Pitch），**1,000–1,500 字符**（大约 170–260 个英文词，官方要求），短段落，绝不剧透结局。

```text
[Hook / Predicament — 1–2 句抛出主角惨状、背叛或屈辱]
Dumped by his girlfriend for a rich heir and humiliated at a five-star hotel, [MC Name] had less than $20 left to his name.

[Golden Finger / Twist — 2–3 句亮出系统机制与爽点规则]
Then the [System Name] bound itself to him.
[Rule 1: e.g., Every dollar he tips or spends on designated targets returns 10,000x to his account.]
[Rule 2 / Twist or Cost: e.g., The catch? He can only trigger the multiplier on specific people—and the clock is ticking.]

[Escalation & Stakes — 2 句拉高期待 + 一句强钩子收尾]
A $100 tip? Instant million. A luxury car? Pocket change.
When the people who trampled on him come crawling back, [MC Name] only smiles: "Sorry, my money only buys what I want—not you."
```

---

## 三、Inkstone 签约申请表官方实测字段模板 — 给编辑看（Contract Application Form）

> **实测 Inkstone `/contracts` 弹窗共 7 个字段（3 个长文本框上限均为 `3,500` 字符）**：
> 1. **`Email`**（必填，由作者本人填写，不代填）
> 2. **`Story outline`**（上限 3,500 字符）
> 3. **`Main character`**（上限 3,500 字符）
> 4. **`Book's wow-factor`**（上限 3,500 字符）
> 5. **`Release frequency`**（下拉框，选你真能做到的；官方建议每天更新）
> 6. **`Estimated length`**（下拉框，选你真打算写的长度；官方说成功的书多半超过 500 章）
> 7. **`Have you posted it on other platforms?`**（单选，**照实选**；签的是独家，发过别处就先弄清楚能不能下架）
>
> **编辑硬性要求**：
> 1. **严禁把 Synopsis 复制粘贴到 `Story outline` 栏**。
> 2. **严禁写 `MC / FL / ML` 占位符**，全程必须写角色真名。
> 3. 编辑每天审几百份表、平均 **60 秒扫完一份**，必须用分点结构，切忌堆砌大段散文。

```markdown
### Field 1: Email
[Leave blank for author to input manually]

### Field 2: Story outline (Max 3,500 chars)
Logline: [Real Name], a [starting identity], faces [initial crisis] and awakens [System/Cheat], escalating from [local conflict] to [larger stakes].

Setting & System Rules:
- Setting: [Concise modern/fantasy backdrop—only what drives conflict.]
- Core System Rules: [Clear trigger, multiplier/progression rules, and hard limits/costs.]

Chronological Plot Arcs (Full Spoilers for Editors):
- Phase 1 — Inciting Incident & Early Setup (Ch.1–30): [Crisis → System awakening → First public payoff → Local arc climax.]
- Phase 2 — Rising Action & Paywall Arc (Ch.31–100): [Entering larger stage → Major rival/faction escalation → System upgrade → Paywall climax.]
- Phase 3 — Mid-Game Climax & Ending Direction (Ch.100+): [Core mystery/identity reveal → Final confrontation → Satisfying structural destination.]

### Field 3: Main character (Max 3,500 chars — Real Names Only)
- [Protagonist Real Name] (Age: XX) — [Identity/Role]. Personality: [Pragmatic, sharp, etc.]. Core Goal: [Immediate goal + long-term goal].
- [Main Antagonist Real Name] (Age: XX) — [Identity/Role & why they clash with protagonist].
- [Key Ally / Love Interest Real Name] (Age: XX) — [Dynamic & emotional hook].

### Field 4: Book's wow-factor (Max 3,500 chars)
- Hook & Fresh Twist: [Proven trope + fresh twist in 1–2 punchy sentences.]
- Retention Engine: [How rewards, relationships, and face-slapping escalate without getting repetitive.]
- Update Commitment: [e.g., one chapter a day (1,500–2,000 words), outline of the first two volumes ready. Only promise what you can keep.]

### Field 5–7: Dropdowns & Radio
- Release frequency: [what you can really keep up]
- Estimated length: [what you really plan]
- Have you posted it on other platforms?: [the truth]
```

---

## 四、Inkstone 签约申请表“满分填写” 6 条铁律

1. **什么时候申请**：官方门槛是满 **12,000 词**，只写三四章别交。多攒几章再申更稳（经验，没有官方数据），因为**审核期间（7 个工作日到两周）至少每两天要更新一次**，断更会影响结果。
2. **大纲绝不对编辑藏剧透**：不要像简介一样卖关子，必须把核心反转、系统升级路线、每卷 Boss 和结局方向全部摊开，证明故事不会写到 20 章就卡壳。
3. **主角写“动机 + 缺陷 + 主动性”**：不水身高体重和流水账履历，也不写被动挨打的苦情受害者；写清主角最迫切的目标、真实弱点，以及金手指如何驱动他主动出击。
4. **Wow Factor 当 30 秒投资路演写**：严禁留白或写空话（如 *"My book is interesting with good grammar"*），必须用 **「爆款老套路 + 反差新玩法」** 一句话打穿卖点。
5. **用极简直白的英文**：拒绝“莎士比亚腔”和 ChatGPT 华丽套话（`delve / tapestry / opulence`），分点加粗，让每天看几百份表的编辑 60 秒看懂。
6. **提交前先扫正文门面**：确认手机竖屏排版（**1–3 句一段**），前 3–5 章无大段世界观科普与基础语法硬伤。

---

## 五、Inkstone 申请表官方规则补充

- **审核通常约 7 个工作日，最长 2 周**；第 1 周后台可能弹出 `continue applying` 提示，不要乱点，等结果。
- **编辑不负责润色文案**，申请表要自己写干净。
- **结果区分**：`Rejected`（本书可能永久不能再申）与 `Declined`（可修改后重申；原封不动重新提交会被系统自动拒）。
- **他站发布如实填写**（Don't lie）：书在别的平台发过就照实写。
- **Outline 写法**：只写推动主线的关键节点；用**第三人称现在时**；不写对话。
- **角色栏**：最多 4 人；禁止 `MC / FL / ML` 占位；不要堆外貌，写身份、动机、和主角的关系。
- **Wow Factor**：1–3 条，每条一句话。

## 六、简介（Synopsis）官方规格

- 长度 **1,000–1,500 字符**（大约 170–260 词），正文摘录不算。
- **折叠前 3 行**决定点击，最抓人的放最前面。
- 开头写 **"一个人 + 一个具体困境"**，禁止 `In a world where...` 式开头。
- 删营销泡沫词：`epic`, `thrilling`, `unforgettable journey`, `must-read`。
- 女频必须交代 **Love Interest 是谁、两人什么关系**。
- **第 1 章不能依赖简介**：没看简介的读者也要看得懂。
- 花哨金句、作者感言放到签约后的 **Author's Words**，不塞进简介。

## 七、男 / 女频实榜书名公式与 Tags

**男频**
- `[Cheat/System]: [Absurd Result]` — e.g. *Infinite Rebate System: Every Tip Returns 10,000x*
- `I [Unusual Action] and [Huge Payoff]` — e.g. *I Tipped a Beggar and Became a Billionaire*
- `[Rank] [Class] [Twist]` — e.g. *SSS-Rank Delivery Rider*
- 常用 Tags：`System`, `Urban`, `Billionaire`, `Weak to Strong`, `Face-Slapping`, `Overpowered`, `LitRPG`, `Cultivation`, `No Harem / Harem`

**女频**
- `[Relationship Status] [Twist]` — e.g. *Rejected by the Alpha, Claimed by the Lycan King*
- `The [Role]'s [Regret/Revenge]` — e.g. *The Billionaire's Divorced Wife Is a Hidden Heiress*
- `After [Event], [Twist]` — e.g. *After the Divorce, My Ex-Husband Begged on His Knees*
- 常用 Tags：`Werewolf`, `Alpha`, `Luna`, `CEO`, `Billionaire`, `Revenge`, `Second Chance`, `Rejected Mate`, `Contract Marriage`, `Possessive`

## 八、章节标题公式（不剧透）

- 抛问题：*Who Paid the Bill?*
- 用物件：*Eleven Dollars and Thirty-Eight Cents*
- 截一句台词：*"Keep the Change"*
- 反差：*The Richest Delivery Rider in Queens*

禁止在标题里写出本章反转结果（如 *Kyle Gets Fired*）。

## 九、四件套一致性自检

书名、封面、简介、第 1 章要讲同一个故事：
- [ ] 书名的卖点在简介前 3 行出现
- [ ] 封面画的是书名说的题材
- [ ] 简介承诺的冲突在第 1–3 章兑现
- [ ] 后宫/慢热/无敌流等预期标清楚，不骗读者

## 十、增长与互动文案

**文末 Author's Note（每章 1 句，别长）**
```text
If Nate's 10,000x tip made you grin, toss a Power Stone his way. Tomorrow, the landlord finds out.
```

**Mass Release（爆更）公告**
```text
MASS RELEASE: 5 chapters tonight!
We hit [X] Power Stones. As promised, Kyle's downfall starts NOW.
Next goal: [Y] stones = another 3 chapters this weekend.
```

**Power Stone 冲榜活动**
```text
We're [X] stones away from the Top 10 in Urban!
Every 100 stones this week = 1 bonus chapter.
```

**TikTok / YouTube Shorts 30 秒推书脚本**
```text
[0–3s 钩子字幕] He gave his last $11 to a stranger.
[3–10s 困境] Broke delivery rider. Banned by the app. Rent due tomorrow.
[10–20s 金手指] Then a system pinged: "Tip returned x10,000."
[20–27s 爽点] The landlord who mocked him? Now begging.
[27–30s CTA] Read [Book Title] on Webnovel. Link in bio.
```
