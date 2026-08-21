<div align="center">

# 👑 Grace's 大魔王

### AI 社媒运营搭档 · AI Social Media Operations Agent

从实时调研到内容日历、平台文案和数据复盘，把社媒运营从零散任务变成可重复的工作流。

From live research to content calendars, platform-native drafts, and performance reviews.

[中文说明](#中文介绍) · [English](#english) · [安装](#安装) · [使用示例](#使用示例)

</div>

> **项目说明：** 本项目是 Grace Tang 基于开源项目 [AgentKey](https://github.com/chainbase-labs/agentkey) 制作的独立社媒运营 Agent。AgentKey 提供实时公共数据和认证能力；Grace's 大魔王提供社媒研究、策略、内容生产与复盘工作流。本项目不是 Chainbase Labs 官方产品。

## 中文介绍

Grace's 大魔王不是一个只会“写几句文案”的聊天机器人。它会先理解品牌目标，再通过实时公开数据发现趋势、用户问题和竞品规律，最后把洞察转化为可以执行的内容计划。

### 第一版已经具备

- 实时趋势、受众话题和竞品内容调研
- 社媒定位、内容支柱与 campaign 创意
- 周度或月度内容日历
- 小红书、Instagram、TikTok／抖音、LinkedIn、X、YouTube／Bilibili 平台化改写
- 标题、开头 Hook、脚本、Caption、CTA、画面建议
- 一份长内容拆成多平台内容包
- 社区评论与回复草稿
- 周报、月报和下一轮内容实验建议
- 事实来源、假设、风险和待审核事项标注

### 自动化边界

当前版本完成的是：

```text
实时调研 → 洞察 → 策略 → 内容生成 → 多平台适配 → 审核包 → 数据复盘
```

当前版本**不会直接登录或操作你的社媒账号**，也不会声称已经发布内容。自动定时发布、私信和评论操作需要后续接入各平台官方 API 或授权工具，并保留明确的人工确认。

### 飞书周报（唯一获授权的写入范围）

插件的 `Write` 能力仅用于用户明确授权的飞书目标文件夹：创建或更新小红书周报文档，不用于任何社媒账号写入。每周一 09:00（`Asia/Shanghai`）汇总上周一至周日，按精确标题
`小红书运营周报｜文科生挑战AI世界｜YYYY-MM-DD—YYYY-MM-DD`
执行幂等 upsert；同一标题只能对应一篇文档，发现重复时会停止。

配置以下环境变量（App Secret 不会打印，也不通过命令行传入）：

```bash
export FEISHU_APP_ID="..."
export FEISHU_APP_SECRET="..."
export FEISHU_WEEKLY_REPORT_FOLDER_TOKEN="..."
```

写入前先运行预检：

```bash
python3 skills/graces-da-mowang/scripts/weekly_report.py feishu-preflight
```

每个自然周最多 3 次 AgentKey 调用、最多 5 credits；超出预算会跳过实时刷新并标注数据未刷新。小红书发布仍需对具体版本获得人工批准：点击发布前必须重新读取标题、正文、标签和图片数量（publishing readback gate），发布后仅只读打开成品并核验字段和链接，核验通过后才可报告成功。

## 工作流程

```mermaid
flowchart LR
    A["品牌目标与受众"] --> B["实时社媒调研"]
    B --> C["趋势、痛点与竞品洞察"]
    C --> D["内容支柱与 Campaign"]
    D --> E["内容日历"]
    E --> F["多平台原生文案"]
    F --> G{"人工审核"}
    G -->|通过| H["发布准备包"]
    G -->|修改| F
    H --> I["数据复盘与下一轮实验"]
```

## 安装

### 最简单的 Skill 安装

需要 Node.js 18 或更高版本。

```bash
# 1. 安装 Grace's 大魔王和底层 AgentKey Skill
npx skills add gracetang0925/graces-da-mowang

# 2. 登录 AgentKey，连接实时公共数据
npx -y @agentkey/cli --auth-login
```

完成后重启你的 AI 客户端。AgentKey 的登录、套餐和实时数据 credits 由 [AgentKey Console](https://console.agentkey.app/) 提供和管理。

### Codex 插件

```bash
codex plugin marketplace add gracetang0925/graces-da-mowang
codex plugin install graces-da-mowang@graces-da-mowang
```

安装时按提示完成 AgentKey OAuth 登录。

### Claude Code 插件

```bash
claude plugin marketplace add gracetang0925/graces-da-mowang
claude plugin install graces-da-mowang@graces-da-mowang
```

Claude Code 会要求填写 `AGENTKEY_API_KEY`。可在 [AgentKey Console](https://console.agentkey.app/) 获取。

## 使用示例

你可以直接对 Agent 说：

```text
请用 Grace's 大魔王调研最近 7 天北美华文教育领域的公开讨论，
找出家长最关心的 5 个问题，并为小红书和 Instagram 设计一周内容。
```

```text
这是我的品牌介绍和一篇长文章。请把它拆成：
1 条 LinkedIn 帖子、2 篇小红书笔记、3 个短视频脚本和 5 条 Story，
每条都要有不同的 Hook 和 CTA。
```

```text
这是上周的曝光、完播、收藏、评论和转化数据。
请区分事实和推测，告诉我应该停止、继续和测试什么。
```

## Grace 的社媒运营实践

### 小红书：文科生挑战AI世界

[![文科生挑战AI世界小红书公开主页](assets/grace-xiaohongshu-profile.png)](https://www.xiaohongshu.com/user/profile/67efd9b7000000000d00b32a)

- **公开主页：** [查看小红书账号](https://www.xiaohongshu.com/user/profile/67efd9b7000000000d00b32a)
- **小红书号：** `26763998442`
- **内容定位：** 文科生学习 AI、英语日常、具身智能观察和 AI 黑客松实践
- **公开数据快照：** 30 位粉丝、845 次获赞与收藏；公开搜索页显示 36 篇公开笔记（记录于 2026-08-04）
- **代表主题：** 第一次使用 GitHub、AI 产品商业化、AI 活动与学习记录

这个账号用于证明 Grace 持续进行选题、内容创作、平台发布与运营实验。数据仅是特定日期的公开快照，不代表未来表现，也不作为增长承诺。为保护隐私，本仓库不展示后台数据、私信或“仅自己可见”的内容。

## Usage 与费用

本项目本身是开源代码。实际使用可能涉及两类额度：

1. 运行 Agent 的 AI 平台额度，例如 Codex 或 Claude 的使用量。
2. AgentKey 的实时数据 credits，用于搜索、抓取和社媒公开数据查询。

普通文案整理不一定需要实时查询。需要批量数据调用时，Agent 应先说明查询计划、预计调用量与 credits，再等待确认。

## 项目结构

```text
skills/
├── graces-da-mowang/   # Grace 的社媒运营工作流
└── agentkey/            # 上游实时数据 Skill
.codex-plugin/           # Codex 插件配置
.claude-plugin/          # Claude Code 插件配置
.mcp.json                # AgentKey MCP 连接
scripts/                 # 安装与卸载脚本
```

## English

Grace's 大魔王 is an evidence-led AI social media operations agent. It combines live public research with a repeatable workflow for audience insight, competitor analysis, campaign strategy, content calendars, platform-native writing, repurposing, approval packages, and performance reviews.

Version one automates research through review. It does **not** contain social-account credentials or publishing permissions. Scheduling, posting, direct messages, and comment actions remain future integrations that require official platform access and explicit human approval.

### Public portfolio evidence

Grace operates the Xiaohongshu account [文科生挑战AI世界](https://www.xiaohongshu.com/user/profile/67efd9b7000000000d00b32a) (`26763998442`), documenting humanities-to-AI learning, English practice, embodied-AI observations, hackathons, and product-building experiments. The public profile showed 30 followers and 845 likes and saves, while public search showed 36 public notes, on 2026-08-04. These figures are a dated public snapshot, not a performance guarantee. Private posts, messages, and dashboard data are intentionally excluded.

### Core outputs

- live trend, audience, and competitor research
- evidence-backed content pillars and campaign concepts
- weekly and monthly content calendars
- platform-native hooks, captions, scripts, calls to action, and visual direction
- cross-platform repurposing packages
- community reply drafts
- performance analysis and next-experiment recommendations

## Roadmap

- [x] Live research through AgentKey
- [x] Social strategy and content operations Skill
- [x] Multi-platform content and review packages
- [x] Measurement and experiment workflow
- [x] Feishu weekly report generation with authorized-folder upsert
- [ ] Brand memory and reusable voice profiles
- [ ] Official publishing and scheduling integrations
- [ ] Team approval dashboard
- [ ] Automated reporting connectors

## Attribution and license

Grace's 大魔王 is an independent derivative distribution built by Grace Tang on top of [AgentKey](https://github.com/chainbase-labs/agentkey). AgentKey remains the live-data and authentication backend and is owned by its respective maintainers. The original copyright and notices are retained.

Licensed under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for attribution and modification details.
