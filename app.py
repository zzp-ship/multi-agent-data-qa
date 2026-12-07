"""
基于 Agent 协作的多数据源智能问数系统 - Streamlit 前端入口
运行方式：streamlit run app.py
"""

from __future__ import annotations

from pathlib import Path
import sqlite3
from typing import Any, Dict, List

import pandas as pd
import plotly.express as px
import streamlit as st

from data.init_data import DB_PATH, CSV_PATH, DOC_PATH, init_all
from src.llm_client import LLMConfig
from src.orchestrator import MultiAgentOrchestrator, QAResponse


ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"

# 首次启动时若数据文件缺失，自动初始化
if not (DB_PATH.exists() and CSV_PATH.exists() and DOC_PATH.exists()):
    init_all()

st.set_page_config(
    page_title="多 Agent 智能问数系统",
    page_icon="🤖",
    layout="wide",
)

PROVIDER_PRESETS = {
    "DeepSeek": ("https://api.deepseek.com", "deepseek-chat"),
    "通义千问 (DashScope)": ("https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"),
    "智谱 GLM": ("https://open.bigmodel.cn/api/paas/v4", "glm-4-flash"),
    "OpenAI": ("https://api.openai.com/v1", "gpt-4o-mini"),
    "自定义兼容接口": ("http://localhost:11434/v1", "qwen2.5:7b"),
}

EXAMPLE_QUESTIONS = [
    ("🎯 三源协作 · P0 紧急补货", "哪些商品触发了P0紧急补货？"),
    ("💰 三源协作 · 毛利核算", "计算各商品的实际毛利和毛利率，哪些属于重点高毛利商品？"),
    ("📊 双源协作 · KPI 达成", "2026年上半年各大区的KPI目标达成情况如何？"),
    ("📈 双源协作 · 月度趋势", "分析2026年1-6月的月度有效销售额趋势，并结合促销政策说明6月变化"),
    ("⚠️ 双源协作 · 退货风控", "各大区的退货率分别是多少？有没有超过公司警戒线？"),
]


def render_chart(df: pd.DataFrame, chart_spec: Dict[str, Any]) -> None:
    if df is None or df.empty or not chart_spec:
        return
    chart_type = chart_spec.get("type", "bar")
    x_col = chart_spec.get("x")
    y_cols: List[str] = chart_spec.get("y", [])
    title = chart_spec.get("title", "数据可视化")

    if not x_col or not y_cols or x_col not in df.columns:
        return
    valid_y = [c for c in y_cols if c in df.columns]
    if not valid_y:
        return

    if chart_type == "line":
        fig = px.line(df, x=x_col, y=valid_y[0], markers=True, title=title)
    elif len(valid_y) > 1:
        melted = df.melt(id_vars=[x_col], value_vars=valid_y, var_name="指标", value_name="数值")
        fig = px.bar(melted, x=x_col, y="数值", color="指标", barmode="group", title=title)
    else:
        fig = px.bar(df, x=x_col, y=valid_y[0], title=title, text_auto=True)

    fig.update_layout(height=360, margin=dict(l=20, r=20, t=45, b=20))
    st.plotly_chart(fig, use_container_width=True)


def render_agent_trace(steps) -> None:
    with st.expander(f"🔎 查看 Multi-Agent 协作执行轨迹（共 {len(steps)} 步）", expanded=True):
        for idx, step in enumerate(steps, start=1):
            icon = "✅" if step.status == "success" else ("❌" if step.status == "error" else "⏭️")
            st.markdown(f"**Step {idx} · {icon} {step.agent_name}**（{step.role}）— {step.summary}")

            detail = step.detail or {}
            if step.agent_name == "PlannerAgent":
                if detail.get("thought"):
                    st.caption(f"规划思路：{detail['thought']}")
                if detail.get("subtasks"):
                    st.json(detail["subtasks"], expanded=False)
            elif step.agent_name == "SQLAgent":
                if detail.get("sql"):
                    st.code(detail["sql"], language="sql")
                if detail.get("explanation"):
                    st.caption(detail["explanation"])
            elif step.agent_name == "TableAgent":
                if detail.get("operation"):
                    st.code(detail["operation"], language="python")
            elif step.agent_name == "DocAgent":
                sections = detail.get("matched_sections", [])
                if sections:
                    tags = " | ".join(f"{s['title']} (score={s['score']})" for s in sections)
                    st.caption(f"命中文档章节：{tags}")
                if detail.get("snippet"):
                    st.info(detail["snippet"])
            elif step.agent_name == "AnalystAgent":
                if detail.get("fusion_note"):
                    st.caption(f"融合策略：{detail['fusion_note']}")


def render_response(resp: QAResponse) -> None:
    render_agent_trace(resp.steps)
    st.markdown(resp.answer)

    if resp.display_df is not None and not resp.display_df.empty:
        col1, col2 = st.columns([1.15, 1])
        with col1:
            st.markdown("#### 📋 查询与融合结果表")
            st.dataframe(resp.display_df, use_container_width=True, hide_index=True)
        with col2:
            if resp.chart_spec:
                st.markdown("#### 📈 自动可视化图表")
                render_chart(resp.display_df, resp.chart_spec)
            else:
                st.info("当前结果表不适合绘制常规二维图表，请直接查看左侧数据明细。")


# ===================== 侧边栏：系统与模型配置 =====================
with st.sidebar:
    st.title("⚙️ 系统配置")
    mode_label = st.radio(
        "运行模式",
        ["离线演示模式（免 Key / 真实数据计算）", "在线大模型模式（LLM 驱动）"],
        index=0,
    )
    is_llm_mode = mode_label.startswith("在线")

    api_key = ""
    base_url = "https://api.deepseek.com"
    model_name = "deepseek-chat"

    if is_llm_mode:
        provider = st.selectbox("选择大模型平台", list(PROVIDER_PRESETS.keys()))
        default_url, default_model = PROVIDER_PRESETS[provider]
        base_url = st.text_input("Base URL", value=default_url)
        model_name = st.text_input("模型名称", value=default_model)
        api_key = st.text_input("API Key", type="password", placeholder="粘贴你的 API Key")
        if not api_key:
            st.warning("请填入 API Key，未填写时将自动按离线演示模式运行。")
    else:
        st.success("当前为离线演示模式：所有数据均实时查询本地 SQLite / CSV / Markdown，适合零配置快速演示与答辩兜底。")

    st.divider()
    st.markdown("### 🧩 已接入多数据源")
    st.markdown(
        "- **SQLite (`sales.db`)**：订单与客户关系库\n"
        "- **CSV (`inventory.csv`)**：商品成本与库存表\n"
        "- **Markdown (`business_rules.md`)**：指标口径与 KPI 文档"
    )
    if st.button("🔄 重置模拟数据源", use_container_width=True):
        init_all()
        st.toast("模拟多数据源已重新初始化！", icon="✅")


# ===================== 主界面 =====================
st.title("🤖 基于 Agent 协作的多数据源智能问数系统")
st.caption("PlannerAgent 规划路由 → DocAgent 口径检索 / SQLAgent 数据库问数 / TableAgent 表格分析 → AnalystAgent 跨源融合与可视化")

tab_qa, tab_data = st.tabs(["💬 智能问数与 Agent 协作台", "🗂️ 多数据源浏览器"])

with tab_qa:
    if "history" not in st.session_state:
        st.session_state.history = []

    st.markdown("**快捷示例问题（点击一键体验多 Agent 协作）：**")
    btn_cols = st.columns(len(EXAMPLE_QUESTIONS))
    triggered_query = None
    for idx, (label, q_text) in enumerate(EXAMPLE_QUESTIONS):
        if btn_cols[idx].button(label, use_container_width=True, help=q_text):
            triggered_query = q_text

    # 渲染历史记录
    for item in st.session_state.history:
        with st.chat_message("user"):
            st.markdown(item.query)
        with st.chat_message("assistant"):
            render_response(item)

    user_input = st.chat_input("请输入你的数据分析问题，例如：哪些商品触发了P0紧急补货？")
    active_query = triggered_query or user_input

    if active_query:
        with st.chat_message("user"):
            st.markdown(active_query)

        llm_cfg = LLMConfig(
            mode="llm" if (is_llm_mode and api_key.strip()) else "demo",
            api_key=api_key,
            base_url=base_url,
            model=model_name,
        )
        orchestrator = MultiAgentOrchestrator(DATA_DIR, llm_cfg)

        with st.chat_message("assistant"):
            with st.spinner("Multi-Agent 正在协作分析多数据源..."):
                resp = orchestrator.ask(active_query)
            render_response(resp)

        st.session_state.history.append(resp)

with tab_data:
    st.markdown("### 1. 关系型数据库数据源：`data/sales.db` (SQLite)")
    conn = sqlite3.connect(DB_PATH)
    c1, c2 = st.columns(2)
    with c1:
        orders_df = pd.read_sql_query("SELECT * FROM orders LIMIT 50", conn)
        st.markdown(f"**orders 表**（预览前 50 条）")
        st.dataframe(orders_df, use_container_width=True, hide_index=True)
    with c2:
        customers_df = pd.read_sql_query("SELECT * FROM customers LIMIT 50", conn)
        st.markdown(f"**customers 表**（共 {len(customers_df)} 条）")
        st.dataframe(customers_df, use_container_width=True, hide_index=True)
    conn.close()

    st.divider()
    st.markdown("### 2. 表格文件数据源：`data/inventory.csv` (CSV)")
    inv_df = pd.read_csv(CSV_PATH)
    st.dataframe(inv_df, use_container_width=True, hide_index=True)

    st.divider()
    st.markdown("### 3. 非结构化文档数据源：`data/business_rules.md` (Markdown)")
    st.markdown(DOC_PATH.read_text(encoding="utf-8"))
