"""
4. DocAgent（非结构化文档检索智能体 / 轻量 RAG）
职责：对本地 Markdown 业务规范文档进行按章节切块（Chunking）和关键词/语义匹配检索，
      返回与当前问题最相关的业务指标口径、KPI 目标和预警规则。
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

from src.agents.base import AgentStep, BaseAgent
from src.llm_client import LLMClient


class DocAgent(BaseAgent):
    name = "DocAgent"
    role = "非结构化文档检索 (Markdown RAG)"

    def __init__(self, llm: LLMClient, doc_path: Path):
        super().__init__(llm)
        self.doc_path = doc_path

    def load_chunks(self) -> List[Tuple[str, str]]:
        """按二级标题 (##) 将文档切分为语义段落"""
        text = self.doc_path.read_text(encoding="utf-8")
        sections = re.split(r"\n(?=##\s+)", text)
        chunks: List[Tuple[str, str]] = []
        for sec in sections:
            sec = sec.strip()
            if not sec:
                continue
            lines = sec.splitlines()
            title = lines[0].lstrip("#").strip()
            chunks.append((title, sec))
        return chunks

    @staticmethod
    def _score_chunk(query: str, title: str, content: str) -> float:
        """轻量级中文双字切词 + 业务关键词加权打分（零模型依赖，毫秒级响应）"""
        q = query.lower()
        target = (title + " " + content).lower()

        # 1. 业务高频词精准匹配
        domain_terms = [
            "有效销售额", "销售额", "退货率", "退货", "警戒线", "毛利", "毛利率", "成本",
            "库存", "预警", "补货", "p0", "安全库存", "kpi", "目标", "达成", "大区",
            "华东", "华南", "华北", "西南", "618", "促销", "9折", "会员", "金卡", "口径"
        ]
        score = 0.0
        for term in domain_terms:
            if term in q and term in target:
                score += 3.0

        # 2. 字符 2-gram 覆盖度（兼容任意未列举词汇）
        q_clean = re.sub(r"[^\u4e00-\u9fa5a-z0-9]", "", q)
        if len(q_clean) >= 2:
            bigrams = {q_clean[i : i + 2] for i in range(len(q_clean) - 1)}
            hits = sum(1 for bg in bigrams if bg in target)
            score += hits * 0.5

        return round(score, 2)

    def run(self, query: str, context: Optional[Dict[str, Any]] = None) -> AgentStep:
        chunks = self.load_chunks()
        scored = [
            {"title": title, "content": content, "score": self._score_chunk(query, title, content)}
            for title, content in chunks
        ]
        scored.sort(key=lambda x: x["score"], reverse=True)

        # 取相关度 > 0 的前 2 段；若都没命中，返回第 1 段（核心销售指标口径）作为基础参考
        top_hits = [c for c in scored if c["score"] > 0][:2]
        if not top_hits and scored:
            top_hits = [scored[0]]

        combined_text = "\n\n---\n\n".join(c["content"] for c in top_hits)
        titles = [c["title"] for c in top_hits]

        return AgentStep(
            agent_name=self.name,
            role=self.role,
            status="success",
            summary=f"检索命中 {len(top_hits)} 个文档片段：{'；'.join(titles)}",
            detail={
                "source_file": self.doc_path.name,
                "matched_sections": [{"title": c["title"], "score": c["score"]} for c in top_hits],
                "snippet": combined_text,
            },
            data=top_hits,
        )
