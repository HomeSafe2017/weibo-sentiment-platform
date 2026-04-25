# 微博舆情管理平台 - 开发记录

## 2026-04-26 项目创建

### 项目概述
基于Streamlit的微博舆情管理平台，采用4层MAS(Multi-Agent System)架构，支持关键词搜索微博、语义情感分析、传播研判、治理策略生成，以及人工复核和演化闭环。

### 技术架构 (4层MAS)
```
SystemControlCenter (任务编排/接口治理/冲突协调/演化控制)
├── MAS-1 数据接入与结构化
│   ├── SourceAgent (平台接入/抓取/更新)
│   ├── StructuringAgent (去重/清洗/标准化)
│   └── MediaParsingAgent (文本/图像/音视频解析)
├── MAS-2 内容理解与风险识别
│   ├── MultimodalAgent (多模态语义理解 - SiliconFlow Embeddings)
│   ├── YouthCultureAgent (圈层黑话/谐音梗/隐喻识别)
│   ├── RiskClassifierAgent (风险类型与等级初判)
│   └── RuleReviewAgent (规则审议与边界复核)
├── MAS-3 传播研判与风险升级
│   ├── DiffusionAgent (传播路径/关键节点识别)
│   ├── ForecastAgent (扩散趋势/峰值/窗口预测)
│   └── RiskExplorerAgent (新型风险/异常模式发现)
├── MAS-4 治理执行与反馈
│   ├── GovernanceAgent (治理策略生成 - 豆包大模型)
│   ├── AuditAgent (处置审计/证据链)
│   ├── FeedbackAgent (执行反馈/复议)
│   └── UpdateAgent (规则库/语料库/模型更新)
└── Human-in-the-Loop 人工介入治理层
```

### 核心API
- **SiliconFlow Embeddings**: BAAI/bge-large-zh-v1.5, 1024维
- **豆包大模型**: doubao-seed-2.0-pro, 生成分析报告和政策指导

### 可视化
- 情感分布饼图、风险等级柱状图、舆情类型分布图
- 多维雷达图(传播力/负面强度/风险等级/不确定性/扩散趋势/新型模式)
- 时间趋势面积图、情感趋势堆叠图
- 扩散指数直方图、升级分布饼图、趋势预测饼图

### 文件结构
- `config.json` - API密钥和参数配置
- `data_objects.py` - 标准化数据对象定义(接口治理)
- `mas1_data_access.py` - MAS-1 数据接入与结构化
- `mas2_risk_identification.py` - MAS-2 内容理解与风险识别
- `mas3_propagation.py` - MAS-3 传播研判与风险升级
- `mas4_governance.py` - MAS-4 治理执行与反馈
- `system_control.py` - SystemControlCenter + HumanInTheLoop
- `app.py` - Streamlit主应用(7个Tab: 总览/MAS1/MAS2/MAS3/MAS4/人工复核/演化闭环)

### 启动命令
```bash
cd /home/homesafe/weibo_sentiment_platform
source venv/bin/activate
streamlit run app.py --server.port 8501 --server.headless true
```
