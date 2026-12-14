"""
基于 Agent 协作的多数据源智能问数系统 - FastAPI 零额外依赖 Web 入口
运行方式：python web_app.py
启动后自动访问：http://127.0.0.1:8000
"""

from __future__ import annotations

from pathlib import Path
import sqlite3
import threading
import webbrowser
from typing import Any, Dict, List, Optional

import pandas as pd
import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from data.init_data import CSV_PATH, DB_PATH, DOC_PATH, init_all
from src.llm_client import LLMConfig
from src.orchestrator import MultiAgentOrchestrator


ROOT_DIR = Path(__file__).resolve().parent
DATA_DIR = ROOT_DIR / "data"

if not (DB_PATH.exists() and CSV_PATH.exists() and DOC_PATH.exists()):
    init_all()

app = FastAPI(title="基于 Agent 协作的多数据源智能问数系统")


class AskRequest(BaseModel):
    query: str
    mode: str = "demo"  # "demo" 或 "llm"
    api_key: str = ""
    base_url: str = "https://api.deepseek.com"
    model: str = "deepseek-chat"


@app.post("/api/ask")
def api_ask(req: AskRequest) -> Dict[str, Any]:
    try:
        llm_cfg = LLMConfig(
            mode="llm" if (req.mode == "llm" and req.api_key.strip()) else "demo",
            api_key=req.api_key,
            base_url=req.base_url,
            model=req.model,
        )
        orchestrator = MultiAgentOrchestrator(DATA_DIR, llm_cfg)
        resp = orchestrator.ask(req.query)

        steps_payload = [
            {
                "agent_name": s.agent_name,
                "role": s.role,
                "status": s.status,
                "summary": s.summary,
                "detail": s.detail,
            }
            for s in resp.steps
        ]

        table_data: List[Dict[str, Any]] = []
        columns: List[str] = []
        if resp.display_df is not None and not resp.display_df.empty:
            columns = list(resp.display_df.columns)
            table_data = resp.display_df.where(pd.notna(resp.display_df), None).to_dict(orient="records")

        return {
            "ok": True,
            "query": resp.query,
            "answer": resp.answer,
            "steps": steps_payload,
            "columns": columns,
            "rows": table_data,
            "chart_spec": resp.chart_spec,
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": f"{type(exc).__name__}: {exc}",
        }


@app.get("/api/datasources")
def api_datasources() -> Dict[str, Any]:
    conn = sqlite3.connect(DB_PATH)
    orders_df = pd.read_sql_query("SELECT * FROM orders LIMIT 30", conn)
    customers_df = pd.read_sql_query("SELECT * FROM customers LIMIT 30", conn)
    conn.close()

    inv_df = pd.read_csv(CSV_PATH)
    doc_text = DOC_PATH.read_text(encoding="utf-8")

    return {
        "orders": {"columns": list(orders_df.columns), "rows": orders_df.to_dict(orient="records")},
        "customers": {"columns": list(customers_df.columns), "rows": customers_df.to_dict(orient="records")},
        "inventory": {"columns": list(inv_df.columns), "rows": inv_df.to_dict(orient="records")},
        "business_rules": doc_text,
    }


@app.post("/api/reset")
def api_reset() -> Dict[str, str]:
    init_all()
    return {"status": "ok", "message": "多数据源已重新初始化完成"}


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>基于 Agent 协作的多数据源智能问数系统</title>
  <style>
    :root {
      --bg: #f5f7fb;
      --card: #ffffff;
      --primary: #2563eb;
      --primary-soft: #eff6ff;
      --text: #1e293b;
      --muted: #64748b;
      --border: #e2e8f0;
      --success: #16a34a;
      --danger: #dc2626;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif;
      background: var(--bg);
      color: var(--text);
      display: flex;
      min-height: 100vh;
    }
    .sidebar {
      width: 300px;
      background: #0f172a;
      color: #e2e8f0;
      padding: 20px;
      display: flex;
      flex-direction: column;
      gap: 16px;
      flex-shrink: 0;
    }
    .sidebar h2 { margin: 0; font-size: 18px; color: #fff; }
    .sidebar label { display: block; font-size: 12px; color: #94a3b8; margin-bottom: 6px; }
    .sidebar select, .sidebar input {
      width: 100%;
      padding: 8px 10px;
      border-radius: 8px;
      border: 1px solid #334155;
      background: #1e293b;
      color: #fff;
      font-size: 13px;
    }
    .badge-box {
      background: #1e293b;
      border: 1px solid #334155;
      border-radius: 10px;
      padding: 12px;
      font-size: 12px;
      line-height: 1.7;
    }
    .btn {
      cursor: pointer;
      border: none;
      border-radius: 8px;
      padding: 9px 14px;
      font-size: 13px;
      font-weight: 600;
      transition: all .15s;
    }
    .btn-primary { background: var(--primary); color: #fff; }
    .btn-primary:hover { background: #1d4ed8; }
    .btn-ghost { background: #1e293b; color: #e2e8f0; border: 1px solid #334155; width: 100%; }
    .btn-ghost:hover { background: #334155; }
    .main {
      flex: 1;
      padding: 24px 32px;
      overflow-y: auto;
      max-width: 1360px;
    }
    .header h1 { margin: 0 0 6px; font-size: 24px; }
    .header p { margin: 0 0 18px; color: var(--muted); font-size: 13px; }
    .tabs { display: flex; gap: 10px; margin-bottom: 18px; border-bottom: 1px solid var(--border); padding-bottom: 10px; }
    .tab {
      padding: 8px 16px;
      border-radius: 8px;
      cursor: pointer;
      font-size: 14px;
      font-weight: 600;
      color: var(--muted);
      background: transparent;
      border: none;
    }
    .tab.active { background: var(--primary-soft); color: var(--primary); }
    .examples { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }
    .chip {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 20px;
      padding: 7px 14px;
      font-size: 12px;
      cursor: pointer;
      color: var(--text);
    }
    .chip:hover { border-color: var(--primary); color: var(--primary); background: var(--primary-soft); }
    .ask-bar { display: flex; gap: 10px; margin-bottom: 20px; }
    .ask-bar input {
      flex: 1;
      padding: 12px 14px;
      border-radius: 10px;
      border: 1px solid var(--border);
      font-size: 14px;
      background: var(--card);
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
      margin-bottom: 16px;
      box-shadow: 0 1px 3px rgba(15,23,42,.04);
    }
    .card h3 { margin: 0 0 12px; font-size: 16px; }
    .step-item {
      border-left: 3px solid var(--primary);
      padding: 8px 12px;
      margin-bottom: 10px;
      background: #f8fafc;
      border-radius: 0 8px 8px 0;
    }
    .step-title { font-weight: 700; font-size: 13px; margin-bottom: 4px; }
    .step-meta { font-size: 12px; color: var(--muted); }
    pre {
      background: #0f172a;
      color: #e2e8f0;
      padding: 10px 12px;
      border-radius: 8px;
      overflow-x: auto;
      font-size: 12px;
      margin: 8px 0 0;
    }
    .grid-2 { display: grid; grid-template-columns: 1.15fr 1fr; gap: 16px; }
    @media (max-width: 1024px) { .grid-2 { grid-template-columns: 1fr; } }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { border-bottom: 1px solid var(--border); padding: 8px 10px; text-align: left; }
    th { background: #f8fafc; font-weight: 600; }
    .table-wrap { overflow-x: auto; max-height: 360px; }
    .answer-box { line-height: 1.8; font-size: 14px; white-space: pre-wrap; }
    .chart-box { width: 100%; min-height: 320px; display: flex; align-items: center; justify-content: center; }
    .hidden { display: none; }
    .doc-pre { background: #f8fafc; color: var(--text); border: 1px solid var(--border); white-space: pre-wrap; line-height: 1.7; }
    .header-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; }
    .gh-btn {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 8px 14px;
      border-radius: 8px;
      background: #0f172a;
      color: #fff;
      text-decoration: none;
      font-size: 13px;
      font-weight: 600;
      border: 1px solid #334155;
      transition: all .15s;
      white-space: nowrap;
    }
    .gh-btn:hover { background: #1e293b; border-color: var(--primary); }
    .gh-btn-side { width: 100%; justify-content: center; background: #1e293b; }
    .gh-btn-side:hover { background: #334155; }
  </style>
</head>
<body>
  <aside class="sidebar">
    <h2>⚙️ 系统配置</h2>
    <div>
      <label>运行模式</label>
      <select id="modeSelect" onchange="toggleLlmFields()">
        <option value="demo">离线演示模式（免 Key / 真实数据计算）</option>
        <option value="llm">在线大模型模式（LLM 驱动）</option>
      </select>
    </div>
    <div id="llmFields" class="hidden" style="display:none; flex-direction:column; gap:10px;">
      <div>
        <label>模型平台预设</label>
        <select id="providerPreset" onchange="applyPreset()">
          <option value="deepseek">DeepSeek</option>
          <option value="qwen">通义千问 (DashScope)</option>
          <option value="glm">智谱 GLM</option>
          <option value="openai">OpenAI</option>
        </select>
      </div>
      <div>
        <label>Base URL</label>
        <input id="baseUrl" value="https://api.deepseek.com" />
      </div>
      <div>
        <label>模型名称</label>
        <input id="modelName" value="deepseek-chat" />
      </div>
      <div>
        <label>API Key</label>
        <input id="apiKey" type="password" placeholder="粘贴你的 API Key" />
      </div>
    </div>

    <div class="badge-box">
      <strong>🧩 已接入多数据源</strong><br/>
      1. <b>SQLite</b> (<code>sales.db</code>)<br/>
      2. <b>CSV</b> (<code>inventory.csv</code>)<br/>
      3. <b>Markdown</b> (<code>business_rules.md</code>)
    </div>

    <button class="btn btn-ghost" onclick="resetData()">🔄 重置模拟数据源</button>
    <a class="gh-btn gh-btn-side" href="https://github.com/zzp-ship/multi-agent-data-qa" target="_blank" rel="noopener noreferrer">
      <svg height="16" width="16" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/></svg>
      访问 GitHub 源码仓库
    </a>
  </aside>

  <main class="main">
    <div class="header">
      <div class="header-top">
        <h1>🤖 基于 Agent 协作的多数据源智能问数系统</h1>
        <a class="gh-btn" href="https://github.com/zzp-ship/multi-agent-data-qa" target="_blank" rel="noopener noreferrer">
          <svg height="16" width="16" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/></svg>
          GitHub 仓库
        </a>
      </div>
      <p>PlannerAgent 规划路由 → DocAgent 口径检索 / SQLAgent 数据库问数 / TableAgent 表格分析 → AnalystAgent 跨源融合与可视化</p>
    </div>

    <div class="tabs">
      <button class="tab active" id="tabQaBtn" onclick="switchTab('qa')">💬 智能问数与 Agent 协作台</button>
      <button class="tab" id="tabDataBtn" onclick="switchTab('data')">🗂️ 多数据源浏览器</button>
    </div>

    <section id="panelQa">
      <div class="examples">
        <button class="chip" onclick="askQuestion('哪些商品触发了P0紧急补货？')">🎯 三源协作 · P0 紧急补货</button>
        <button class="chip" onclick="askQuestion('计算各商品的实际毛利和毛利率，哪些属于重点高毛利商品？')">💰 三源协作 · 毛利核算</button>
        <button class="chip" onclick="askQuestion('2026年上半年各大区的KPI目标达成情况如何？')">📊 双源协作 · KPI 达成</button>
        <button class="chip" onclick="askQuestion('分析2026年1-6月的月度有效销售额趋势，说明6月变化原因')">📈 双源协作 · 月度趋势</button>
        <button class="chip" onclick="askQuestion('各大区的退货率分别是多少？有没有超过警戒线？')">⚠️ 双源协作 · 退货风控</button>
      </div>

      <div class="ask-bar">
        <input id="queryInput" placeholder="请输入你的数据分析问题，例如：哪些商品触发了P0紧急补货？" onkeydown="if(event.key==='Enter') askQuestion()" />
        <button class="btn btn-primary" onclick="askQuestion()">发送提问</button>
      </div>

      <div id="resultArea">
        <div class="card" style="color:#64748b; text-align:center; padding:40px;">
          点击上方任意示例问题，或输入自然语言问题，体验多 Agent 协作查询多数据源。
        </div>
      </div>
    </section>

    <section id="panelData" class="hidden">
      <div class="card">
        <h3>1. 关系型数据库数据源：data/sales.db (orders 表前 30 条)</h3>
        <div id="ordersTable" class="table-wrap">加载中...</div>
      </div>
      <div class="card">
        <h3>2. 表格文件数据源：data/inventory.csv</h3>
        <div id="inventoryTable" class="table-wrap">加载中...</div>
      </div>
      <div class="card">
        <h3>3. 非结构化文档数据源：data/business_rules.md</h3>
        <pre id="rulesDoc" class="doc-pre">加载中...</pre>
      </div>
    </section>
  </main>

  <script>
    const PRESETS = {
      deepseek: ["https://api.deepseek.com", "deepseek-chat"],
      qwen: ["https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"],
      glm: ["https://open.bigmodel.cn/api/paas/v4", "glm-4-flash"],
      openai: ["https://api.openai.com/v1", "gpt-4o-mini"],
    };

    function toggleLlmFields() {
      const isLlm = document.getElementById("modeSelect").value === "llm";
      const box = document.getElementById("llmFields");
      box.style.display = isLlm ? "flex" : "none";
      box.classList.toggle("hidden", !isLlm);
    }

    function applyPreset() {
      const p = PRESETS[document.getElementById("providerPreset").value];
      document.getElementById("baseUrl").value = p[0];
      document.getElementById("modelName").value = p[1];
    }

    function switchTab(tab) {
      document.getElementById("panelQa").classList.toggle("hidden", tab !== "qa");
      document.getElementById("panelData").classList.toggle("hidden", tab !== "data");
      document.getElementById("tabQaBtn").classList.toggle("active", tab === "qa");
      document.getElementById("tabDataBtn").classList.toggle("active", tab === "data");
      if (tab === "data") loadDatasources();
    }

    function escapeHtml(str) {
      return String(str ?? "").replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
    }

    function renderTableHtml(columns, rows) {
      if (!columns || !columns.length) return "<p style='color:#64748b'>无表格数据</p>";
      let html = "<table><thead><tr>" + columns.map(c => `<th>${escapeHtml(c)}</th>`).join("") + "</tr></thead><tbody>";
      for (const r of rows) {
        html += "<tr>" + columns.map(c => `<td>${escapeHtml(r[c])}</td>`).join("") + "</tr>";
      }
      html += "</tbody></table>";
      return html;
    }

    function renderSvgChart(rows, spec) {
      if (!rows || !rows.length || !spec || !spec.x || !spec.y || !spec.y.length) {
        return "<div style='color:#64748b;font-size:13px'>当前结果无需绘图</div>";
      }
      const w = 520, h = 300, padL = 58, padR = 20, padT = 36, padB = 62;
      const plotW = w - padL - padR, plotH = h - padT - padB;
      const yCols = spec.y;
      const colors = ["#2563eb", "#f59e0b", "#10b981"];

      let maxVal = 0;
      for (const r of rows) {
        for (const yc of yCols) {
          const v = Number(r[yc]) || 0;
          if (v > maxVal) maxVal = v;
        }
      }
      if (maxVal <= 0) maxVal = 1;

      let svg = `<svg viewBox="0 0 ${w} ${h}" style="width:100%;max-width:560px;height:auto;">`;
      svg += `<text x="${w/2}" y="20" text-anchor="middle" font-size="13" font-weight="700" fill="#1e293b">${escapeHtml(spec.title || "数据可视化")}</text>`;

      // 网格与 Y 轴刻度
      for (let i = 0; i <= 4; i++) {
        const y = padT + plotH - (plotH * i / 4);
        const val = Math.round(maxVal * i / 4);
        svg += `<line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="#e2e8f0" stroke-dasharray="3,3"/>`;
        svg += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" font-size="10" fill="#64748b">${val}</text>`;
      }

      const n = rows.length;
      const groupW = plotW / n;

      if (spec.type === "line") {
        const yc = yCols[0];
        let pts = [];
        rows.forEach((r, idx) => {
          const cx = padL + groupW * idx + groupW / 2;
          const v = Number(r[yc]) || 0;
          const cy = padT + plotH - (v / maxVal) * plotH;
          pts.push(`${cx},${cy}`);
          svg += `<circle cx="${cx}" cy="${cy}" r="4.5" fill="${colors[0]}"/>`;
          svg += `<text x="${cx}" y="${cy - 8}" text-anchor="middle" font-size="10" fill="#1e293b">${Math.round(v)}</text>`;
          svg += `<text x="${cx}" y="${h - 24}" text-anchor="middle" font-size="10" fill="#475569">${escapeHtml(String(r[spec.x]).slice(0, 8))}</text>`;
        });
        svg = svg.replace("</svg>", "") + `<polyline fill="none" stroke="${colors[0]}" stroke-width="2.5" points="${pts.join(" ")}"/>`;
      } else {
        const barW = Math.min(34, (groupW * 0.72) / yCols.length);
        rows.forEach((r, idx) => {
          const groupStart = padL + groupW * idx + (groupW - barW * yCols.length) / 2;
          yCols.forEach((yc, j) => {
            const v = Number(r[yc]) || 0;
            const bh = (v / maxVal) * plotH;
            const x = groupStart + j * barW;
            const y = padT + plotH - bh;
            svg += `<rect x="${x}" y="${y}" width="${barW - 2}" height="${bh}" rx="3" fill="${colors[j % colors.length]}"/>`;
            if (yCols.length === 1) {
              svg += `<text x="${x + barW/2}" y="${y - 5}" text-anchor="middle" font-size="10" fill="#1e293b">${Math.round(v)}</text>`;
            }
          });
          const lx = padL + groupW * idx + groupW / 2;
          const label = String(r[spec.x] ?? "");
          svg += `<text x="${lx}" y="${h - 26}" text-anchor="middle" font-size="10" fill="#475569">${escapeHtml(label.length > 6 ? label.slice(0, 6) + "…" : label)}</text>`;
        });
      }

      // 图例
      if (yCols.length > 1) {
        yCols.forEach((yc, j) => {
          const lx = padL + j * 110;
          svg += `<rect x="${lx}" y="${h - 12}" width="10" height="10" rx="2" fill="${colors[j % colors.length]}"/>`;
          svg += `<text x="${lx + 14}" y="${h - 3}" font-size="10" fill="#334155">${escapeHtml(yc)}</text>`;
        });
      }

      svg += "</svg>";
      return svg;
    }

    async function askQuestion(preset) {
      const input = document.getElementById("queryInput");
      const query = (preset ?? input.value).trim();
      if (!query) return;
      input.value = query;

      const area = document.getElementById("resultArea");
      area.innerHTML = `<div class="card">⏳ Multi-Agent 正在协作分析多数据源，请稍候...</div>`;

      try {
        const res = await fetch("/api/ask", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({
            query,
            mode: document.getElementById("modeSelect").value,
            api_key: document.getElementById("apiKey").value,
            base_url: document.getElementById("baseUrl").value,
            model: document.getElementById("modelName").value,
          }),
        });
        const text = await res.text();
        let data;
        try {
          data = JSON.parse(text);
        } catch (e) {
          throw new Error(`服务端返回非 JSON（HTTP ${res.status}）：${text.slice(0, 200)}`);
        }
        if (data.ok === false) {
          throw new Error(data.error || "后端执行异常");
        }

        let traceHtml = data.steps.map((s, idx) => {
          const icon = s.status === "success" ? "✅" : "❌";
          let extra = "";
          if (s.detail?.thought) extra += `<div class="step-meta">规划思路：${escapeHtml(s.detail.thought)}</div>`;
          if (s.detail?.sql) extra += `<pre>${escapeHtml(s.detail.sql)}</pre>`;
          if (s.detail?.operation) extra += `<pre>${escapeHtml(s.detail.operation)}</pre>`;
          if (s.detail?.matched_sections) {
            const tags = s.detail.matched_sections.map(x => `${x.title} (score=${x.score})`).join(" | ");
            extra += `<div class="step-meta">命中章节：${escapeHtml(tags)}</div>`;
          }
          if (s.detail?.fusion_note) extra += `<div class="step-meta">融合策略：${escapeHtml(s.detail.fusion_note)}</div>`;
          return `<div class="step-item"><div class="step-title">Step ${idx+1} · ${icon} ${escapeHtml(s.agent_name)}（${escapeHtml(s.role)}）— ${escapeHtml(s.summary)}</div>${extra}</div>`;
        }).join("");

        area.innerHTML = `
          <div class="card">
            <h3>🔎 Multi-Agent 协作执行轨迹（共 ${data.steps.length} 步）</h3>
            ${traceHtml}
          </div>
          <div class="card">
            <h3>💡 智能分析结论</h3>
            <div class="answer-box">${escapeHtml(data.answer)}</div>
          </div>
          <div class="grid-2">
            <div class="card">
              <h3>📋 查询与跨源融合结果表</h3>
              <div class="table-wrap">${renderTableHtml(data.columns, data.rows)}</div>
            </div>
            <div class="card">
              <h3>📈 自动可视化图表</h3>
              <div class="chart-box">${renderSvgChart(data.rows, data.chart_spec)}</div>
            </div>
          </div>
        `;
      } catch (err) {
        area.innerHTML = `<div class="card" style="color:#dc2626">请求失败：${escapeHtml(err)}</div>`;
      }
    }

    async function loadDatasources() {
      const res = await fetch("/api/datasources");
      const data = await res.json();
      document.getElementById("ordersTable").innerHTML = renderTableHtml(data.orders.columns, data.orders.rows);
      document.getElementById("inventoryTable").innerHTML = renderTableHtml(data.inventory.columns, data.inventory.rows);
      document.getElementById("rulesDoc").textContent = data.business_rules;
    }

    async function resetData() {
      const res = await fetch("/api/reset", { method: "POST" });
      const data = await res.json();
      alert(data.message);
      if (!document.getElementById("panelData").classList.contains("hidden")) {
        loadDatasources();
      }
    }
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse(content=HTML_PAGE)


if __name__ == "__main__":
    url = "http://127.0.0.1:8000"
    print(f"🚀 多 Agent 智能问数系统已启动，请打开浏览器访问：{url}")
    threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host="127.0.0.1", port=8000)
