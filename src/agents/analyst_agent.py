"""
5. AnalystAgent（多源融合汇总与可视化智能体）
职责：
1. 对来自 SQLAgent、TableAgent、DocAgent 的异构结果进行跨源关联与二次计算（如毛利核算、P0补货识别、KPI达成率）。
2. 自动推荐最合适的可视化图表配置（柱状图/折线图/分组柱状图）。
3. 生成结构清晰、面向业务决策的自然语言分析结论。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from src.agents.base import AgentStep, BaseAgent


class AnalystAgent(BaseAgent):
    name = "AnalystAgent"
    role = "多源融合分析与可视化生成"

    def run(self, query: str, context: Optional[Dict[str, Any]] = None) -> AgentStep:
        ctx = context or {}
        sql_df: Optional[pd.DataFrame] = ctx.get("sql_df")
        table_df: Optional[pd.DataFrame] = ctx.get("table_df")
        doc_hits: List[Dict[str, Any]] = ctx.get("doc_hits") or []
        doc_text = "\n\n".join(h["content"] for h in doc_hits)

        # 1. 尝试执行跨数据源融合计算（SQL + CSV 或 SQL + Doc）
        merged_df, fusion_note = self._cross_source_fusion(query, sql_df, table_df, doc_text)

        # 确定用于展示和绘图的主结果表
        display_df = merged_df
        if display_df is None or display_df.empty:
            if sql_df is not None and not sql_df.empty:
                display_df = sql_df
            elif table_df is not None and not table_df.empty:
                display_df = table_df
            else:
                display_df = pd.DataFrame()

        # 2. 自动推荐图表配置
        chart_spec = self._infer_chart_spec(query, display_df)

        # 3. 生成自然语言分析结论
        if self.llm.is_llm_enabled:
            answer = self._synthesize_with_llm(query, sql_df, table_df, merged_df, doc_text, fusion_note)
        else:
            answer = self._synthesize_demo(query, sql_df, table_df, merged_df, doc_text, fusion_note)

        return AgentStep(
            agent_name=self.name,
            role=self.role,
            status="success",
            summary=f"多源分析完成" + (f"（含跨源融合：{fusion_note}）" if fusion_note else ""),
            detail={
                "fusion_note": fusion_note or "单源或并行汇总展示",
                "chart_spec": chart_spec,
            },
            data={
                "answer": answer,
                "display_df": display_df,
                "chart_spec": chart_spec,
            },
        )

    @staticmethod
    def _cross_source_fusion(
        query: str,
        sql_df: Optional[pd.DataFrame],
        table_df: Optional[pd.DataFrame],
        doc_text: str,
    ) -> Tuple[Optional[pd.DataFrame], str]:
        """将异构数据源的中间结果在内存中进行关联计算"""
        q = query.lower()

        # 场景 A：SQL 销量/销售额 + CSV 成本库存表 -> 跨源联合分析（毛利 / P0 紧急补货）
        if (
            sql_df is not None
            and not sql_df.empty
            and table_df is not None
            and not table_df.empty
            and "product_id" in sql_df.columns
            and "product_id" in table_df.columns
        ):
            # 去重列名，保留 SQL 的销量销售额 + CSV 的成本库存
            extra_cols = [c for c in table_df.columns if c not in sql_df.columns or c == "product_id"]
            merged = pd.merge(sql_df, table_df[extra_cols], on="product_id", how="inner")

            if any(k in q for k in ["毛利", "利润", "成本"]) and "有效销量" in merged.columns and "unit_cost" in merged.columns:
                merged["总成本"] = (merged["有效销量"] * merged["unit_cost"]).round(2)
                merged["实际毛利"] = (merged["有效销售额"] - merged["总成本"]).round(2)
                merged["实际毛利率%"] = (merged["实际毛利"] / merged["有效销售额"] * 100).round(2)
                merged["高毛利达标"] = merged["实际毛利率%"].apply(lambda x: "是 (≥45%)" if x >= 45 else "否")
                cols = [
                    "product_id", "商品名称", "品类", "有效销量", "有效销售额",
                    "unit_cost", "总成本", "实际毛利", "实际毛利率%", "高毛利达标"
                ]
                existing = [c for c in cols if c in merged.columns]
                merged = merged[existing].sort_values(by="实际毛利", ascending=False).reset_index(drop=True)
                return merged, "SQLite 订单销售额 × CSV 进货成本 × 文档高毛利口径(≥45%)"

            if any(k in q for k in ["补货", "预警", "p0", "库存"]) and "有效销量" in merged.columns:
                merged = merged.sort_values(by="有效销量", ascending=False).reset_index(drop=True)
                merged["销量排名"] = merged.index + 1
                merged["补货优先级"] = merged.apply(
                    lambda r: "P0 紧急补货"
                    if (r.get("stock_qty", 999) < r.get("safety_stock", 0) and r["销量排名"] <= 5)
                    else ("普通补货" if r.get("stock_qty", 999) < r.get("safety_stock", 0) else "暂无需补货"),
                    axis=1,
                )
                cols = [
                    "销量排名", "product_id", "商品名称", "有效销量",
                    "stock_qty", "safety_stock", "supplier", "补货优先级"
                ]
                existing = [c for c in cols if c in merged.columns]
                return merged[existing], "SQLite 销量排行 × CSV 库存预警 × 文档 P0 紧急补货规则"

        # 场景 B：SQL 大区销售额 + Doc 文档中的大区 KPI 目标 -> 自动解析目标并计算达成率
        if (
            sql_df is not None
            and not sql_df.empty
            and "大区" in sql_df.columns
            and "有效销售额" in sql_df.columns
            and any(k in q for k in ["kpi", "目标", "达成"])
            and doc_text
        ):
            kpi_map: Dict[str, float] = {}
            for region in ["华东", "华南", "华北", "西南"]:
                m = re.search(rf"{region}区.*?([\d,]+)\s*元", doc_text)
                if m:
                    kpi_map[region] = float(m.group(1).replace(",", ""))
            if kpi_map:
                merged = sql_df.copy()
                merged["KPI目标"] = merged["大区"].map(kpi_map)
                merged["达成率%"] = (merged["有效销售额"] / merged["KPI目标"] * 100).round(2)
                merged["达标状态"] = merged["达成率%"].apply(lambda x: "已达标" if pd.notna(x) and x >= 100 else "未达标")
                return merged, "SQLite 大区有效销售额 × 业务文档 KPI 考核目标"

        return None, ""

    @staticmethod
    def _infer_chart_spec(query: str, df: pd.DataFrame) -> Optional[Dict[str, Any]]:
        """根据结果表结构自动推断可视化图表类型与坐标轴"""
        if df is None or df.empty or len(df) < 2:
            return None

        cols = list(df.columns)
        numeric_cols = [
            c for c in cols
            if pd.api.types.is_numeric_dtype(df[c]) and c not in {"销量排名", "unit_cost"}
        ]
        cat_cols = [c for c in cols if not pd.api.types.is_numeric_dtype(df[c]) and c != "product_id"]

        if not numeric_cols or not cat_cols:
            return None

        x_col = cat_cols[0]
        # 优先选择更具业务意义的展示维度
        for preferred_x in ["月份", "大区", "商品名称", "product_name", "会员等级", "supplier"]:
            if preferred_x in cols:
                x_col = preferred_x
                break

        # 折线图：月份趋势
        if x_col == "月份" or any(k in query for k in ["趋势", "月度", "变化"]):
            y_col = "有效销售额" if "有效销售额" in numeric_cols else numeric_cols[-1]
            return {"type": "line", "x": x_col, "y": [y_col], "title": f"{x_col}与{y_col}变化趋势"}

        # 对比柱状图：销售额 vs KPI 目标
        if "有效销售额" in numeric_cols and "KPI目标" in numeric_cols:
            return {"type": "bar", "x": x_col, "y": ["有效销售额", "KPI目标"], "title": "各大区有效销售额 vs KPI 目标对比"}

        # 对比柱状图：当前库存 vs 安全库存
        if "stock_qty" in numeric_cols and "safety_stock" in numeric_cols:
            return {"type": "bar", "x": x_col, "y": ["stock_qty", "safety_stock"], "title": "商品当前库存 vs 安全库存预警线"}

        # 单指标柱状图：优先选核心业务指标
        y_col = numeric_cols[0]
        for preferred_y in ["实际毛利", "有效销售额", "退货率百分比", "库存缺口", "有效销量"]:
            if preferred_y in numeric_cols:
                y_col = preferred_y
                break
        return {"type": "bar", "x": x_col, "y": [y_col], "title": f"各{x_col}的{y_col}分布"}

    @staticmethod
    def _df_to_markdown(df: pd.DataFrame) -> str:
        """零依赖将 DataFrame 转为 Markdown 表格（避免依赖 tabulate）"""
        cols = [str(c) for c in df.columns]
        header = "| " + " | ".join(cols) + " |"
        sep = "| " + " | ".join(["---"] * len(cols)) + " |"
        rows = [
            "| " + " | ".join(str(v) for v in row) + " |"
            for row in df.itertuples(index=False, name=None)
        ]
        return "\n".join([header, sep, *rows])

    def _synthesize_with_llm(
        self,
        query: str,
        sql_df: Optional[pd.DataFrame],
        table_df: Optional[pd.DataFrame],
        merged_df: Optional[pd.DataFrame],
        doc_text: str,
        fusion_note: str,
    ) -> str:
        parts = [f"用户问题：{query}"]
        if fusion_note:
            parts.append(f"【跨源融合说明】{fusion_note}")
        if merged_df is not None and not merged_df.empty:
            parts.append(f"【融合后核心结果表】\n{self._df_to_markdown(merged_df)}")
        else:
            if sql_df is not None and not sql_df.empty:
                parts.append(f"【SQLite 查询结果】\n{self._df_to_markdown(sql_df)}")
            if table_df is not None and not table_df.empty:
                parts.append(f"【CSV 表格分析结果】\n{self._df_to_markdown(table_df)}")
        if doc_text:
            parts.append(f"【参考业务规范文档】\n{doc_text}")

        system_prompt = """你是企业级智能问数系统的汇总分析专家（AnalystAgent）。
请严格基于提供的多数据源查询结果与业务规范，用清晰、简洁的中文输出最终回答：
1. 先用 1-2 句话给出**核心结论**（直接回答用户问题）。
2. 用要点列出**关键数据支撑**（引用准确数字，不要编造任何未出现的数据）。
3. 结合业务规则（如 KPI 目标、10% 退货警戒线、45% 高毛利标准、P0 补货规则）给出 **1-2 条可落地的业务建议**。"""
        try:
            return self.llm.chat(system_prompt, "\n\n".join(parts))
        except Exception as exc:
            fallback = self._synthesize_demo(query, sql_df, table_df, merged_df, doc_text, fusion_note)
            return f"（提示：在线模型总结失败 `{exc}`，已自动切换为本地结构化分析）\n\n" + fallback

    @staticmethod
    def _synthesize_demo(
        query: str,
        sql_df: Optional[pd.DataFrame],
        table_df: Optional[pd.DataFrame],
        merged_df: Optional[pd.DataFrame],
        doc_text: str,
        fusion_note: str,
    ) -> str:
        """离线演示模式：基于真实查询数据自动生成条理清晰的分析结论"""
        lines: List[str] = []

        if merged_df is not None and not merged_df.empty:
            lines.append(f"### 核心分析结论（跨源融合：{fusion_note}）")
            if "实际毛利" in merged_df.columns:
                total_profit = merged_df["实际毛利"].sum()
                top_row = merged_df.iloc[0]
                high_margin = merged_df[merged_df["实际毛利率%"] >= 45]["商品名称"].tolist()
                lines.append(
                    f"- 本期融合计算总实际毛利为 **¥{total_profit:,.2f}**，其中毛利贡献最高的是 **{top_row['商品名称']}**（实际毛利 ¥{top_row['实际毛利']:,.2f}，毛利率 {top_row['实际毛利率%']}%）。"
                )
                if high_margin:
                    lines.append(f"- 按照业务规范（毛利率 ≥ 45% 为重点高毛利商品），达标商品共 **{len(high_margin)} 款**：{'、'.join(high_margin)}。")
                else:
                    lines.append("- 当前暂无商品实际毛利率达到 45% 重点高毛利门槛，建议关注 618 折扣对毛利的压缩影响。")
                lines.append("- **建议**：对高毛利商品加大推广投放，同时复盘低毛利单品的采购成本与促销折扣策略。")
                return "\n".join(lines)

            if "补货优先级" in merged_df.columns:
                p0_df = merged_df[merged_df["补货优先级"] == "P0 紧急补货"]
                normal_df = merged_df[merged_df["补货优先级"] == "普通补货"]
                if not p0_df.empty:
                    p0_names = "、".join(
                        f"{r['商品名称']}(销量第{r['销量排名']}, 库存{r['stock_qty']}/安全线{r['safety_stock']})"
                        for _, r in p0_df.iterrows()
                    )
                    lines.append(f"- 触发 **P0 紧急补货**（低库存预警且销量排名前 5）的商品共 **{len(p0_df)} 款**：{p0_names}。")
                else:
                    lines.append("- 当前暂无商品同时满足「低库存」且「销量前 5」的 P0 紧急补货条件。")
                if not normal_df.empty:
                    lines.append(f"- 另有 **{len(normal_df)} 款**商品触发普通低库存预警：{'、'.join(normal_df['商品名称'].tolist())}。")
                lines.append("- **建议**：依据《库存预警与补货规则》，请采购部在 **48 小时内**优先联系 P0 商品对应供应商安排紧急补货。")
                return "\n".join(lines)

            if "达成率%" in merged_df.columns:
                best = merged_df.sort_values(by="达成率%", ascending=False).iloc[0]
                passed = merged_df[merged_df["达成率%"] >= 100]["大区"].tolist()
                failed = merged_df[merged_df["达成率%"] < 100]["大区"].tolist()
                lines.append(
                    f"- 达成率最高的大区为 **{best['大区']}**（有效销售额 ¥{best['有效销售额']:,.2f}，目标 ¥{best['KPI目标']:,.0f}，达成率 **{best['达成率%']}%**）。"
                )
                lines.append(f"- 已完成上半年 KPI 目标的大区：{'、'.join(passed) if passed else '无'}；未达标大区：{'、'.join(failed) if failed else '无'}。")
                lines.append("- **建议**：针对未达标大区复盘客单价与转化率，借助 618 活动复购策略提升核心品类动销。")
                return "\n".join(lines)

        # 单源或常规汇总
        lines.append("### 核心分析结论")
        if sql_df is not None and not sql_df.empty:
            if "月份" in sql_df.columns and "有效销售额" in sql_df.columns:
                peak = sql_df.sort_values(by="有效销售额", ascending=False).iloc[0]
                total_sales = sql_df["有效销售额"].sum()
                lines.append(
                    f"- 2026 年上半年累计有效销售额为 **¥{total_sales:,.2f}**，销售峰值出现在 **{peak['月份']}**（¥{peak['有效销售额']:,.2f}，共 {peak['有效订单数']} 单）。"
                )
                lines.append("- 结合业务政策文档，6 月因「618 全站 9 折大促」带动订单量显著攀升。")
            elif "退货率百分比" in sql_df.columns:
                worst = sql_df.iloc[0]
                over_limit = sql_df[sql_df["退货率百分比"] > 10.0]["大区"].tolist()
                lines.append(
                    f"- 退货率最高的大区是 **{worst['大区']}**（退货率 **{worst['退货率百分比']}%**，退货 {worst['退货订单数']}/{worst['总订单数']} 单）。"
                )
                if over_limit:
                    lines.append(f"- **风险提示**：{'、'.join(over_limit)} 退货率超过公司 **10% 警戒线**，需重点排查物流与商品品控问题。")
                else:
                    lines.append("- 各大区退货率均控制在公司 **10% 警戒线**以内，整体履约质量良好。")
            else:
                lines.append(f"- SQLite 销售数据库查询共返回 **{len(sql_df)} 条**汇总记录，详见下方数据表与可视化图表。")

        if table_df is not None and not table_df.empty:
            if "库存缺口" in table_df.columns:
                names = "、".join(table_df["product_name"].tolist())
                lines.append(f"- CSV 库存表筛查发现 **{len(table_df)} 款**低库存预警商品：{names}，建议尽快安排补货。")
            else:
                lines.append(f"- CSV 表格分析共返回 **{len(table_df)} 条**商品库存与成本记录。")

        if doc_text and (sql_df is None or sql_df.empty) and (table_df is None or table_df.empty):
            lines.append("- 已从企业业务规范文档中检索到相关口径与制度说明：\n")
            lines.append(doc_text)

        return "\n".join(lines)
