"""
1. PlannerAgent（规划与路由智能体）
职责：分析用户自然语言问题，识别涉及的数据源，将复杂问题拆解为子任务并路由给对应的专项 Agent。
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from src.agents.base import AgentStep, BaseAgent


PLANNER_SYSTEM_PROMPT = """你是一个多数据源智能问数系统的规划与路由智能体（PlannerAgent）。
系统接入了 3 个异构数据源，分别由 3 个专项 Agent 负责：
1. sql_agent：负责查询 SQLite 关系型数据库（sales.db），包含两张表：
   - orders(order_id, order_date, customer_id, region, product_id, product_name, category, quantity, unit_price, amount, status)
   - customers(customer_id, customer_name, region, vip_level, register_date)
   适用场景：销售额、订单量、月度趋势、大区业绩、退货率、客户/会员分布、商品销量排行。
2. table_agent：负责查询 CSV 表格文件（inventory.csv），包含字段：
   - product_id, product_name, category, unit_cost(进货成本), list_price(标价), stock_qty(当前库存), safety_stock(安全库存线), supplier(供应商)
   适用场景：库存查询、低库存预警、进货成本、毛利/毛利率核算、供应商信息。
3. doc_agent：负责检索企业业务规范文档（business_rules.md），包含：
   - 有效销售额/退货率/毛利率等指标口径定义、低库存与P0紧急补货规则、2026上半年各大区KPI目标、618促销与会员政策。
   适用场景：指标口径确认、KPI达成评估、补货优先级规则、退货率警戒线等需要业务规则辅助的问题。

请根据用户问题，输出严格合法的 JSON，格式如下：
{
  "thought": "简要说明你对问题的理解与协作拆解思路（1-2句话）",
  "agents": ["sql_agent", "table_agent", "doc_agent"],
  "subtasks": {
    "sql_agent": "给 SQLAgent 的具体子任务（若不需要则省略）",
    "table_agent": "给 TableAgent 的具体子任务（若不需要则省略）",
    "doc_agent": "给 DocAgent 的具体子任务（若不需要则省略）"
  }
}
注意：只选择真正需要的 Agent，不要多余调用。"""


class PlannerAgent(BaseAgent):
    name = "PlannerAgent"
    role = "任务规划与数据源路由"

    def run(self, query: str, context: Optional[Dict[str, Any]] = None) -> AgentStep:
        if self.llm.is_llm_enabled:
            try:
                plan = self.llm.chat_json(PLANNER_SYSTEM_PROMPT, f"用户问题：{query}")
                agents = [a for a in plan.get("agents", []) if a in {"sql_agent", "table_agent", "doc_agent"}]
                if not agents:
                    agents = ["sql_agent"]
                subtasks = plan.get("subtasks", {})
                thought = plan.get("thought", "已完成意图识别与任务拆解。")
                return AgentStep(
                    agent_name=self.name,
                    role=self.role,
                    status="success",
                    summary=f"路由决策：调用 {', '.join(agents)}",
                    detail={"thought": thought, "agents": agents, "subtasks": subtasks},
                    data={"agents": agents, "subtasks": subtasks, "thought": thought},
                )
            except Exception as exc:
                # 若 LLM JSON 解析异常，平滑降级为规则路由，保障系统可用性
                plan = self._rule_based_plan(query)
                plan["fallback_reason"] = f"LLM 规划解析失败({exc})，已自动降级为规则路由"
                return AgentStep(
                    agent_name=self.name,
                    role=self.role,
                    status="success",
                    summary=f"路由决策（降级）：调用 {', '.join(plan['agents'])}",
                    detail=plan,
                    data=plan,
                )

        # 离线演示模式：基于规则的意图识别与任务路由
        plan = self._rule_based_plan(query)
        return AgentStep(
            agent_name=self.name,
            role=self.role,
            status="success",
            summary=f"路由决策：调用 {', '.join(plan['agents'])}",
            detail=plan,
            data=plan,
        )

    @staticmethod
    def _rule_based_plan(query: str) -> Dict[str, Any]:
        q = query.lower()
        agents = []
        subtasks: Dict[str, str] = {}

        need_sql = any(k in q for k in [
            "销售", "订单", "趋势", "每月", "月度", "大区", "地区", "退货",
            "销量", "客户", "会员", "kpi", "目标", "达成", "毛利", "利润", "补货", "热门", "排行"
        ])
        need_table = any(k in q for k in [
            "库存", "补货", "缺货", "预警", "成本", "毛利", "利润", "供应商", "安全库存", "csv"
        ])
        need_doc = any(k in q for k in [
            "口径", "规则", "定义", "kpi", "目标", "达成", "警戒", "补货",
            "p0", "促销", "618", "6月", "原因", "有效销售额", "政策", "标准", "毛利"
        ])

        if need_sql:
            agents.append("sql_agent")
            subtasks["sql_agent"] = f"查询数据库以回答：{query}"
        if need_table:
            agents.append("table_agent")
            subtasks["table_agent"] = f"分析商品表格以回答：{query}"
        if need_doc:
            agents.append("doc_agent")
            subtasks["doc_agent"] = f"检索业务规范文档以回答：{query}"

        # 兜底：若都没命中，默认查 SQL + Doc
        if not agents:
            agents = ["sql_agent", "doc_agent"]
            subtasks["sql_agent"] = f"查询销售数据库概览数据以回答：{query}"
            subtasks["doc_agent"] = f"检索业务规则文档中与「{query}」相关的说明"

        thought = f"识别到用户问题涉及 {len(agents)} 类数据源，已拆分任务并分发给：{'、'.join(agents)}。"
        return {"thought": thought, "agents": agents, "subtasks": subtasks}
