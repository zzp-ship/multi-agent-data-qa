"""
多 Agent 协作调度器（MultiAgentOrchestrator）
负责串联整个协作流水线：
  用户输入 -> PlannerAgent (规划与路由)
           -> DocAgent (优先检索口径，为下游提供业务上下文)
           -> SQLAgent / TableAgent (按规划执行异构数据源查询)
           -> AnalystAgent (跨源融合计算、图表推荐与结论生成)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from src.agents import (
    AgentStep,
    AnalystAgent,
    DocAgent,
    PlannerAgent,
    SQLAgent,
    TableAgent,
)
from src.llm_client import LLMClient, LLMConfig


@dataclass
class QAResponse:
    query: str
    answer: str
    steps: List[AgentStep] = field(default_factory=list)
    display_df: Optional[pd.DataFrame] = None
    chart_spec: Optional[Dict[str, Any]] = None


class MultiAgentOrchestrator:
    def __init__(self, data_dir: Path, llm_config: LLMConfig):
        self.data_dir = data_dir
        self.llm = LLMClient(llm_config)

        self.planner = PlannerAgent(self.llm)
        self.sql_agent = SQLAgent(self.llm, db_path=data_dir / "sales.db")
        self.table_agent = TableAgent(self.llm, csv_path=data_dir / "inventory.csv")
        self.doc_agent = DocAgent(self.llm, doc_path=data_dir / "business_rules.md")
        self.analyst = AnalystAgent(self.llm)

    def ask(self, query: str) -> QAResponse:
        steps: List[AgentStep] = []

        # 阶段 1：PlannerAgent 意图识别、任务拆解与路由
        plan_step = self.planner.run(query)
        steps.append(plan_step)
        selected_agents: List[str] = plan_step.data.get("agents", [])
        subtasks: Dict[str, str] = plan_step.data.get("subtasks", {})

        sql_df: Optional[pd.DataFrame] = None
        table_df: Optional[pd.DataFrame] = None
        doc_hits: List[Dict[str, Any]] = []
        doc_snippet = ""

        # 阶段 2：优先执行 DocAgent，将检索到的业务口径作为共享上下文传递给 SQLAgent / AnalystAgent
        if "doc_agent" in selected_agents:
            doc_step = self.doc_agent.run(subtasks.get("doc_agent", query))
            steps.append(doc_step)
            doc_hits = doc_step.data or []
            doc_snippet = doc_step.detail.get("snippet", "")

        # 阶段 3：执行结构化/半结构化数据源 Agent
        if "sql_agent" in selected_agents:
            sql_step = self.sql_agent.run(
                subtasks.get("sql_agent", query),
                context={"doc_snippet": doc_snippet},
            )
            steps.append(sql_step)
            if isinstance(sql_step.data, pd.DataFrame):
                sql_df = sql_step.data

        if "table_agent" in selected_agents:
            table_step = self.table_agent.run(subtasks.get("table_agent", query))
            steps.append(table_step)
            if isinstance(table_step.data, pd.DataFrame):
                table_df = table_step.data

        # 阶段 4：AnalystAgent 跨源融合、生成分析结论与可视化图表
        analyst_step = self.analyst.run(
            query,
            context={
                "sql_df": sql_df,
                "table_df": table_df,
                "doc_hits": doc_hits,
            },
        )
        steps.append(analyst_step)

        result_data = analyst_step.data or {}
        return QAResponse(
            query=query,
            answer=result_data.get("answer", "未生成有效回答。"),
            steps=steps,
            display_df=result_data.get("display_df"),
            chart_spec=result_data.get("chart_spec"),
        )
