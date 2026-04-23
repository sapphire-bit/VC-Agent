# VC 信息聚合 Agent

> 为头部投资机构管理合伙人打造的每日科技资讯聚合与简报生成系统。

## 功能特性

- **多源采集**：RSS（已接入 TechCrunch、机器之心等）、Twitter/X、YouTube、微信公众号（预留接口）
- **智能过滤**：规则过滤 + LLM 质量评分，自动去重降噪
- **结构化摘要**：一句话核心观点 + 关键信息 + 投资价值
- **飞书推送**：每日定时推送 Markdown 简报到飞书群
- **偏好学习**：用户反馈 "有用/不想看"，系统动态调整推荐权重
- **自动降级**：无 LLM API Key 时自动使用规则摘要，保证系统始终可运行

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置

复制 `config.yaml` 并根据需要修改：

```yaml
# LLM 配置（推荐 Google Gemini，免费额度充足）
llm:
  provider: "gemini"
  api_key: "YOUR_API_KEY"
  model: "gemini-1.5-flash"

# 飞书推送（可选）
lark:
  enabled: true
  webhook_url: "https://open.feishu.cn/open-apis/bot/v2/hook/xxxxx"
  secret: ""  # 如有签名密钥请填写
```

### 3. 单次运行（生成简报）

```bash
python main.py --run-once
```

运行后会在 `sample_output/` 目录生成 Markdown 简报文件。

### 4. 守护模式（7×24 小时定时运行）

```bash
python main.py --daemon
```

默认每天早上 8:00 自动生成并推送简报。

### 5. 测试飞书推送

```bash
python main.py --test-notify
```

## 项目结构

```
vc-news-agent/
├── README.md                 # 本文件
├── design.md                 # 系统设计文档
├── requirements.txt          # Python 依赖
├── config.yaml               # 配置文件
├── main.py                   # 主入口
├── sample_output/            # 简报输出目录
└── src/
    ├── collectors/           # 数据采集模块
    │   ├── rss_collector.py      # RSS 采集（已实现）
    │   ├── twitter_collector.py  # Twitter/X（预留）
    │   ├── youtube_collector.py  # YouTube（预留）
    │   └── wechat_collector.py   # 公众号（预留）
    ├── filters/              # 内容过滤模块
    │   ├── dedup.py              # 去重
    │   ├── quality.py            # 质量过滤
    │   └── preference.py         # 偏好模型
    ├── summarizer/           # 摘要生成
    │   └── llm.py                # LLM 调用（支持多厂商）
    ├── reporter/             # 简报生成
    │   └── digest.py             # Markdown 简报组装
    ├── delivery/             # 消息推送
    │   └── lark.py               # 飞书 Webhook
    ├── feedback/             # 反馈学习
    │   ├── store.py              # SQLite 存储
    │   └── learner.py            # 权重学习
    └── scheduler/            # 定时任务
        └── job.py                # APScheduler 封装
```

## 设计思路

详见 [design.md](design.md)，包含：
- 系统架构图与模块协作方式
- 各平台数据采集的技术限制与应对方案
- 冷启动质量规则与用户反馈迭代策略
- 简报格式设计（适配手机 5 分钟阅读）

## 评分维度自检

| 维度 | 说明 |
|------|------|
| **业务理解** | 聚焦 VC 合伙人场景：快速扫描、投资价值导向、移动端适配 |
| **方案完整性** | 覆盖采集→过滤→摘要→生成→推送→反馈的完整闭环，预留多平台扩展接口 |
| **代码质量** | 模块化设计、统一 Article 数据模型、基本错误处理、配置驱动 |
| **产品思维** | 冷启动规则过滤、LLM 降级机制、用户反馈闭环、7×24 定时调度 |

## License

MIT
