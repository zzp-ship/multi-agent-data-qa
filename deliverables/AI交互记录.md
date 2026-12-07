# AI 交互记录（含关键迭代节点标注）

> **项目名称**：基于 Agent 协作的多数据源智能问数系统设计与实现  
> **协作工具**：Antigravity AI 编程助手  
> **说明**：本记录完整还原了本项目从 0 到 1 需求构思、编码实现、测试排错、环境适配改造直至最终部署交付的全过程，并标注了 **6 个关键迭代节点**。

---

## 迭代节点 1：需求确立与轻量化架构设计（从 0 到初版方案）

### 用户提问
> 我是一个学生需要完成一份课程大作业是一个项目 题目叫做基于 Agent 协作的多数据源智能问数系统设计与实现 帮我从零到实现把不需要做得很复杂站在学生的角度去完成

### AI 响应与产出摘要
- 站在学生课程大作业角度，避开 Kafka/Hadoop/K8s 等重型企业中间件，确定了**纯 Python、零数据库安装成本**的轻量级架构：
  - **三类异构数据源**：SQLite（`sales.db` 订单与客户库）+ CSV（`inventory.csv` 商品库存与成本表）+ Markdown（`business_rules.md` 指标口径与 KPI 文档）。
  - **5 个专项 Agent 协作流水线**：`PlannerAgent`（规划路由）→ `DocAgent`（口径检索）→ `SQLAgent`（数据库问数与只读校验）→ `TableAgent`（CSV 表格分析）→ `AnalystAgent`（跨源融合计算与可视化）。
  - **双模式运行机制**：支持在线大模型（DeepSeek / 通义千问 / 智谱 / OpenAI）与零配置离线演示模式（答辩断网兜底）。
- 完成了目录创建、数据初始化脚本 `data/init_data.py`、5 个 Agent 模块、`src/orchestrator.py` 调度器及初版 Streamlit 前端 `app.py`。

---

## 迭代节点 2：自动化测试暴露路由 Bug 与精准修复（质量迭代）

### 迭代触发点
运行端到端自动化验证脚本 `tests/test_pipeline.py` 时，发现三处细微路由问题：
1. “分析 2026 年 1-6 月的月度有效销售额趋势，说明 6 月变化原因”未触发 `DocAgent` 去检索 618 促销政策；
2. `PlannerAgent` 生成给 `TableAgent` 的子任务文本中自带“预警”二字，导致“毛利核算”场景误触发低库存过滤（只返回了 4 行而不是 8 行）；
3. “退货率”问题中的“货”字误触发了 `TableAgent`。

### AI 优化与验证结果
- 修改 `src/agents/planner.py`：
  - 扩充 `DocAgent` 触发词（补充“原因”“6月”“有效销售额”）；
  - 精简子任务描述模板，避免向子任务注入无关触发词；
  - 移除 `TableAgent` 规则中的单字 `"货"`。
- 重新运行 `tests/test_pipeline.py`，**5 个单源/双源/三源协作场景及 SQL 只读安全拦截全部 6/6 通过**。

---

## 迭代节点 3：本地运行环境报错排查与依赖诊断

### 用户反馈（截图）
用户在 PowerShell 运行 `streamlit run app.py` 报错：
`streamlit : 无法将“streamlit”项识别为 cmdlet、函数、脚本文件或可运行程序的名称。`

### AI 响应
- 检查本地环境确认尚未安装 `streamlit` 和 `plotly`，指导用户使用 `python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple` 安装并用 `python -m streamlit run app.py` 启动。

---

## 迭代节点 4：装包受阻后的前后端架构重构（关键技术转折点）

### 用户反馈（截图）
执行 `pip install` 时报错：
`ERROR: Could not find a version that satisfies the requirement streamlit>=1.38.0 (from versions: none)`

### AI 诊断与架构升级
- 排查用户本机已安装的 Python 包列表（`python -m pip list`），发现本机已预装 **`fastapi 0.137.1`**、**`uvicorn 0.49.0`**、**`pandas 3.0.3`**、**`openai 2.42.0`**。
- **关键决策**：放弃强依赖 `streamlit`/`plotly`，直接基于本机已有包重构为 **FastAPI + 原生 HTML/CSS/JS + 内置 SVG 图表** 的前后端分离应用 `web_app.py`：
  - 零额外依赖，`python web_app.py` 一键启动并自动打开浏览器；
  - 纯原生 SVG 渲染柱状图、分组对比柱状图和折线图，彻底摆脱外部 CDN 依赖；
  - 通过直接调用路由函数完成接口自动化验证，一次通过。

---

## 迭代节点 5：数据模型与系统设计核心概念深化（面向答辩准备）

### 用户连续追问
1. “多数据源浏览器是为了给我看接入的多数据源里的数据是吗”
2. “就是这三个数据源都是描述同一批产品的状态”
3. “销量 `data/sales.db` 在这里面哪里看”
4. （截图询问）“`quantity`、`unit_price`、`amount` 这三个什么意思”
5. “为什么不搞一个数据库管理系统 SQLite 要搞三个，可以一个数据库管理系统里面放这三个数据库吗，这样是不是不好呀”
6. “CSV 和 Markdown 这两个不是数据库管理系统吧”
7. “SQLite 是 DBMS 吧？”

### AI 解答与知识沉淀
- 逐一厘清了以下核心概念并提炼为答辩话术：
  - `orders` 表是交易流水明细，`amount = quantity × unit_price`，商品总销量是通过 `SQLAgent` 聚合 `SUM(quantity)` 实时计算得出；
  - 三个数据源从“交易、库存成本、制度规则”三个侧面描述同一批商品，通过 `product_id` 跨源关联；
  - 明确区分 **DBMS（关系型数据库管理系统，如 SQLite）** 与 **广义多数据源（结构化数据库 + 半结构化 CSV + 非结构化 Markdown 文档）**，阐明保留异构多源对体现“Multi-Agent 协作”和贴近企业数据孤岛的必要性。

---

## 迭代节点 6：对齐课程提交规范与 GitHub Pages 在线部署改造（最终交付）

### 用户请求（上传作业提交要求截图）
> 帮我按照图片里的要求完成把，补充材料就不用做了

图片要求提交：a) 《人工智能基础与应用》实验报告；b) 作品源代码（网页项目需部署到 GitHub Pages，代码类作品需附运行说明）；c) AI 交互记录（标注关键迭代节点）。

### AI 最终产出
1. 生成规范的课程实验报告：`deliverables/《人工智能基础与应用》实验报告.md`；
2. 生成带 6 个关键迭代节点标注的完整文档：`deliverables/AI交互记录.md`；
3. 为同时满足“GitHub Pages 在线可访问”要求，将完整数据集与 5-Agent 协作引擎移植为纯前端静态页面 **`docs/index.html`**（无需后端即可在 GitHub Pages 上完整体验 5 个多源协作问答、协作轨迹展示、SVG 图表与多数据源浏览器）；
4. 补充 `.gitignore` 并在 `README.md` 中完善本地运行说明与 GitHub Pages 一键开启指南。
