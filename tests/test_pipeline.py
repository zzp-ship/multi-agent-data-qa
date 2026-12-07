"""
端到端自动化验证脚本：测试 5 个核心单源/双源/三源 Agent 协作场景
运行方式：python tests/test_pipeline.py
"""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data.init_data import init_all
from src.llm_client import LLMConfig
from src.orchestrator import MultiAgentOrchestrator


def main() -> None:
    data_dir = ROOT / "data"
    init_all()

    orchestrator = MultiAgentOrchestrator(data_dir=data_dir, llm_config=LLMConfig(mode="demo"))

    test_cases = [
        ("三源协作-P0紧急补货", "哪些商品触发了P0紧急补货？", {"PlannerAgent", "DocAgent", "SQLAgent", "TableAgent", "AnalystAgent"}),
        ("三源协作-实际毛利核算", "计算各商品的实际毛利和毛利率，哪些属于重点高毛利商品？", {"PlannerAgent", "DocAgent", "SQLAgent", "TableAgent", "AnalystAgent"}),
        ("双源协作-KPI达成率", "2026年上半年各大区的KPI目标达成情况如何？", {"PlannerAgent", "DocAgent", "SQLAgent", "AnalystAgent"}),
        ("双源协作-月度趋势", "分析2026年1-6月的月度有效销售额趋势，说明6月变化原因", {"PlannerAgent", "DocAgent", "SQLAgent", "AnalystAgent"}),
        ("双源协作-退货风控", "各大区的退货率分别是多少？有没有超过警戒线？", {"PlannerAgent", "DocAgent", "SQLAgent", "AnalystAgent"}),
    ]

    for name, query, expected_agents in test_cases:
        resp = orchestrator.ask(query)
        called = {s.agent_name for s in resp.steps}
        assert expected_agents.issubset(called), f"[{name}] 缺少预期 Agent：期望 {expected_agents}，实际 {called}"
        assert all(s.status == "success" for s in resp.steps), f"[{name}] 存在执行失败的步骤"
        assert resp.display_df is not None and not resp.display_df.empty, f"[{name}] 未返回有效数据表"
        assert resp.chart_spec is not None, f"[{name}] 未生成可视化图表配置"
        assert resp.answer.strip(), f"[{name}] 未生成分析结论"
        print(f"[PASS] {name} | 参与Agent: {[s.agent_name for s in resp.steps]} | 返回行数: {len(resp.display_df)} | 图表: {resp.chart_spec['type']}")

    # 验证 SQL 只读安全拦截
    ok, msg = orchestrator.sql_agent.validate_readonly_sql("DROP TABLE orders;")
    assert not ok, "安全校验未能拦截 DROP 语句"
    print(f"[PASS] SQL只读安全校验 | 拦截信息: {msg}")

    print("\n全部端到端测试通过！")


if __name__ == "__main__":
    main()
