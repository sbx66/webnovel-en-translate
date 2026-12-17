# webnovel-en-translate

中文网文出海英译、去 AI 味润色、术语规范与 Webnovel 签约审稿全流程 Agent Skill。

适用于将中文网文（都市系统、爽文、LitRPG、修仙武侠等）**按意翻译**为地道英文、去除英文机翻腔与 AI 味、统一专有术语避坑、撰写出海简介（Synopsis），以及按 Webnovel 官方签约标准体检前 6 章与正文。

---

## 核心能力

1. **两步按意翻译法（Meaning-First Translation）**
   - 第一轮完整还原原文事实、因果、情绪与系统提示；第二轮抛开中文语序外壳，按英语母语网文节奏重构，绝不逐字机翻。
2. **去 AI 味多轮扫描（Humanizer Pass）**
   - 内置 8 条去 AI 腔编辑规则、英文 AI 高频词与句式黑名单（破折号禁令、`Not X, but Y` 三毒、`-ing` 浅层总结、强行三连等）与句长节奏起伏规范。
3. **网文术语规范与直译避坑（Glossary）**
   - 涵盖都市/系统/爽文/言情高频词（TeaNovel）、LitRPG/系统高危避坑（积分 ≠ integral、副本 ≠ copy、工作台 ≠ workdesk 等）、修仙武侠核心词（Wuxiaworld）与 NovelSail 663 词开源数据集索引。
4. **海外向开篇与黄金三章模板（Opening Templates）**
   - 整合第一章 1500 词 8 秒留存蓝图、第一章三张牌、黄金三章四问检验与前 6 章钩子公式。
5. **Webnovel 官方签约标准与多视角审稿（Contract Review）**
   - 对照 Webnovel 编辑 Roy 签约六维标准（开篇钩子、剧情、节奏、更新稳定性、人物、简介封面 + 商业潜力）、Synopsis Dos & Don'ts（及与 Story Outline 的严格区分），附 6 维自检清单与海外审稿工具速查。

---

## 目录结构

```text
webnovel-en-translate/
├── SKILL.md                         # Skill 主入口与五步闭环工作流
├── README.md                        # 项目说明文档
├── scripts/
│   └── qa_check.py                  # 本地一键质检脚本（词数/破折号/AI词/误译扫雷）
└── references/
    ├── de-ai-rules.md               # 去 AI 味规则、词表与两步翻译法
    ├── glossary.md                  # 网文英译术语表与系统词避坑指南
    ├── localization.md              # 本土化适配与章节拆分/付费卡点规范
    ├── opening-templates.md         # 海外向开篇、黄金三章与章末钩子公式
    ├── pitch-templates.md           # 书名、标签、3 段式简介与编辑大纲模板
    ├── webnovel-review.md           # Webnovel 签约标准、审查红线与审稿清单
    └── story-bible.md               # 连贯性与设定库模板（Story Bible）
```

---

## 安装与使用

将本仓库克隆到你的 Agent 全局或项目 `skills/` 目录下即可自动发现：

```bash
git clone https://github.com/sbx20100804/webnovel-en-translate.git ~/.gemini/config/skills/webnovel-en-translate
```

### 常用指令示例

- 「用 `webnovel-en-translate` 把第 1 章翻译成地道英文并去 AI 味」
- 「帮我检查这段英文译稿的 AI 味和系统术语避坑」
- 「按海外向黄金三章模板和 Webnovel 签约标准体检前 3 章」
- 「按 Webnovel 规范帮我写一份英文简介（Synopsis）和编辑大纲（Story Outline）」

---

## 参考来源

- 去 AI 味：`humanize-writing`、Maisa Korhonen、LearnAIMindset、`blader/humanizer` × `vibe-studio/humanizer`、Biegao 两步翻译法
- 术语表：TeaNovel Glossary、NovelVerba System/LitRPG Guide、Wuxiaworld General Glossary、NovelSail 663-term Dataset (MIT)
- 开篇与签约：Webnovel Inkstone Academy（编辑 Roy 签约标准 & Synopsis Dos & Don'ts）、Novelinery、ZenStory、ReadNovaX、MaLiangWriter
