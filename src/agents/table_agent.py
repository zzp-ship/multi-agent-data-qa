"""
3. TableAgent（表格文件分析智能体）
职责：读取本地 CSV 表格文件（inventory.csv），执行安全的 Pandas 筛选、排序与统计分析。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

from src.agents.base import AgentStep, BaseAgent
from src.llm_client import LLMClient


class TableAgent(BaseAgent):
    name = "TableAgent"
    role = "表格文件分析 (CSV / Pandas)"

    def __init__(self, llm: LLMClient, csv_path: Path):
        super().__init__(llm)
        self.csv_path = csv_path

    def load_df(self) -> pd.DataFrame:
        return pd.read_csv(self.csv_path)

    def run(self, query: str, context: Optional[Dict[str, Any]] = None) -> AgentStep:
        df = self.load_df()
        q = query.lower()

        # 计算派生列：是否触发低库存预警、库存缺口
        enriched = df.copy()
        enriched["库存缺口"] = (enriched["safety_stock"] - enriched["stock_qty"]).clip(lower=0)
        enriched["库存状态"] = enriched.apply(
            lambda r: "低库存预警" if r["stock_qty"] < r["safety_stock"] else "库存充足",
            axis=1,
        )
        enriched["标价毛利率%"] = ((enriched["list_price"] - enriched["unit_cost"]) / enriched["list_price"] * 100).round(2)

        if any(k in q for k in ["预警", "补货", "缺货", "低库存", "安全库存"]):
            result = enriched[enriched["stock_qty"] < enriched["safety_stock"]].sort_values(
                by="库存缺口", ascending=False
            )[["product_id", "product_name", "category", "stock_qty", "safety_stock", "库存缺口", "supplier", "库存状态"]]
            code_desc = "df[df['stock_qty'] < df['safety_stock']].sort_values(by='库存缺口', ascending=False)"
            summary = f"筛查出 {len(result)} 款低于安全库存线的预警商品"
        elif any(k in q for k in ["供应商"]):
            result = (
                enriched.groupby("supplier", as_index=False)
                .agg(商品数=("product_id", "count"), 总库存=("stock_qty", "sum"), 预警商品数=("库存状态", lambda s: (s == "低库存预警").sum()))
                .sort_values(by="预警商品数", ascending=False)
            )
            code_desc = "df.groupby('supplier').agg(商品数, 总库存, 预警商品数)"
            summary = f"按供应商汇总完成，共 {len(result)} 家供应商"
        else:
            # 返回全量成本、库存与标价毛利数据，方便与 SQL 销售表跨源关联
            result = enriched[[
                "product_id", "product_name", "category", "unit_cost", "list_price",
                "stock_qty", "safety_stock", "库存状态", "标价毛利率%", "supplier"
            ]]
            code_desc = "读取全量商品成本、库存与安全库存线，计算库存状态与理论毛利率"
            summary = f"已加载并分析 {len(result)} 款商品的库存与成本明细"

        return AgentStep(
            agent_name=self.name,
            role=self.role,
            status="success",
            summary=summary,
            detail={
                "source_file": self.csv_path.name,
                "operation": code_desc,
                "rows": len(result),
            },
            data=result.reset_index(drop=True),
        )
