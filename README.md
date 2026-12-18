# webnovel-en-translate v2.0

Webnovel 英文网文全流程 Agent Skill：**中文网文出海翻译** + **英文原创直写**，男频 / 女频双频道，从开书、写作、去 AI 味、防吃书，到签约评估、包装和后台数据救书。

## 能做什么

| 模块 | 内容 |
| :--- | :--- |
| 双模式 | `Translate` 去水脱敏 → 两步按意翻译 → 去 AI 味与代词核对；`Original` Beat Sheet → 英语思维直写 1,200–1,800 词 |
| 双频道 | `ML` 男频 / `FL` 女频，各自的题材、爽点引擎、文风和雷区 |
| 档位 | 质量 `Quick / Normal / Refined`；去 AI 味 `detect / edit / rewrite` |
| 完稿闭环 | 每章自动输出：正文 + 章节总结与 Story Bible Delta + 6 视角审核与 GO/改/重写判定 |
| 签约评估 | 第 3 章、4,000 词、20,000 词节点自动追加 100 分 Inkstone 签约评估 + 模拟决定书 |
| 防吃书 | Story Bible v2.0：代词锁、文风指纹、7 条逻辑链、每 10 章记忆压缩 |
| 包装运营 | 拆书、封面、书名、简介、申请表、章节名、推流/爆更文案、一星差评预演、后台数据救书 |
| 脚本 | 一键开书、质检打分、导出网页端 AI 知识包 |

## 目录结构

```text
webnovel-en-translate/
├── SKILL.md                    # 主入口：双模式 + 双频道 + 完稿闭环
├── README.md
├── LICENSE                     # MIT
├── scripts/
│   ├── init_book.py            # 一键开书脚手架
│   ├── qa_check.py             # 质检 + 0–100 AI 味评分 + 0–100 读者吸引力
│   ├── bible_check.py          # Story Bible 一致性（漏记角色 / 代词冲突）
│   └── build_exports.py        # 导出网页端 AI 用的 Prompt 与知识包
├── tests/
│   ├── sample_chapter.md       # 埋雷测试样章
│   ├── clean_chapter.md        # 干净对照样章
│   └── test_qa_check.py        # 自动回归测试
└── references/
    ├── channels.md             # 男频 / 女频规则包
    ├── de-ai-rules.md          # 去 AI 味、保留红线、4 大 AI 病、评分标尺
    ├── examples.md             # 4 组 Before/After + 样章文风提取
    ├── glossary.md             # 术语表与直译避坑
    ├── localization.md         # 去水、游戏化转译、雷区脱敏、美式排版
    ├── opening-templates.md    # 8 秒留存、黄金三章、前 6 章钩子、章末清单
    ├── outline-guide.md        # 全书大纲、分卷纲与单章细纲（Beat Sheet）指南
    ├── deconstruct.md          # 爆款拆书与竞品对标
    ├── cover-guide.md          # 封面规格、100px 终检、生图提示词
    ├── pitch-templates.md      # 申请表、书名、简介、章节名、推流文案
    ├── webnovel-review.md      # 4 道门槛、6 视角审核、100 分评估、救书表
    └── story-bible.md          # Story Bible v2.0
```

## 安装

```bash
git clone https://github.com/sbx66/webnovel-en-translate.git ~/.gemini/config/skills/webnovel-en-translate
```

## 对话里怎么用

- 「用 webnovel-en-translate 开一本男频都市系统新书」
- 「翻译第 12 章，女频，Refined 档」
- 「用英文直写下一章，先给 Beat Sheet」
- 「这章去 AI 味，只打分不改（detect）」
- 「按 100 分签约评估审一下前 3 章」
- 「帮我写 Inkstone 申请表 / 简介 / 书名」
- 「曝光高点击低怎么救」

## 脚本用法

```bash
# 一键开书（在当前目录或 --dir 下生成书的文件夹）
python3 scripts/init_book.py "Book Title" --mode original --channel ml
python3 scripts/init_book.py "Book Title" --mode translate --channel fl --dir ~/Desktop

# 质检：单章或整个目录；可带术语表、输出 JSON、严格模式
python3 scripts/qa_check.py chapters/
python3 scripts/qa_check.py chapter.md --glossary glossary.json --json
python3 scripts/qa_check.py chapters/ --strict      # 有不合格章节时退出码为 1

# Story Bible 一致性
python3 scripts/bible_check.py story-bible.md chapters/

# 演示 / 回归测试
python3 scripts/qa_check.py tests/sample_chapter.md
python3 -m unittest discover tests

# 导出给 ChatGPT / Gemini / DeepSeek / Kimi 网页端使用
python3 scripts/build_exports.py
# -> exports/system-prompt.md（贴进系统提示）+ exports/knowledge-pack.md（作为知识文件上传）
```

`qa_check.py` 检查项：词数（1,200–1,800）、汉字/全角残留、破折号、AI 高频词、not just…but / wasn't…it was、句尾 -ing、直译雷区、句长标准差、假爽短句、过滤词、文字墙、冒号对话、引号外标点、连续 3 段无标签对话、短段 he/she 混用、术语表大小写，倒数否定 / 自问自答句式、AI 高频人名、提示词残留、平淡结尾、重复短语、-ly 副词密度，并给出 0–100 AI 味评分（≤ 25 通过，26–35 精修，> 35 重写）和 0–100 读者吸引力评分（A ≥ 85，B ≥ 70）。

## 参考来源

- 去 AI 味：humanize-writing、Maisa Korhonen、LearnAIMindset、blader/humanizer、vibe-studio/humanizer、Biegao 两步翻译法
- 术语：TeaNovel、NovelVerba、Wuxiaworld、NovelSail（MIT）
- 开篇与钩子：Novelinery、ZenStory、ReadNovaX、MaLiangWriter、PlotWrite
- 审稿：Chinese-WebNovel-Master、rhythm-review、novel-review、Story Rater、Pruitt、LITERYS
- 设定库：Knacco、Seabell、GeekArt、novel-assistant、novel-master
- 签约与运营：Webnovel Inkstone Academy

## License

MIT
