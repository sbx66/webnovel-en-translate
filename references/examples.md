# Before / After 对照与样章文风提取

6 组对照，覆盖男频系统、修仙战斗、女频狼人追妻、代词修正、情绪写法、删解释。每组只示范方法，剧情可替换。对话的对照在 [dialogue.md](./dialogue.md)。

---

## 1. 都市系统（男频 · Translate）

**中文原文**
> 叮！检测到宿主打赏金额 100 元，触发万倍返还，恭喜宿主获得 1,000,000 元！周围的人全都震惊了，一个个瞪大了眼睛，不敢相信自己看到的一切。

**Before（直译 + AI 味）**
> Ding! The system detected that the host tipped 100 yuan, triggering a ten-thousand-fold return. Congratulations to the host for obtaining 1,000,000 yuan! Everyone around was shocked, their eyes widening, unable to believe what they were witnessing—a testament to the power of fate.

**After**
> [Tip detected: $100]
> [Rebate x10,000: $1,000,000 deposited]
>
> Nate stared at his banking app. Six zeros.
>
> The waiter who'd just sneered at him reached for the tray and missed.

**改了什么**：系统面板只留变动项；`host` 删掉；路人震惊压成一个具体动作；删破折号和 `testament`。

---

## 2. 修仙战斗（男频 · Translate）

**中文原文**
> 他运转灵力，一掌拍出，掌风呼啸，仿佛有千钧之力，对方被震退三步，嘴角溢出一丝鲜血，眼中满是不可置信。

**Before**
> He circulated his spiritual power and struck out with a palm, the palm wind howling as if carrying the force of a thousand tons, sending the opponent staggering back three steps, blood trickling from his lips, his eyes filled with disbelief.

**After**
> Qi surged through his meridians. He struck.
>
> The air cracked. Zhao Feng skidded back three steps, boots tearing up the stone, and wiped blood from his mouth.
>
> "That's not Foundation Establishment," he rasped.

**改了什么**：拆掉 -ing 长链；"不可置信"改成一句台词；保留"三步"这个数字（保留红线）。

---

## 3. 女频狼人 / 离婚追妻火葬场（女频 · Original 直写）

**Before（AI 味直写）**
> Luna felt a deep sense of heartbreak as Alpha Kane rejected her in front of the entire pack. She realized that her life would never be the same again. The pain was unbearable, a crushing weight that settled in her chest.

**After**
> "I, Kane Blackwood, reject you as my mate."
>
> The pack went quiet. Someone laughed.
>
> Luna's fingers found the silver bracelet he'd given her on her eighteenth birthday. She unclasped it and set it on the table between them.
>
> "Accepted," she said. "Don't come looking for me."
>
> Kane's wolf howled inside him. He didn't know why.

**改了什么**：删掉三遍重复的心痛（思维回声）；情绪放进动作（摘手链）；女主当场止损；结尾留男主后悔的钩子。

---

## 4. 中文省略主语 → he/she 修正（Translate）

**中文原文**（林薇是女性，陈默是男性）
> 林薇看着陈默，没说话。转身就走，连头都没回。

**Before（代词错）**
> Lin Wei looked at Chen Mo without speaking. He turned and left without looking back.

**After**
> Lin Wei looked at Chen Mo and said nothing. Then she turned and walked out without a backward glance.

**规则**：中文省略主语的句子，逐句确认动作是谁做的，再对照 Story Bible 代词锁。两人同性别时，用名字代替代词避免歧义。

---

## 5. 情绪：别让身体替他害怕

**Before（AI 最爱的写法：一串身体反应加一个气味）**
> Owen's chest tightened. His breath caught in his throat, and a cold sweat broke out along his spine. The smell of dust and old metal filled the shop.

**After**
> He was scared. He put his hands in his pockets so nobody would see them.

**改了什么**：三个身体反应和气味全删；先直说一句，再给一个有原因的小动作。为什么可以直说，见 [de-ai-rules.md](./de-ai-rules.md) 第八节第 4 层。

---

## 6. 删掉替读者总结的句子

**Before**
> She left the key on the table. It was more than a key. It was the end of everything they had built together, and for the first time in years, she felt free.

**After**
> She left the key on the table and took the good umbrella.

**改了什么**：后两句在解释第一句，删掉；多出来的那个小动作自己会说话。

---

## 7. 样章文风提取模板（Style Preset）

用户给出 1 章自己满意的英文样章时，只提取节奏和口语感，**不抄剧情、不抄句子**：

```markdown
### Style Preset: [书名]
- 平均句长：约 __ 词；短句（≤5 词）占比约 __%
- 段落：多数 __ 句一段；单句成段用于 __
- 对话占比：约 __%；对话标签习惯（said / 动作替代）：__
- 叙述视角与时态：__ 人称 / __ 时
- 口语化程度：缩写（don't, he'd）频率 __；俚语/脏话尺度 __
- 幽默方式：__（冷幽默 / 吐槽 / 反差）
- 系统面板格式：__
- 禁用：__
```

提取结果写入 Story Bible 的「作者文风指纹」区。
