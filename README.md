# 基于 Agent 的邮件智能处理与待办任务管理系统

本科毕业设计项目。针对办公邮件中通知、待办、会议与普通信息混杂、人工分类与登记截止时间耗时易遗漏等问题，本项目基于大语言模型（LLM）与自研 ReAct 智能体，构建了一个集**邮件理解、待办与时间抽取、工具执行、人工确认、记忆检索、提醒闭环**于一体的可运行系统，并提供完整的实验评估与可观测能力。

## 仓库结构

```
AgentSystem/
├── code/          # 系统源代码：FastAPI 后端、自研 ReAct 智能体、Web 工作台
├── data/          # 人工标注数据集：32 封四类邮件（CSV / JSON）
└── experiments/   # 实验脚本、评估结果 JSON 与图表
```

- `code/`：系统主体，含 `agent/`、`ingestion/`、`intelligence/`、`tools/`、`services/`、`memory 检索`、`security/`、`web/`、`db/`、`scripts/`、`tests/` 等模块，详细说明见 [code/README.md](code/README.md)。
- `data/`：`test_emails.json` / `test_emails.csv`，覆盖普通沟通、通知、待办、会议四类邮件，并含金标准意图与截止时间。
- `experiments/`：规则基线、智能体离线管线、普通大模型单轮直答基线、消融与错误分析脚本，以及真实结果与绘图。

## 核心功能

- **邮件接入**：模拟数据集适配器与 IMAP/SMTP 真实邮件通道，通过配置切换，无配置时自动回退 Mock，离线可演示。
- **智能理解**：四类意图分类、摘要生成、待办/责任人/截止时间结构化抽取、中文相对时间归一化（如“下周三下班前”“月底前”）。
- **ReAct 智能体**：多轮“规划—行动—观察—反思”，封装 7 类工具，支持参数纠错、熔断降级；所有创建、发送等写操作均经人工确认后执行。
- **混合记忆**：关键词与向量融合检索、查询改写、工作/情景/长期三层记忆与摘要沉淀。
- **提醒闭环**：提醒与日程同表管理，按需扫描到期/逾期，独立提醒中心并汇总逾期待办。
- **安全与可观测**：提示注入防护、敏感信息脱敏、接口限流、可选登录认证、Token 成本计量与全过程审计日志。

## 快速开始

```powershell
# 进入代码目录
cd code

# 安装依赖
python -m pip install -r requirements.txt

# 建库并导入 32 封测试邮件（自动建表、迁移、索引）
python -m scripts.init_db --reset

# 启动工作台（默认监听 127.0.0.1:8000）
python app.py
```

浏览器打开 <http://127.0.0.1:8000>，点击邮件右侧「智能处理」，写操作进入「确认中心」批准后执行。配置真实大模型或 IMAP/SMTP 邮箱可参考 `code/.env.example`。

## 单元测试

```powershell
cd code
python -m unittest discover -s tests
```

共 20 个单元测试，覆盖时间解析、工具校验、确认拦截、混合检索与提醒状态流转；测试强制离线并使用独立临时库，不依赖网络、不影响开发库。

## 实验复现

```powershell
cd code
python -m scripts.run_pipeline          # 离线确定性管线，产出真实预测
cd ..\experiments
python evaluate_real.py                 # 指标计算与绘图
python run_llm_baseline.py              # 普通大模型单轮直答基线
python ablation.py                      # 消融实验
python error_analysis.py                # 错误分析
```

离线确定性实验中，智能体意图准确率、待办 F1 与工具成功率达到 1.0000，时间解析准确率 0.9375；普通大模型单轮直答基线对应为 0.9062、0.8889、0.9375。完整数据见 `experiments/figures/real/`。

## 技术栈

| 层 | 技术 |
| --- | --- |
| 语言 / 存储 | Python 3.13、SQLite（版本化迁移） |
| Web | FastAPI、Jinja2、原生 HTML/CSS/JS、SSE 流式 |
| 智能体 | 自研多轮 ReAct 状态机 |
| 大模型 | OpenAI 兼容接口（httpx），多模型路由、函数调用、熔断降级 |
| 检索 | 关键词 + 向量混合检索、三层记忆 |
| 安全 | 登录认证、提示注入防护、敏感脱敏、固定窗口限流 |

## 开源协议

本项目基于 [MIT License](LICENSE) 开源。
