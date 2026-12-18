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
3. **加入具体感官与真实细节（Add concrete details）**：用具体动作、数字、声音、触感替代抽象形容词（如“大幅提升”不如具体数字，“非常生气”不如摔杯子/咬牙）。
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
4. **用“狼狈的触觉/嗅觉”替代“华丽的视觉词”**：少用 `gleaming / majestic / shimmering / palpable` 等浮空视觉形容词，换成灰尘味、发酸的手臂、汗湿的衣领、鞋底碾碎石等接地气的物理感官。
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
3. **换词强迫症**：同一个人一段里换四种叫法（Nate / the young man / the rider / our protagonist）。统一用名字或代词。
4. **意义注水**：给普通动作强行加意义（"a gesture that spoke volumes about the bond they shared"）。删掉。

## 六点五、2026 新版 AI 味特征（小说专用，2026-12 网络调研）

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
- `jaw worked`, `throat tightened`, `said thickly`, `a wet laugh`, `with two fingers`, 捂嘴哭、膝盖咔响、动不动写气味

**AI 高频名字（起名避开；qa_check.py 会提示）**
- 人名：Elara, Lyra, Mira, Mara, Maren, Calder, Voss, Holloway, Hale, Ashby, Pell, Okafor
- 地名/组织：Raven- 开头（Ravensmoor）、Ironhaven、The Northern Reaches、The Council

**剧情层 AI 病**
- 主角被动：事件推着走，不主动选择
- 冲突秒解：麻烦一章内顺利解决，不留尾巴（网文最伤追读）
- 天降便利：障碍凭空消失、道具刚好出现
- 对白无潜台词，人物说出作者的主题
- 角色模板化：慈母心大妈、冷血律师、蠢萌好友；孩子都一个声音
- 设定漂移：伤势、年龄、时间前后对不上（用 Story Bible 账本防）

## 七、12 项指标与 0–100 AI 味评分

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
| 11 | 意义注水 / 段尾升华 | 人工 |
| 12 | 对话过于完整礼貌、无潜台词 | 人工 |

**评分标尺**（`qa_check.py` 输出，人工复核可上下调 10 分）：
- **0–25**：可发，Webnovel 签约线（签约评估要求 ≤ 25）
- **26–35**：局部精修（edit）
- **> 35**：整章重构（rewrite）；每轮改完重测，**最多迭代 3 轮**，仍超标就把剩余问题列给作者手改。
