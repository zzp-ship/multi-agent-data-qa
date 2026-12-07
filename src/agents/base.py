"""
Agent 基础抽象类与统一协作轨迹数据结构
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from src.llm_client import LLMClient


@dataclass
class AgentStep:
    """记录单个 Agent 在协作流程中的一次执行轨迹"""
    agent_name: str
    role: str
    status: str  # "success" | "skipped" | "error"
    summary: str
    detail: Dict[str, Any] = field(default_factory=dict)
    data: Any = None  # 可存放 DataFrame / dict / list 供后续 Agent 和前端使用


class BaseAgent(ABC):
    name: str = "BaseAgent"
    role: str = "通用智能体"

    def __init__(self, llm: LLMClient):
        self.llm = llm

    @abstractmethod
    def run(self, query: str, context: Optional[Dict[str, Any]] = None) -> AgentStep:
        """执行 Agent 核心逻辑并返回执行轨迹"""
        raise NotImplementedError
