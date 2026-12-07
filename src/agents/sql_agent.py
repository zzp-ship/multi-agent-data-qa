"""
2. SQLAgent（关系型数据库问数智能体）
职责：自动读取 SQLite Schema -> 生成只读 SQL -> 安全校验 -> 执行查询 -> 异常自纠错重试。
"""

from __future__ import annotations

from pathlib import Path
import re
import sqlite3
from typing import Any, Dict, Optional, Tuple

import pandas as pd

from src.agents.base import AgentStep, BaseAgent
from src.llm_client import LLMClient


FORBIDDEN_SQL_KEYWORDS = re.compile(
    r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|ATTACH|DETACH|PRAGMA|REPLACE|CREATE|TRUNCATE)\b",
    flags=re.IGNORECASE,
)


class SQLAgent(BaseAgent):
    name = "SQLAgent"
    role = "关系型数据库问数 (SQLite)"

    def __init__(self, llm: LLMClient, db_path: Path):
        super().__init__(llm)
        self.db_path = db_path

    def get_schema_text(self) -> str:
        """动态自省读取 SQLite 表结构，供 Prompt 使用"""
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute("SELECT name, sql FROM sqlite_master WHERE type='table' ORDER BY name;")
        tables = cur.fetchall()
        conn.close()
        return "\n\n".join(f"-- Table: {name}\n{ddl};" for name, ddl in tables)

    @staticmethod
    def validate_readonly_sql(sql: str) -> Tuple[bool, str]:
        cleaned = sql.strip().rstrip(";")
        if not cleaned:
            return False, "SQL 语句为空"
        upper = cleaned.upper()
        if not (upper.startswith("SELECT") or upper.startswith("WITH")):
            return False, "安全拦截：仅允许执行 SELECT / WITH 只读查询语句"
        if FORBIDDEN_SQL_KEYWORDS.search(cleaned):
            return False, "安全拦截：检测到危险写操作关键词"
        if ";" in cleaned:
            return False, "安全拦截：禁止多语句拼接执行"
        return True, cleaned

    def execute_sql(self, sql: str) -> pd.DataFrame:
        ok, msg_or_sql = self.validate_readonly_sql(sql)
        if not ok:
            raise ValueError(msg_or_sql)
        conn = sqlite3.connect(self.db_path)
        try:
            df = pd.read_sql_query(msg_or_sql, conn)
            return df
        finally:
            conn.close()

    def run(self, query: str, context: Optional[Dict[str, Any]] = None) -> AgentStep:
        doc_hint = ""
        if context and context.get("doc_snippet"):
            doc_hint = f"\n参考业务口径：\n{context['doc_snippet']}"

        if self.llm.is_llm_enabled:
            return self._run_with_llm(query, doc_hint)
        return self._run_demo(query)

    def _run_with_llm(self, query: str, doc_hint: str) -> AgentStep:
        schema = self.get_schema_text()
        system_prompt = f"""你是精通 SQLite 的数据分析师（SQLAgent）。
请根据以下数据库表结构，为用户子任务生成一条准确的 SQLite SELECT 查询语句。
注意：
1. 只能输出一条合法的 SELECT 或 WITH 语句，不要包含任何 DDL/DML 写操作。
2. 有效销售额口径：仅统计 status = '已完成' 的订单（除非问题明确要求统计退货或全部订单）。
3. 字段别名尽量清晰（可使用中文或简洁英文），数值保留 2 位小数（ROUND(..., 2)）。
4. 只返回 JSON：{{"sql": "SELECT ...", "explanation": "简述查询思路"}}。

数据库 Schema：
{schema}
{doc_hint}"""

        last_error = ""
        sql = ""
        explanation = ""
        attempts = 0

        for attempt in range(1, 3):  # 最多尝试 2 次（含 1 次自纠错）
            attempts = attempt
            user_prompt = f"子任务：{query}"
            if last_error:
                user_prompt += f"\n\n上一次生成的 SQL 执行失败：\nSQL: {sql}\n错误信息: {last_error}\n请修正 SQL 并重新输出 JSON。"
            try:
                resp = self.llm.chat_json(system_prompt, user_prompt)
                sql = resp.get("sql", "").strip()
                explanation = resp.get("explanation", "已生成并执行 SQL 查询。")
                df = self.execute_sql(sql)
                return AgentStep(
                    agent_name=self.name,
                    role=self.role,
                    status="success",
                    summary=f"执行 SQL 成功，返回 {len(df)} 行数据（尝试 {attempts} 次）",
                    detail={"sql": sql, "explanation": explanation, "rows": len(df), "attempts": attempts},
                    data=df,
                )
            except Exception as exc:
                last_error = str(exc)

        return AgentStep(
            agent_name=self.name,
            role=self.role,
            status="error",
            summary=f"SQL 执行失败：{last_error}",
            detail={"sql": sql, "error": last_error, "attempts": attempts},
            data=pd.DataFrame(),
        )

    def _run_demo(self, query: str) -> AgentStep:
        """离线演示模式：根据问题语义选择精准的真实 SQLite 查询"""
        q = query.lower()

        if any(k in q for k in ["月", "趋势", "618", "变化"]):
            sql = """
SELECT
    substr(order_date, 1, 7) AS 月份,
    COUNT(order_id) AS 有效订单数,
    SUM(quantity) AS 销售件数,
    ROUND(SUM(amount), 2) AS 有效销售额
FROM orders
WHERE status = '已完成'
GROUP BY substr(order_date, 1, 7)
ORDER BY 月份 ASC
""".strip()
            explanation = "按月份统计 2026 年上半年已完成订单的销量与有效销售额趋势。"

        elif any(k in q for k in ["退货", "取消", "异常"]):
            sql = """
SELECT
    region AS 大区,
    COUNT(order_id) AS 总订单数,
    SUM(CASE WHEN status = '已退货' THEN 1 ELSE 0 END) AS 退货订单数,
    ROUND(100.0 * SUM(CASE WHEN status = '已退货' THEN 1 ELSE 0 END) / COUNT(order_id), 2) AS 退货率百分比
FROM orders
GROUP BY region
ORDER BY 退货率百分比 DESC
""".strip()
            explanation = "按大区统计总订单数、退货订单数及退货率（用于对照 10% 警戒线）。"

        elif any(k in q for k in ["毛利", "利润", "成本", "补货", "库存", "预警", "商品", "销量", "排行", "热销"]):
            sql = """
SELECT
    product_id,
    product_name AS 商品名称,
    category AS 品类,
    SUM(quantity) AS 有效销量,
    ROUND(SUM(amount), 2) AS 有效销售额
FROM orders
WHERE status = '已完成'
GROUP BY product_id, product_name, category
ORDER BY 有效销量 DESC
""".strip()
            explanation = "按商品汇总已完成订单的有效销量与有效销售额（可与 CSV 库存成本表跨源关联）。"

        elif any(k in q for k in ["会员", "客户", "vip", "金卡"]):
            sql = """
SELECT
    c.vip_level AS 会员等级,
    COUNT(DISTINCT c.customer_id) AS 客户数,
    COUNT(o.order_id) AS 有效订单数,
    ROUND(SUM(o.amount), 2) AS 有效销售额
FROM customers c
LEFT JOIN orders o ON c.customer_id = o.customer_id AND o.status = '已完成'
GROUP BY c.vip_level
ORDER BY 有效销售额 DESC
""".strip()
            explanation = "关联客户表与订单表，统计不同会员等级的消费贡献。"

        else:
            # 默认：各大区有效销售额汇总（支持 KPI 达成分析）
            sql = """
SELECT
    region AS 大区,
    COUNT(order_id) AS 有效订单数,
    SUM(quantity) AS 销售件数,
    ROUND(SUM(amount), 2) AS 有效销售额
FROM orders
WHERE status = '已完成'
GROUP BY region
ORDER BY 有效销售额 DESC
""".strip()
            explanation = "按大区统计 2026 年上半年已完成订单的有效销售额与订单量。"

        df = self.execute_sql(sql)
        return AgentStep(
            agent_name=self.name,
            role=self.role,
            status="success",
            summary=f"执行 SQL 成功，返回 {len(df)} 行数据",
            detail={"sql": sql, "explanation": explanation, "rows": len(df), "attempts": 1},
            data=df,
        )
