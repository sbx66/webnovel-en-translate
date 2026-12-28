# 去 AI 味改写规则与两步翻译法

整合自：`humanize-writing` 编辑法、按意翻译法（Maisa Korhonen）、8 条去 AI 腔编辑规则（LearnAIMindset）、中英文 `humanizer` skill（blader/humanizer × 中文三毒体系）、两步翻译法（Biegao）。

---

## 一、两步翻译法（先忠实，再顺口）

核心原则：**按意思翻译，而不是逐句逐字对应**。

### 决定译文像不像人写的 5 个要素
| 要素 | 不写会怎样 | 写法示例 |
| :--- | :--- | :--- |
| 读者与场合 | 语气不是太硬就是太软 | 面向 Webnovel 英语网文读者的都市系统爽文连载 |
| 改动幅度 | 要么只改错字，要么面目全非 | 中改：可调整语序、拆长句、换重复词，不改事实与爽点 |
| 术语和专名 | 同一个词前后译法不一致 | 附本书术语表（见 `glossary.md`） |
| 禁止事项 | 加戏、删细节、堆套话 | 不增加原文没有的事实，不用 AI 高频套词 |
| 输出格式 | 混着解释和正文，没法直接用 | 先输出纯净译文，再附 5 处关键改动对照表 |

### 两步操作流程
1. **第一步（忠实版）**：把中文的意思、逻辑因果、人物情绪和细节完整翻出来，不遗漏、不脑补。
2. **第二步（母语重构版）**：抛开中文语序外壳，问自己“如果一个英语母语网文作者写这个场景，会怎么说？”——拆掉中文流水句，用具体动词代替抽象名词，把潜台词自然融进对话和动作里。

---

## 二、8 条去 AI 腔编辑规则

1. **打破对称结构（Break up symmetrical structures）**：不要每段行数雷同、不要强行凑排比或三连项（合并、拆分或删掉多余项）。
2. **替换空洞连接词（Replace empty connectors）**：删掉 `Furthermore`, `Moreover`, `In addition`, `Consequently`, `It is worth noting that`，直接用动作和因果衔接。
3. **加入具体细节（Add concrete details）**：用具体动作、数字、声音、物件替代抽象形容词（“大幅提升”不如具体数字，“很穷”不如鞋底的胶带）。情绪不归这条管，见第八节第 4 层。
4. **保留鲜明立场与情绪（Keep a real voice / opinion）**：去掉中立、圆滑、面面俱到的“老师讲课腔”，人物和叙述者要有偏见、有脾气、有失控感。
5. **拉大句长波动（Vary sentence length）**：刻意把 3–5 词的极短句（制造冲击与打脸节奏）和 20–25 词的长句混搭。
6. **恰当使用日常口语（Use everyday language selectively）**：用 `is / has / got / said` 替代 `serves as / boasts / acquired / remarked`。
7. **不装全知与假深刻（Acknowledge limits / cut fake depth）**：删掉强行升华的哲理句和“仿佛在诉说着某种宿命”式的伪深刻。
8. **出声朗读检验（Read out loud）**：读起来拗口、像书面报告或需要一口气念完的句子，立刻切短重写。

---

## 三、英文 AI 模式黑名单（Humanizer 扫描清单）

交付前逐项排查并替换：

- **高频 AI 词（一律换平实词）**：
  `delve`, `tapestry`, `landscape` (抽象用法), `testament`, `underscore`, `showcase`, `pivotal`, `crucial`, `vital`, `vibrant`, `foster`, `garner`, `intricate`, `interplay`, `key` (形容词), `quietly`, `groundbreaking`, `breathtaking`, `stunning`, `renowned`
- **回避 is / are 的装腔动词**：
  `serves as`, `stands as`, `boasts`, `features`, `marks a shift` → 直接改回 `is`, `has`, `was`。
- **句尾 `-ing` 浅层总结**：
  `..., highlighting...`, `..., symbolizing...`, `..., ensuring...`, `..., showcasing...` → 直接删掉或拆成具体动作句。
- **Not X, but Y 句式滥用（对应中文「不是A而是B」三毒）**：
  - *毒 1 假靶子*：否定没人提出过的观点 → 删前半句，直接说 B。
  - *毒 2 同义反复*：A 和 B 是同一件事 → 合并成一句。
  - *毒 3 硬凑转折*：删掉句式后意思没损失 → 直接删。
- **强行三连（Forced triples）**：
  `innovation, inspiration, and insight` → 改成两项或一句大白话。
- **同义词轮换（Synonym cycling）**：
  同一段里反复把主角换称呼 `The young man... The protagonist... The figure...` → 统一用名字或 `he`。
- **假坦诚/播客腔**：
  `Honestly?`, `Here's the thing`, `Let's be honest`, `Let's dive in` → 全删。
- **填充废话**：
  `In order to` → `To`；`Due to the fact that` → `Because`；`It is important to note that` → 删。
- **标点禁令**：
  - 英文 `—`（em dash）和 `–`（en dash）严格限制/禁用，优先改用句号、逗号或重写句子。
  - 删掉散文里的装饰性加粗和 `- **Label:** ...` 列表体。
  - 开头和结尾不要用模板化套话，**结尾落在最后一个具体动作或钩子上**。

---

## 四、网文深层去 AI 味 5 条狠招（海外/国内一线作者实战）

1. **砍掉“思维回声”（Thought-Looping）**：AI 爱把同一个情绪换着花样连说三遍（如“一阵恐惧袭来 + 他知道一切变了 + 这种认知压在胸口”）。**直接删掉后两句**，相信读者看一遍就懂。
2. **清理“过滤词”（Filter Words）**：删掉 `he felt / she saw / they realized / he heard`（中文“他感到 / 他看到 / 他意识到”），去掉主语过滤层，直接把画面和物理动作砸到读者脸上。
3. **给对话加“毛刺与潜台词”**：AI 对话太有礼貌、语法太完美、总是严丝合缝回答问题。刻意加入**打断、回避、答非所问、半截话**，以及“嘴上说没事、动作却露馅”的反差。
4. **华丽形容词换成具体的东西，但别改成堆气味和体感**：`gleaming / majestic / shimmering / palpable` 换成看得见的物件（贴胶带的手机、磨歪的鞋跟），一个场景一两个就够。气味和身体反应 AI 写得比真人多得多（数据见第八节第 4 层），能不用就不用。
5. **三遍法流水线（绝不指望一遍出终稿）**：
   - 第一遍（铺节拍）：只按细纲铺开动作与对话。
   - 第二遍（削骨）：专门删副词、删过滤词、删 `-ing` 堆砌和段尾总结升华。
   - 第三遍（注魂）：出声朗读，把所有像“念教科书”的句子改成口头讲故事的人话。

---

## 五、去 AI 味 5 条保留红线（改稿时绝不能动）

1. **引号内台词与所有数值**：台词意思、金额、等级、倍率、时间、距离一个都不能改。
2. **专有名词**：人名、地名、组织名、系统/技能名按术语表，不许同义替换。
3. **逻辑确定性**：原文说"一定"不能改成"可能"，说"可能"不能改成"一定"。
4. **剧情信息差**：谁知道什么、谁不知道什么，改写后必须一致；不许提前泄露伏笔。
5. **情绪强度**：愤怒不能改成不满，崩溃不能改成难过；只换表达方式，不降档。

## 六、小说专属 4 大 AI 病

1. **时态/视角乱跳**：过去时里突然冒出现在时；第三人称限知突然知道别人心里想什么。
2. **假爽短句**：连着三四个碎句硬造气势（"He stood. He smiled. He won."），内容平淡只靠句式撑。
3. **换词强迫症**：同一个人一段里换四种叫法（Owen / the young man / the mechanic / our protagonist）。统一用名字或代词。
4. **意义注水**：给普通动作强行加意义（"a gesture that spoke volumes about the bond they shared"）。删掉。

## 七、2026 新版 AI 味特征（小说专用，2026-12 网络调研）

> 2026 年起破折号和 `delve` 作为 AI 标志在减弱（新模型已少用），**句式结构**才是最稳定的识别信号。单个命中不等于 AI，要看密度和组合。

**句式（qa_check.py 已自动扫描）**
- 倒数否定：`Not X. Not Y. Just Z.`
- 自问自答：`The answer? Silence.` / `The worst part? He knew.`
- 原因反转：`not because X, but because Y`
- 连续三连排比（tricolon）、同一个比喻反复使用

**套话词（qa_check.py 已加入词表）**
- 装深沉副词：`quietly`, `deeply`, `fundamentally`, `remarkably`, `plainly`
- 空心名词/动词：`navigate`, `journey`（泛用）, `grounded`, `genuine`, `at its core`, `speaks to`, `carries weight`, `let that sink in`, `sit with`, `that landed`

**套路身体语言（命中即替换成本角色独有的动作）**
- `jaw worked`, `throat tightened`, `said thickly`, `a wet laugh`, `with two fingers`, 捂嘴哭、膝盖咔响、胸口发紧、屏住呼吸、出冷汗、动不动写气味

**AI 高频名字（起名避开；qa_check.py 会提示）**
- 人名：Elara, Lyra, Mira, Mara, Maren, Calder, Voss, Holloway, Hale, Ashby, Pell, Okafor
- 地名/组织：Raven- 开头（Ravensmoor）、Ironhaven、The Northern Reaches、The Council

**剧情层 AI 病**：见第十一节，换词治不好。

## 八、四层模型：为什么换完词还是像 AI

> 黑名单词全换掉，读起来仍然像 AI，是因为 AI 味的根源不在用词，而在两件事：
> 1. **概率平均（过度顺滑）**：模型总挑最安全、最常见的接续，每句都对，但整体黏腻空洞。
> 2. **决策缺席（不敢留白）**：真人写作有偏见、有盲区、会省略、会不对称；AI 怕读者看不懂，于是拼命解释、对称排比、替读者总结。
>
> 所以要按 **词表 → 句式 → 节奏 → 叙事信息密度** 四层一起改。词表只占约 20% 的分量。

### 第 1 层：标点与表层词（约 20%）
- **破折号**：重点抓双向夹心式 `— like this —`（`dash_sandwich`）。改成逗号、句号或括号，或干脆拆成两句。
- **装腔虚词和清嗓子句**：`delve / pivotal / robust / seamless / leverage`、`It's important to note that…`，见第三节黑名单。

### 第 2 层：句式骨架（比单词致命）
| 句式 | 例子 | 脚本字段 | 改法 |
| :--- | :--- | :--- | :--- |
| 先否后立 | It's not X, it's Y / X isn't just Y, it's Z | `contrast_framing` | 直接说 Y；真人一周用一次，AI 一段一次 |
| 镜像对称句 | One builds a business. The other builds a graveyard. | `mirrored_sentences` | 打破对仗，只保留一边并写具体 |
| 强行三连 | brave, loyal, and kind | `tricolon_overuse` | 1 个带画面的具体例子胜过 3 个对称抽象词 |
| 自夸洞察 | That's the real unlock. / What happened next would change everything. | `announced_insight` | 删掉，让事件本身说话 |
| 连接词开头 | Then, / Immediately, / Meanwhile, / However, | `connector_overuse` | 删掉 70%，靠动作切换和场景硬切衔接（中文"于是、随后、紧接着"直译过来最常见） |

### 第 3 层：节拍器节奏
- 连续多句都落在 15–25 词，匀速像节拍器（`metronome_rhythm`：连续 6 句旁白都在这个区间就报）。换词治不好，必须打碎句长。
- 撞击时用 3–5 词短句，铺垫时用 20 词以上长句，**允许段落长度极度不对称**。
- 注意别矫枉过正：连续 4 个碎句会触发"假爽短句"（`fake_punchy_runs`）。

### 第 4 层：视角抽离感（叙事信息密度）
- AI 默认站在上帝视角冷静评判。小说要把文字按在 POV 角色的**偏见和感官盲区**里：角色看不见背后的表情，情绪上头时不会冷静分析自己"既愤怒又委屈"。
- **情绪怎么写：动作、直说、藏着不说，三种轮着用。** 以前的版本要求“情绪只写动作”，这是错的，动作写满了反而更像 AI。[StoryScope](https://arxiv.org/abs/2604.03136) 比较了约 6 万篇短篇小说（不是连载，当参考）：

| 写法 | AI 写的故事里出现 | 人写的故事里出现 |
| :--- | :--- | :--- |
| 用身体感觉表示情绪（胸口发紧、手心出汗） | 81% | 38% |
| 写气味 | 82% | 57% |
| 直接说出情绪（He was afraid.） | 8% | 29% |

  官方写作指南也说展示和直说要搭配（见 [official-rules.md](./official-rules.md)）。所以：

| 情况 | 怎么写 | 例子 |
| :--- | :--- | :--- |
| 关键时刻、节奏快 | 直说，越短越好 | He was scared. |
| 人物不愿承认 | 藏着，写他避开什么 | "How's your mother?" he said, and folded the bill again. |
| 这个动作只有他会做 | 写动作 | He counted the ridges in the floor mat. Fourteen. |
| 套话标签：a mix of anger and grief / a flicker of doubt crossed his face / the air was thick with tension | 删掉，或换成上面三种之一 | He read the last line twice. / Nobody reached for the bill. |

  一章里同一种用了三次以上就换。胸口、喉咙、呼吸、下巴、冷汗一章最多一次（`body_reactions` 会标出来）。

- **NPC 空动作**：走进来、拿起文件、看窗外、坐下思考，全是没信息量的镜头记录。每个动作都要泄露点什么：谨慎、悬念或抉择。
  - ✅ He pushed the door halfway and left the light off. The car was still parked downstairs. He flipped to the signature page, then closed the file.
- **审计员式对话**：`"Are you still thinking about it?" "I've let it go."` 把潜台词直接念出来了。改成答非所问、话说一半、绕开关键词（聊出差、聊旧外套）。
- **全员同腔**：混混、总裁、老道士说话都一样温吞完整。拉开句长、口癖、打断别人、粗话和书面语的比例；跑 `voice_check.py` 验证。

### Translate 模式专属：中文原稿的 4 个重灾区
中文原稿里这些问题会被原样直译成英文 AI 味，**翻译前就要砍**：
1. **过度解释情绪**："内心非常复杂""空气中弥漫着压抑""眼神闪过一丝……" → 译成动作，或直接删。
2. **连接词流水线**："于是、随后、紧接着、因此、同时、仿佛、不禁、然而" → 大部分不译。
3. **NPC 空动作 + 审计员对话** → 压缩或改成有信息增量的动作，对话保留潜台词。
4. **四字格 / 排比堆砌** → 不要逐个对译成三连形容词，挑最有画面的一个。

## 九、活人感工作流（中英通用，写作和改稿都按这个顺序）

1. **动笔前先做决策（源头减味）**：模糊指令必出 AI 味。写前给死这三样：
   - 具体事实（数字、地点、物件）
   - 角色此刻的偏见和小心思
   - 1 段作者满意的真人样章作为 **Voice Anchor**（放在 Story Bible 的 `SampleChapter`），比 20 条形容词要求管用得多
2. **先动手术刀，再动修饰笔**，改稿顺序固定：
   1. 砍情绪总结、段尾升华、NPC 过场
   2. 破先否后立、三连排比、镜像句、自夸洞察
   3. 打乱句长节奏
   4. 最后才换 AI 高频词和标点
3. **每段过一遍"信息增量拷问"**：
   - 这一段有没有改变局势，或暴露人物底色？
   - 有没有至少 1 个只有这个角色、这个当下才合理的细节？
   - 两个都没有：删掉或重写。
4. **把 AI 当多稿生成器**：关键转折和重要对话，用 2 种截然不同的节奏各写一版，挑最像人话的拼接。最后出声读一遍，凡是像朗诵腔、鸡汤总结、客服回复的，当场改。

## 十、23 项指标与 0–100 AI 味评分

| # | 指标 | 脚本是否自动检测 |
| :--- | :--- | :--- |
| 1 | 高频 AI 词密度（delve / tapestry / testament…） | 是 |
| 2 | 破折号 `—` `–` 数量 | 是 |
| 3 | Not just X but Y / wasn't…it was 句式 | 是 |
| 4 | 句尾 `-ing` 浅层总结 | 是 |
| 5 | 句长标准差（< 4.5 算过于平均） | 是 |
| 6 | 假爽短句串（连续 ≥ 4 个 ≤ 4 词短句） | 是 |
| 7 | 过滤词（he felt / she realized） | 是 |
| 8 | 文字墙（单段 > 80 词） | 是 |
| 9 | 思维回声（同一情绪连说 2–3 遍） | 人工 |
| 10 | 换词强迫症 | 人工 |
| 11 | 意义注水 / 段尾升华 | 部分（见 20） |
| 12 | 对话过于完整礼貌、无潜台词 | 人工，见 [dialogue.md](./dialogue.md) |
| 13 | 镜像对称句 / 强行三连 | 是 |
| 14 | 自夸洞察（That's the real unlock） | 是 |
| 15 | 套话式情绪标签（a mix of anger and…；直说 He was scared 不算） | 是 |
| 16 | 节拍器节奏（连续 6 句 15–25 词） | 是 |
| 17 | 连接词开头过密 / 破折号夹心 | 是 |
| 18 | 用身体反应写情绪太多 | 是 |
| 19 | 气味描写太多 | 是 |
| 20 | 旁白替读者总结意义（That was the moment he understood…） | 是 |
| 21 | 对话念双方都知道的设定（As you know…） | 是 |
| 22 | 对话里反复叫对方名字 | 是 |
| 23 | 五种用滥的写法（`style_habits`，见下） | 是 |

**五种用滥的写法**（v4.6）。一本被编辑写明“疑似 AI 内容过多”的书，旧指标平均只给 9 分。拿它和真人小说对比，差在这几处：

| 写法 | 例子 | 怎么改 |
| :--- | :--- | :--- |
| 段尾金句 | 一段叙述写完，再甩一句五个词以内的漂亮话 | 前面已经写到了就删，大多数段落直接停 |
| 想象出来的比喻 | He held the bag like it owed him money. | 一章留最好的一个，其余直说 |
| “看了看” | He looked at the door. She looked at me. | 不写“看”，直接写看到什么、做了什么 |
| “Not X.” 碎句 | Not a dog. Not a man. | 直接说是什么 |
| 用不说话代替反应 | I didn't say anything. | 让他做一件只有他会做的事 |

门槛取自 249 段真人小说（每段约 1,800 词，5 位老作家），那里只有 4 段会被标出；被拒的 24 章里标出 19 章。门槛是看着这一本书定的，样本又偏老，所以它只说明“用得太多”，**证明不了是谁写的，也不保证编辑会改口**。五种都改掉而情节还是老一套，一样没用，先看第十一节和 `editor`。

**评分标尺**（`qa_check.py` 输出，人工复核可上下调 10 分）：
- **分数是线索，不是关卡**：在一本真实连载上，它分不出旧稿和定稿。看标出的句子，不要为分数改稿；Webnovel 也没有公布过任何 AI 味分数线
- **0–25**：没有明显信号
- **26–35**：看标出的句子，确实别扭再局部精修（edit）
- **> 35**：信号很多，先通读，再决定是否整章重构（rewrite）；**最多迭代 3 轮**，改完用 `webnovel.py compare` 盲比，确认真的更好。

自动写作时，前几章里用滥的短语会列给写手，让它这一章换个说法（`qa_check.py` 的 `overused_phrases`）。

## 十一、剧情层检查：换词治不好的那部分

StoryScope 还发现，光改词句，AI 故事和人写的差别几乎没有缩小；差别主要在**故事怎么走**。写完先查这张表，再去管用词。

| 毛病 | 数据（AI / 人） | 怎么看出来 | 怎么改 |
| :--- | :--- | :--- | :--- |
| 讲道理 | 旁白解释主题 77% / 52% | 段尾或章尾有一句“他终于明白了……” | 整句删掉；读者没看懂就改前面的戏 |
| 辩论式对话 | 59% / 34% | 两个人轮流摆观点，像在开会 | 让其中一个人想要别的东西，岔开、走人、讨价还价 |
| 没支线 | 79% / 57% | 只有主角一件事在动 | 给一个配角自己的小算盘，两三章露一次面 |
| 太顺 | — | 麻烦当章解决，没付代价 | 赢了也丢一样东西，或者赢的方式带来新麻烦 |
| 冲突不升级 | Claude 写的尤其明显 | 第 5 章的危险和第 1 章差不多 | 每章问：现在比开头多了什么可以失去 |
| 结尾太安静 | Claude 写的尤其明显 | 停在回家、睡觉、看夜景 | 往前砍，停在问题最尖的那一句 |
| 主角被动 | — | 去掉主角，剧情照样发生 | 让他做一个会后悔的决定 |
| 天降便利 | — | 道具、证人刚好出现 | 提前几章埋下，或者改成主角自己换来的 |
| 模板角色 | — | 慈母、冷血律师、蠢萌好友 | 给一个和身份相反的习惯 |

自动写作里，“剧情”审稿人就按这张表查（[auto-write.md](./auto-write.md)）。
