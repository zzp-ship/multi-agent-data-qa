# 基于 Agent 协作的多数据源智能问数系统设计与实现

面向高校课程大作业 / 毕业设计打造的轻量级 Multi-Agent 智能问数（ChatBI）系统。  
采用纯 Python 实现，零复杂中间件依赖，支持 **SQLite 关系型数据库 + CSV 表格文件 + Markdown 业务规范文档** 三类异构数据源的联合问数、跨源融合计算与自动可视化，并同时支持 **在线大模型模式**（DeepSeek / 通义千问 / 智谱 / OpenAI）与 **零配置离线演示模式**（答辩断网兜底）。

---

## 1. 系统整体架构

```mermaid
flowchart TD
    U["用户自然语言提问"] --> P["1. PlannerAgent<br/>意图识别 · 任务拆解 · 数据源路由"]
    P --> D["2. DocAgent<br/>Markdown 业务口径/KPI 检索 (轻量 RAG)"]
    P --> S["3. SQLAgent<br/>SQLite Text-to-SQL · 只读校验 · 自纠错"]
    P --> T["4. TableAgent<br/>CSV 库存/成本表分析 (Pandas)"]

    D -- "业务口径上下文" --> S
    D --> A["5. AnalystAgent<br/>跨源内存 Join 融合 · 图表推荐 · 业务结论生成"]
    S --> A
    T --> A

    A --> UI["Streamlit 交互前端<br/>协作轨迹追踪 + 数据明细表 + Plotly 图表"]
```

---

## 2. 项目目录结构

```text
multi-agent-data-qa/
├── app.py                     # Streamlit 前端入口（智能问数台 + 多数据源浏览器）
├── requirements.txt           # Python 依赖清单
├── README.md                  # 项目说明与课程大作业参考指南
├── data/                      # 模拟异构多数据源目录
│   ├── init_data.py           # 一键生成/重置 3 类模拟数据源
│   ├── sales.db               # [结构化] SQLite 订单表(orders) 与 客户表(customers)
│   ├── inventory.csv          # [半结构化] CSV 商品进货成本、库存与安全库存线
│   └── business_rules.md      # [非结构化] Markdown 指标口径、KPI 目标、补货与促销规则
├── src/                       # 多 Agent 协作核心引擎
│   ├── llm_client.py          # 统一 LLM 客户端（OpenAI 兼容接口 + 离线演示双模式）
│   ├── orchestrator.py        # MultiAgentOrchestrator 协作调度器
│   └── agents/
│       ├── base.py            # BaseAgent 基类与 AgentStep 协作轨迹数据结构
│       ├── planner.py         # PlannerAgent：任务规划与数据源路由
│       ├── sql_agent.py       # SQLAgent：Schema 自省、只读安全拦截、SQL 自纠错
│       ├── table_agent.py     # TableAgent：CSV 表格分析与预警计算
│       ├── doc_agent.py       # DocAgent：文档切块与业务规则检索
│       └── analyst_agent.py   # AnalystAgent：跨源关联融合、自动图表推荐与总结
└── tests/
    └── test_pipeline.py       # 端到端多源协作场景自动化验证脚本
```

---

## 3. 快速开始（3 步运行）

### 第 1 步：安装依赖
```bash
pip install -r requirements.txt
```

### 第 2 步：（可选）重新初始化模拟数据
项目已内置初始化逻辑，也可手动运行生成最新的模拟数据：
```bash
python data/init_data.py
```

### 第 3 步：启动 Web 界面
```bash
python web_app.py
```
启动后浏览器会自动打开 `http://127.0.0.1:8000` 页面（基于 FastAPI + 原生 SVG 图表，零额外前端依赖，离线也能完美渲染）。
（如果你本机安装了 Streamlit 和 Plotly，也可以运行 `python -m streamlit run app.py` 体验 Streamlit 版本。）

---

## 3.5 GitHub 上传与 GitHub Pages 在线部署指南

项目已内置纯静态在线演示页 `docs/index.html`（可通过 `python scripts/build_gh_pages.py` 重新生成），上传 GitHub 后 **30 秒即可开启在线访问**：

1. 在 GitHub 新建一个公开仓库（例如 `multi-agent-data-qa`）。
2. 在本项目根目录打开 PowerShell，依次执行：
   ```powershell
   git init
   git add .
   git commit -m "feat: 基于Agent协作的多数据源智能问数系统"
   git branch -M main
   git remote add origin https://github.com/<你的GitHub用户名>/multi-agent-data-qa.git
   git push -u origin main
   ```
3. 打开 GitHub 仓库页面 → 点击顶部 **Settings** → 左侧 **Pages**：
   - **Source** 选择 `Deploy from a branch`
   - **Branch** 选择 `main`，目录选择 **`/docs`**，点击 **Save**。
4. 等待约 1 分钟刷新页面，即可获得可正常访问的在线演示链接：  
   `https://<你的GitHub用户名>.github.io/multi-agent-data-qa/`

---

## 3.6 课程大作业交付材料清单（`deliverables/`）

- `deliverables/《人工智能基础与应用》实验报告.md`：按浙江工商大学官方模板编写的完整实验报告
- `deliverables/AI交互记录.md`：标注 6 个关键迭代节点的完整 AI 交互记录附件
- `docs/index.html`：零后端、可直接部署到 GitHub Pages 的在线交互演示版
- **默认离线演示模式**：无需 API Key，所有计算均基于真实 SQLite / CSV / Markdown 数据实时执行。
- **切换在线大模型模式**：在左侧边栏选择 DeepSeek / 通义千问 / 智谱 / OpenAI 并填入 API Key，即可体验纯 LLM 驱动的动态规划与 Text-to-SQL 自纠错。

---

## 4. 课程大作业报告 / 答辩参考结构

可以直接按以下 6 章来组织课程大作业报告和 PPT：

1. **引言与背景**：传统 BI 门槛高、企业数据分散在数据库/表格/制度文档中形成“数据孤岛”，单一 LLM 难以直接可靠地完成跨源精确计算。
2. **需求分析与多数据源建模**：介绍系统接入的 3 类异构数据源（SQLite、CSV、Markdown）及典型跨源业务场景（P0 紧急补货、毛利核算、KPI 达成分析）。
3. **系统总体架构与 Multi-Agent 协作设计**：
   - 画出上面的架构图，阐述“中心化编排 + 专项智能体分工”的设计思想。
   - 重点讲清 **上下文共享机制**：先由 `DocAgent` 检索业务口径（如有效销售额仅算 `已完成` 订单），再注入给 `SQLAgent`，避免“口径幻觉”。
4. **关键技术实现（答辩加分点）**：
   - **Text-to-SQL 安全与自纠错**：动态读取 SQLite Schema；正则拦截 `DROP/DELETE/UPDATE` 等危险写操作；执行报错时自动回传错误信息给 LLM 重试。
   - **跨源内存融合**：`AnalystAgent` 将 SQLite 聚合结果与 CSV 成本/库存表按 `product_id` 做关联，并结合 Markdown 规则完成二次指标计算。
   - **可观测性与降级兜底**：每一步输出结构化 `AgentStep` 轨迹在前端透明展示；在线模型异常或无网络时可平滑降级至本地演示模式。
5. **系统测试与效果展示**：运行 `python tests/test_pipeline.py` 附测试通过截图，并在 Web 界面对 5 个示例问题截图展示“协作轨迹 + 数据表 + 图表”。
6. **总结与展望**：未来可扩展接入 MySQL/PostgreSQL、引入向量数据库（Chroma/FAISS）支持海量文档、增加多轮追问记忆等。
