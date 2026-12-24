# 基于 Agent 的邮件智能处理与待办任务管理系统

毕业设计可运行系统，对应论文第 3—6 章。系统以 ReAct 智能体为核心，对办公邮件
完成意图分类、摘要、待办与时间抽取、函数调用，并通过人工确认机制控制写操作风险，
提供邮件 / 待办 / 日程 / 提醒中心 / 确认中心 / 执行日志 / 可观测看板七个工作台视图。

## 一、技术栈

| 层 | 技术 |
| --- | --- |
| 语言 / 环境 / 存储 | Python 3.13（uv 管理）、SQLite（标准库，版本化迁移） |
| Web | FastAPI、Jinja2、原生 HTML/CSS/JS、SSE 流式 |
| 智能体 | 自研多轮 ReAct 状态机（Plan-Act-Observe-Reflect，对应 LangGraph 思想） |
| 大模型 | OpenAI 兼容接口（httpx），多模型路由、函数调用、嵌入、熔断降级 |
| RAG | 关键词+向量混合检索、查询改写、重排序、三层记忆、摘要沉淀 |
| 安全 | 登录认证、提示注入防护、敏感脱敏、固定窗口限流 |

依赖由 `AgentSystem/pyproject.toml` 声明并由 `uv.lock` 锁定。首次使用在 `AgentSystem` 目录执行 `uv sync`；`requirements.txt` 由 `uv.lock` 导出，供 Docker / pip 兼容使用。

## 二、快速开始

所有命令在 `AgentSystem/` 目录下执行：

```powershell
# 1. 创建/同步 uv 虚拟环境（Python 3.13）
uv sync

# 2. 建库并导入 32 封测试邮件（自动建表、迁移、索引）
uv run --directory code python -m scripts.init_db --reset

# 3. 启动工作台（默认仅监听 127.0.0.1）
uv run --directory code python app.py
```

浏览器打开 http://127.0.0.1:8000 ，点击邮件右侧「智能处理」，写操作进入
「确认中心」，批准后执行；邮件详情页可点「流式生成」查看 SSE 实时摘要，
全过程在「执行日志」审计，成本与指标在「看板」查看。

接入真实邮箱（无需改代码、无需重启）：打开「设置 → 邮箱账户管理」，选择服务商
（或直接输入邮箱，系统按后缀自动识别），填写邮箱与 IMAP/SMTP 授权码，先点
「测试连接」验证，再保存；回到首页点板块右上角「同步」即可拉取真实邮件，每个
账户一个板块。授权码仅存本地 SQLite 并脱敏回显，属本地演示级防护；不配置账户
时系统始终使用本地演示数据，可完全离线运行。

## 三、核心优化能力

- **多轮 ReAct**：Plan→Act→Observe→Reflect 循环，支持子任务分解、坏参数自我
  纠错、置信度路由（低于阈值转复核）、崩溃恢复（processing 僵尸状态自动复位）。
- **提示词中心**：`intelligence/prompts.py` 集中版本化（v2.0），输出经
  `output_guard` 做 JSON 解析→schema 校验→带错重问→兜底四级处理。
- **混合检索记忆**：查询改写后，关键词（0.45）+ 向量（0.55）融合，按记忆权重
  重排序；working/episodic/longterm 三层，`consolidate` 把情景记忆摘要沉淀为长期记忆。
- **存储约束**：待办字符集合 Jaccard 去重（阈值 0.72）、日程区间重叠冲突检测。
- **计量与可观测**：按模型单价估算 token 成本，看板聚合处理量、成功率、工具分布、
  平均延迟；LLM 客户端带熔断器（连续失败 5 次打开、冷却 30 秒半开）。
- **多邮箱账户管理**：账户（QQ/163/126/Gmail/Outlook/阿里/自定义）持久化到
  `mail_accounts` 表，按邮箱后缀自动填充 IMAP/SMTP 参数；设置页支持增删改、
  启用开关、授权码脱敏回显与「测试连接」（IMAP login 校验，不保存也可测）；
  工厂按「账户表 → .env 单账户 → Mock」优先级取适配器，多账户互不影响。
- **真实邮件同步与分板块**：手动触发同步，IMAP 按 UID 增量拉取、
  `(account_id, message_uid)` 唯一索引去重，新邮件入库即自动打基础意图标签；
  首页按启用账户动态生成板块（每个账户一个，含服务商、邮箱、数量、同步时间），
  未配置时保留「本地演示」板块，Mock 与真实账户可共存，离线演示不被破坏。
- **Agent 处理过程实时可视化**：日志写入时经可插拔钩子广播到进程内事件总线，
  SSE 端点 `/api/emails/{id}/process` 以 `run_id` 为频道、线程安全推送；首页时间线
  逐条点亮接收邮件→智能分析→动作规划→人工确认/工具调用→反思→完成，节点带状态、
  时间戳与可展开参数，SSE 不可用时降级为结束后一次性渲染。
- **真实邮件通道底座**：工厂按 `MAIL_SOURCE` 在 Mock 与 IMAP/SMTP 间切换，授权码
  登录、完整 MIME 解析、UID 幂等拉取，无配置时自动回退 Mock，离线可演示。
- **提醒闭环**：提醒与日程同表、用 kind 区分，按需扫描到点/逾期并汇总逾期待办，
  独立提醒中心支持标记完成，无需常驻进程。

## 四、配置真实大模型（可选）

复制 `.env.example` 为 `.env` 并填写，两种方式任选：

- 直接指定兼容端点：`API_BASE_URL` + `API_KEY`；
- 或用预设厂商：`PROVIDER=deepseek`（另有 `qwen`、`zhipu`）。

预设国内厂商：

| 厂商 | 端点 | 对话模型 | 嵌入模型 |
| --- | --- | --- | --- |
| DeepSeek | https://api.deepseek.com/v1 | deepseek-chat、deepseek-reasoner | 无 |
| 通义千问 | https://dashscope.aliyuncs.com/compatible-mode/v1 | qwen-plus、qwen-turbo、qwen-max | text-embedding-v3 |
| 智谱 GLM | https://open.bigmodel.cn/api/paas/v4 | glm-4-plus、glm-4-flash、glm-4-air | embedding-3 |

模型自动探测：系统调用 `GET /models` 拉取可用模型，`MODEL_NAME` 留空时按任务
多模型路由（轻量任务优先 flash/turbo，复杂规划优先 plus）。验证连通性：

```powershell
python -m scripts.check_models
```

运行模式 `APP_MODE`：`auto`（有密钥用真实模型，无则离线，默认）、`llm`、`offline`。
网络异常或接口失败时熔断器打开并自动降级离线规则引擎，系统不中断。

## 五、安全开关

默认本地演示不强制登录；如需在网络环境启用，设置环境变量：

- `ENABLE_AUTH=1`：开启登录认证（`AUTH_USER`/`AUTH_PASSWORD`，默认 admin/admin123）。
- 提示注入检测、敏感脱敏、接口限流（默认每 IP 每分钟 120 次）默认生效。

## 六、实验复现（真实结果，非 MOCK）

```powershell
# 在 AgentSystem/ 目录：逐封跑完整系统并自动确认，产出真实预测（会重建开发库）
uv run --directory code python -m scripts.run_pipeline

# 在 AgentSystem/ 目录：指标绘图、消融实验、错误分析、LLM 评分
uv run --directory experiments python evaluate_real.py
uv run --directory experiments python ablation.py
uv run --directory experiments python error_analysis.py
uv run --directory experiments python judge_eval.py
```

真实结果（离线规则引擎，确定性可复现）：

| 指标 | 普通基线 | 智能体 |
| --- | --- | --- |
| 意图分类准确率 | 0.8438 | 1.0000 |
| 待办精确率 | 0.7368 | 1.0000 |
| 待办召回率 | 0.8750 | 1.0000 |
| 待办 F1 | 0.8000 | 1.0000 |
| 时间解析准确率 | 0.2500 | 0.9375 |
| 工具调用成功率 | 不适用 | 1.0000 |

消融实验（`ablation_results.json`，每个变体 3 次，均值±标准差）量化去工具、
去 RAG、去反思的能力差异。原 `experiments/evaluate.py` 与 `figures/` 为早期
MOCK，保留作对照，论文第 6 章引用 `figures/real/` 真实结果。

## 七、Docker 部署

`code/requirements.txt` 由 `uv.lock` 导出，容器安装的版本与本地 uv 环境一致。

```powershell
cd code
docker build -t mail-agent .
docker run -p 8000:8000 mail-agent
```

## 八、测试

```powershell
# 在 AgentSystem/ 目录
uv run --directory code python -m unittest discover -s tests
```

共 20 个用例（含 5 个提醒服务测试），覆盖时间解析、工具校验与权限分级、确认拦截、
提醒状态流转与重试回退；测试强制离线并使用独立临时库，不依赖网络、不影响开发库。
各优化模块另有 `scripts/check_*.py` 检查脚本（security、stream、dashboard、memory 等）。

## 九、已知数据瑕疵

测试集文档将基准日 2026-11-05 描述为「周三」，该日真实为周四。金标准中
id=15「本周三下班前」的 deadline_iso 写为 2026-11-05T18:00，系统按真实日历
解析为 2026-11-04T18:00，故时间准确率为 15/16。系统解析符合真实日历，
建议修正论文中「recv_date=2026-11-05（周三）」为周四，并将该案例作为
错误分析中的「金标准标注瑕疵」说明。

## 十、目录结构

```
code/
├─ app.py            # 启动入口（中间件/登录/限流）
├─ config.py         # 配置与厂商预设
├─ security/         # 认证、注入防护、脱敏、限流
├─ db/               # 建表脚本、迁移、索引、数据访问
├─ ingestion/        # 数据接入层（Mock/IMAP/SMTP 适配器、工厂、服务商预设、解析）
├─ services/         # 提醒扫描、账户管理、邮件同步、事件总线等服务
├─ intelligence/     # 提示词中心、输出守卫、LLM 客户端、离线引擎
├─ agent/            # 多轮 ReAct 状态机
├─ tools/            # 工具注册、7 工具、RAG 记忆、约束、计量
├─ web/              # 工作台路由、板块/视图组装、模板、静态资源
├─ scripts/          # 建库、检查、管线脚本
└─ tests/            # 单元测试
```
