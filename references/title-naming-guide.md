# Webnovel 书名与章节标题命名指南（Book & Chapter Title Guide）

在 Webnovel / Inkstone 上，**书名决定列表点击率（CTR）**，**章节标题决定目录留存与付费章解锁率（Coin Unlock Rate）**。两者都是极易暴露 AI 味、也最容易低成本提转化的门面。

---

## 一、书名工程（Book Title Engineering）

### 1. 硬规格与手机截断法则
- **总长度**：**70 字符以内都正常**。2026-12 实测榜上 60 本男频书：9–70 字符，中间值约 50，有 40 本超过 42 字符。长不是问题，前半句说不清才是问题。
- **常见写法**（同一批 60 本）：38 本用 I / My，28 本带冒号，14 本带 System，9 本带 10,000x 这类倍数。这说明大家怎么写，不说明这么写就会上榜；`title_check.py` 的分数和票数几乎没有关系，只当检查清单用。
- **42 字符手机截断线**：Webnovel 手机信息流与榜单缩略位通常在 **38–45 字符** 处截断（变 `...`）。**核心题材词、金手指或关系冲突必须出现在前 4–5 个词内**。
- **拒绝日轻式长句书名**：除非纯搞笑恶搞文，否则不要写 15+ 词的 *That Time I Was Reincarnated As...*，欧美读者会觉得廉价或看不全重点。
- **英文 Title Case 规范**：
  - 首词、尾词、冒号 `:` 后的首词，以及所有实词（名词、动词、形容词、副词、代词）**首字母大写**。
  - 短冠词、并列连词、短介词（`a, an, the, and, but, or, nor, of, in, to, for, on, at, by, as`）在句中**小写**。
  - 例：`Nine Keys and Twenty-Two Doors`（`and` 小写，`Twenty-Two` 连字符两侧实词大写）。

### 2. 男频（ML）五大高转化书名公式
| 公式 | 结构 | 示例 |
| :--- | :--- | :--- |
| **A. 系统/机制直给** | `My [Unique Modifier] System` / `[Core Mechanic] System` | *My Vampire System*, *100x Crit Fishing System* |
| **B. 身份反差 + 外挂** | `[Low/Mundane Job], [Apex Twist]` | *Night Janitor, Max-Level Mage* |
| **C. 动作条件 + 离谱收益** | `Every [Small Action] Returns [Huge Payoff]` | *Every Fish I Catch Comes Back as Gold* |
| **D. 职业/阶级重塑** | `The [Modifier] [Profession/Class]` | *Back Alley Apothecary*, *SSS-Rank Janitor* |
| **E. 冷幽默/具体锚点** | 具体物件或反常识短语（适合偏写实/口碑流） | *Lost and Found*, *Dungeon Maintenance for Beginners* |

### 3. 女频（FL）五大高转化书名公式
| 公式 | 结构 | 示例 |
| :--- | :--- | :--- |
| **A. 狼人宿命反差** | `Rejected by the [Alpha], Claimed by the [Lycan King]` | *Rejected by the Alpha, Claimed by the Lycan King* |
| **B. 身份所属 + 关系钩子** | `The [Alpha/Billionaire/CEO]'s [Modifier] [Wife/Mate/Bride]` | *The Alpha's Rejected Mate*, *The Billionaire's Contract Wife* |
| **C. 离婚/止损火葬场** | `After the Divorce, [Ex's Regret / Her True Identity]` | *After the Divorce, My Ex-Husband Begged on His Knees* |
| **D. 重生复仇/掉马** | `Reborn to Ruin [Target]` / `The Divorced Wife Is a [Hidden Role]` | *The Billionaire's Ex-Wife Is a Hidden Heiress* |
| **E. 契约/强张力关系** | `Married to [Dangerous Role]` / `Taming the [Ruthless ML]` | *Married to My Sworn Enemy* |

### 4. AI 味 / 扑街书名黑名单（严禁使用）
AI 模型最爱生成看似文艺、实则**零题材信息量**的抽象书名，读者在榜单上一秒划走：
- **禁用骨架**：`Echoes of [X]`, `Shadows of [X]`, `Whispers of [X]`, `Threads of [X]`, `Chronicles of [X]`, `Symphony of [X]`, `Tapestry of [X]`, `A [Noun] of [Noun] and [Noun]`。
- **禁用空洞词**：`Destiny`, `Fate`, `Awakening`（无具体前缀时）, `Twilight`, `Horizon`, `Eternity`, `Unbound`（单独做抽象尾词时）。

---

## 二、章节标题命名工程（Chapter Title Craft）

Webnovel 的付费章节列表（Locked Chapters）只展示章节号和章节标题。**付费墙后的每一个章节标题，都是说服读者花币解锁下一章的钩子。**

### 1. 六种高水平章节命名法（推荐轮换使用）
1. **具体物件或精确数字（Concrete Object / Exact Number）**
   - 直接用本章最关键的道具、金额、账目或门牌号命名，读者必须点进去才知道这个数字意味着什么。
   - 例：`Nine Keys and Twenty-Two Doors`、`Four Stitches`、`Row 14, Seat B`、`Half a Sandwich`。
2. **截一句短台词（Dialogue / Quote Hook）**
   - 挑本章最有张力或最反常的一句短话（3–6 词）。
   - 例：`"Keep the Change"`、`"You're Not on the List"`、`"Say It to His Face"`。
3. **系统弹窗 / 档案 / 账单头（In-Universe Document / System Log）**
   - 把世界观里的通知、税表、订单号直接当标题。
   - 例：`Final Notice`、`[Quest Failed: 0/3]`、`Ticket #4471`、`Shift Report, 2:15 a.m.`。
4. **冷幽默与反讽（Dry Wit / Understated Irony）**
   - 表面正经或轻描淡写，实则暗藏打脸或危机。
   - 例：`Employee of the Month`（实为背锅）、`Some Assembly Required`、`A Suboptimal Decision`。
5. **冲突预热（Confrontation Teaser，适合高潮章与付费卡点章）**
   - 只亮出“要开战/要摊牌了”，绝不亮出输赢结果。
   - 例：`Sign the Papers`、`The Hearing`、`Best of Three`、`The Auction Begins`。
6. **单实词定调（Single Concrete Word）**
   - 偶尔用 1 个有分量的具体词换节奏（每 15–20 章最多 1–2 次）。
   - 例：`Foreclosed`、`Leverage`、`Severance`（禁抽象词 `Darkness`、`Pain`、`Fate`）。

### 2. 章节标题 5 大死穴（`title_check.py` 自动拦截）
1. **AI 算命饼干腔（AI Fortune-Cookie Clichés）**
   - 严禁：`A New Beginning`, `The Calm Before the Storm`, `Echoes of the Past`, `Shadows Gathering`, `Whispers in the Dark`, `A Glimmer of Hope`, `Turning Point`, `Crossing the Threshold`, `Tides of Fate`, `Unforeseen Consequences`, `Picking Up the Pieces`, `Into the Unknown`。
2. **剧透本章结果（Spoiler Titles）**
   - 严禁：`Dale Gets Fired`, `Winning the Lawsuit`, `The Villain Dies`, `She Forgives Him`, ` Problem Solved`。一旦标题剧透了结局，付费解锁率直接腰斩——改成冲突动作（如 `The Hearing`），不写结果。
3. **连续同构疲劳（Monotonous Pattern Streak）**
   - 避免连续 4 章以上全是 `The + 单名词`（`The Garage`, `The Bike`, `The Tax`, `The Contract`），要有长短和结构交替。
4. **序号重复与句末句号**
   - Inkstone 编辑器有专门的章节号位置或自动前缀，标题正文不要出现 `Chapter 5: Chapter 5`；英文标题末尾不加句号 `.`（问号 `?` 和感叹号 `!` 除外）。
5. **Title Case 大小写不规范**
   - 不要全小写，也不要把句中的 `Of / The / And / In / To` 大写。
