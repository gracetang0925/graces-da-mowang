# Grace's 大魔王：中文说明

Grace's 大魔王是 Grace Tang 基于 [AgentKey](https://github.com/chainbase-labs/agentkey) 制作的 AI 社媒运营 Agent。

它把以下任务组织成一个连续工作流：

1. 理解品牌、受众和业务目标。
2. 调研实时公开趋势、用户话题和竞品内容。
3. 提炼内容机会、差异化观点和风险。
4. 设计内容支柱、Campaign 和发布节奏。
5. 生成小红书、Instagram、TikTok／抖音、LinkedIn、X、YouTube／Bilibili 的平台化内容。
6. 生成审核包、数据复盘和下一轮实验。

## 当前能力

- 社媒调研与 Social Listening
- 竞品内容分析
- 内容定位与选题
- 周度／月度内容日历
- 标题、Hook、Caption、脚本、CTA 和画面建议
- 长内容的多平台拆解
- 评论回复草稿
- 周报、月报和实验建议

## 尚未上线

第一版没有社媒账号密码或发帖权限，因此不会自动发布、删除内容或发送私信。`Write` 能力仅限用户明确授权的飞书目标文件夹，用于创建或更新周报；小红书发布仍需针对具体版本取得人工确认。后续接入平台官方授权后，任何写入操作仍应展示账号、内容和时间，并取得人工确认。

## 飞书周报设置

每周一 09:00（`Asia/Shanghai`）汇总上周一至周日，按精确标题
`小红书运营周报｜文科生挑战AI世界｜YYYY-MM-DD—YYYY-MM-DD`
创建或更新唯一周报文档；同一标题出现多个文档时会停止，避免误写。

运行前设置三个环境变量：

```bash
export FEISHU_APP_ID="..."
export FEISHU_APP_SECRET="..."
export FEISHU_WEEKLY_REPORT_FOLDER_TOKEN="..."
```

先执行飞书预检命令：

```bash
python3 skills/graces-da-mowang/scripts/weekly_report.py feishu-preflight
```

每个自然周最多进行 3 次 AgentKey 调用、消耗最多 5 credits；超出预算时跳过实时样本刷新并标注数据未刷新。小红书点击发布前必须重新读取标题、正文、标签和图片数量（publishing readback gate），发布后只读打开成品核验字段与链接；只有核验通过才能报告发布成功。

## 安装

```bash
npx skills add gracetang0925/graces-da-mowang
npx -y @agentkey/cli --auth-login
```

重启 AI 客户端后即可使用。实时数据查询由 AgentKey 提供，可能消耗其 credits；AI 内容生成同时会消耗所使用模型平台的额度。

## 示例

```text
请调研最近 7 天北美华文教育领域的公开讨论，
总结家长最关心的问题，并生成一周小红书和 Instagram 内容日历。
```

## Grace 的公开运营案例

### 小红书：文科生挑战AI世界

[![文科生挑战AI世界小红书公开主页](../assets/grace-xiaohongshu-profile.png)](https://www.xiaohongshu.com/user/profile/67efd9b7000000000d00b32a)

- [公开主页](https://www.xiaohongshu.com/user/profile/67efd9b7000000000d00b32a)
- 小红书号：`26763998442`
- 内容方向：文科生学习 AI、英语日常、具身智能观察、AI 黑客松和产品实践
- 公开数据快照：30 位粉丝、845 次获赞与收藏；公开搜索页显示 36 篇公开笔记（记录于 2026-08-04）

该案例证明持续的选题、创作、发布和运营实验。数据为特定日期公开快照，不构成增长承诺；本仓库不展示后台数据、私信或私密笔记。

## 路线图

- [x] AgentKey 实时研究
- [x] 社媒策略、内容生产与复盘
- [x] 飞书周报生成及授权文件夹精确标题 upsert
- [ ] 品牌记忆与可复用语气档案
- [ ] 官方社媒发布与定时集成（仍需逐次人工批准）
- [ ] 团队审核面板

## 开源说明

本项目保留 AgentKey 原始许可证和版权通知，并明确标注 Grace Tang 所做的社媒运营工作流与品牌修改。本项目不是 Chainbase Labs 官方产品。
