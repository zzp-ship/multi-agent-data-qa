"""
统一大模型客户端封装：
- 支持所有兼容 OpenAI 接口的模型（DeepSeek、通义千问、智谱 GLM、OpenAI、Ollama 等）
- 支持离线演示模式（demo 模式），无需 API Key 即可跑通完整 Agent 协作与真实数据查询
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Dict, Optional

from openai import OpenAI


@dataclass
class LLMConfig:
    mode: str = "demo"  # "demo" 或 "llm"
    api_key: str = ""
    base_url: str = "https://api.deepseek.com"
    model: str = "deepseek-chat"
    temperature: float = 0.1


class LLMClient:
    def __init__(self, config: LLMConfig):
        self.config = config
        self._client: Optional[OpenAI] = None
        if self.is_llm_enabled:
            self._client = OpenAI(
                api_key=self.config.api_key.strip(),
                base_url=self.config.base_url.strip(),
            )

    @property
    def is_llm_enabled(self) -> bool:
        return self.config.mode == "llm" and bool(self.config.api_key.strip())

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        if not self._client:
            raise RuntimeError("当前未启用在线大模型模式，请填写 API Key 或使用离线演示模式。")

        resp = self._client.chat.completions.create(
            model=self.config.model,
            temperature=self.config.temperature,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        return (resp.choices[0].message.content or "").strip()

    def chat_json(self, system_prompt: str, user_prompt: str) -> Dict[str, Any]:
        """调用大模型并鲁棒地解析返回的 JSON 对象"""
        raw = self.chat(system_prompt, user_prompt)
        # 优先提取 ```json ... ``` 代码块
        match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, flags=re.S)
        json_str = match.group(1) if match else raw
        # 兜底提取最外层 {...}
        if not json_str.strip().startswith("{"):
            brace_match = re.search(r"(\{.*\})", json_str, flags=re.S)
            if brace_match:
                json_str = brace_match.group(1)
        return json.loads(json_str)
