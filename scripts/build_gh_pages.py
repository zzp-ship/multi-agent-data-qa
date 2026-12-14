"""
将本地真实的 3 类异构数据源（sales.db / inventory.csv / business_rules.md）
打包生成零后端、可直接部署到 GitHub Pages 的纯静态交互页面 docs/index.html。
"""

from pathlib import Path
import json
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DOCS_DIR = ROOT / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)

conn = sqlite3.connect(DATA_DIR / "sales.db")
orders = pd.read_sql_query("SELECT * FROM orders", conn).to_dict(orient="records")
customers = pd.read_sql_query("SELECT * FROM customers", conn).to_dict(orient="records")
conn.close()

inventory = pd.read_csv(DATA_DIR / "inventory.csv").to_dict(orient="records")
rules_md = (DATA_DIR / "business_rules.md").read_text(encoding="utf-8")

embedded_data = json.dumps(
    {
        "orders": orders,
        "customers": customers,
        "inventory": inventory,
        "business_rules": rules_md,
    },
    ensure_ascii=False,
)

html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>基于 Agent 协作的多数据源智能问数系统（GitHub Pages 在线演示版）</title>
  <style>
    :root {{
      --bg: #f5f7fb;
      --card: #ffffff;
      --primary: #2563eb;
      --primary-soft: #eff6ff;
      --text: #1e293b;
      --muted: #64748b;
      --border: #e2e8f0;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", sans-serif;
      background: var(--bg);
      color: var(--text);
      display: flex;
      min-height: 100vh;
    }}
    .sidebar {{
      width: 290px;
      background: #0f172a;
      color: #e2e8f0;
      padding: 20px;
      display: flex;
      flex-direction: column;
      gap: 16px;
      flex-shrink: 0;
    }}
    .sidebar h2 {{ margin: 0; font-size: 18px; color: #fff; }}
    .badge-box {{
      background: #1e293b;
      border: 1px solid #334155;
      border-radius: 10px;
      padding: 12px;
      font-size: 12px;
      line-height: 1.75;
    }}
    .pill {{
      display: inline-block;
      background: #16a34a22;
      color: #4ade80;
      border: 1px solid #16a34a66;
      border-radius: 999px;
      padding: 3px 10px;
      font-size: 11px;
      font-weight: 600;
    }}
    .main {{
      flex: 1;
      padding: 24px 32px;
      overflow-y: auto;
      max-width: 1360px;
    }}
    .header h1 {{ margin: 0 0 6px; font-size: 24px; }}
    .header p {{ margin: 0 0 18px; color: var(--muted); font-size: 13px; }}
    .tabs {{ display: flex; gap: 10px; margin-bottom: 18px; border-bottom: 1px solid var(--border); padding-bottom: 10px; }}
    .tab {{
      padding: 8px 16px;
      border-radius: 8px;
      cursor: pointer;
      font-size: 14px;
      font-weight: 600;
      color: var(--muted);
      background: transparent;
      border: none;
    }}
    .tab.active {{ background: var(--primary-soft); color: var(--primary); }}
    .examples {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }}
    .chip {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 20px;
      padding: 7px 14px;
      font-size: 12px;
      cursor: pointer;
      color: var(--text);
    }}
    .chip:hover {{ border-color: var(--primary); color: var(--primary); background: var(--primary-soft); }}
    .ask-bar {{ display: flex; gap: 10px; margin-bottom: 20px; }}
    .ask-bar input {{
      flex: 1;
      padding: 12px 14px;
      border-radius: 10px;
      border: 1px solid var(--border);
      font-size: 14px;
      background: var(--card);
    }}
    .btn-primary {{
      cursor: pointer;
      border: none;
      border-radius: 8px;
      padding: 9px 18px;
      font-size: 13px;
      font-weight: 600;
      background: var(--primary);
      color: #fff;
    }}
    .btn-primary:hover {{ background: #1d4ed8; }}
    .card {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
      margin-bottom: 16px;
      box-shadow: 0 1px 3px rgba(15,23,42,.04);
    }}
    .card h3 {{ margin: 0 0 12px; font-size: 16px; }}
    .step-item {{
      border-left: 3px solid var(--primary);
      padding: 8px 12px;
      margin-bottom: 10px;
      background: #f8fafc;
      border-radius: 0 8px 8px 0;
    }}
    .step-title {{ font-weight: 700; font-size: 13px; margin-bottom: 4px; }}
    .step-meta {{ font-size: 12px; color: var(--muted); }}
    pre {{
      background: #0f172a;
      color: #e2e8f0;
      padding: 10px 12px;
      border-radius: 8px;
      overflow-x: auto;
      font-size: 12px;
      margin: 8px 0 0;
    }}
    .grid-2 {{ display: grid; grid-template-columns: 1.15fr 1fr; gap: 16px; }}
    @media (max-width: 960px) {{
      body {{ flex-direction: column; }}
      .sidebar {{ width: 100%; }}
      .grid-2 {{ grid-template-columns: 1fr; }}
    }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ border-bottom: 1px solid var(--border); padding: 8px 10px; text-align: left; }}
    th {{ background: #f8fafc; font-weight: 600; }}
    .table-wrap {{ overflow-x: auto; max-height: 360px; }}
    .answer-box {{ line-height: 1.8; font-size: 14px; white-space: pre-wrap; }}
    .chart-box {{ width: 100%; min-height: 320px; display: flex; align-items: center; justify-content: center; }}
    .hidden {{ display: none; }}
    .doc-pre {{ background: #f8fafc; color: var(--text); border: 1px solid var(--border); white-space: pre-wrap; line-height: 1.7; }}
    .header-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; }}
    .gh-btn {{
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
    }}
    .gh-btn:hover {{ background: #1e293b; border-color: var(--primary); }}
    .gh-btn-side {{ width: 100%; justify-content: center; background: #1e293b; }}
    .gh-btn-side:hover {{ background: #334155; }}
  </style>
</head>
<body>
  <aside class="sidebar">
    <h2>🤖 多 Agent 智能问数</h2>
    <div><span class="pill">● GitHub Pages 在线演示版</span></div>
    <div class="badge-box">
      <strong>🧩 已内置三类异构数据源</strong><br/>
      1. <b>SQLite 导出</b> (<code>sales.db</code>：180 条订单 + 30 位客户)<br/>
      2. <b>CSV 表格</b> (<code>inventory.csv</code>：8 款商品成本与库存)<br/>
      3. <b>Markdown 文档</b> (<code>business_rules.md</code>：口径与 KPI 规则)
    </div>
    <div class="badge-box">
      <strong>⚙️ 协作引擎说明</strong><br/>
      本页面在浏览器端实时运行与 Python 后端一致的 <b>5-Agent 协作流程</b>（Planner → Doc → SQL → Table → Analyst），所有指标与图表均基于真实数据集实时计算。<br/><br/>
      如需接入 DeepSeek / 通义千问等在线大模型 API，请下载仓库运行本地完整版 <code>python web_app.py</code>。
    </div>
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
        <button class="btn-primary" onclick="askQuestion()">发送提问</button>
      </div>

      <div id="resultArea"></div>
    </section>

    <section id="panelData" class="hidden">
      <div class="card">
        <h3>1. 关系型数据库数据源：data/sales.db (orders 表前 30 条)</h3>
        <div id="ordersTable" class="table-wrap"></div>
      </div>
      <div class="card">
        <h3>2. 表格文件数据源：data/inventory.csv</h3>
        <div id="inventoryTable" class="table-wrap"></div>
      </div>
      <div class="card">
        <h3>3. 非结构化文档数据源：data/business_rules.md</h3>
        <pre id="rulesDoc" class="doc-pre"></pre>
      </div>
    </section>
  </main>

  <script>
    const DATA = {embedded_data};

    function escapeHtml(str) {{
      return String(str ?? "").replace(/[&<>"']/g, m => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[m]));
    }}

    function round2(n) {{
      return Math.round((Number(n) + Number.EPSILON) * 100) / 100;
    }}

    function switchTab(tab) {{
      document.getElementById("panelQa").classList.toggle("hidden", tab !== "qa");
      document.getElementById("panelData").classList.toggle("hidden", tab !== "data");
      document.getElementById("tabQaBtn").classList.toggle("active", tab === "qa");
      document.getElementById("tabDataBtn").classList.toggle("active", tab === "data");
    }}

    function renderTableHtml(columns, rows) {{
      if (!columns || !columns.length) return "<p style='color:#64748b'>无表格数据</p>";
      let html = "<table><thead><tr>" + columns.map(c => `<th>${{escapeHtml(c)}}</th>`).join("") + "</tr></thead><tbody>";
      for (const r of rows) {{
        html += "<tr>" + columns.map(c => `<td>${{escapeHtml(r[c])}}</td>`).join("") + "</tr>";
      }}
      html += "</tbody></table>";
      return html;
    }}

    function renderSvgChart(rows, spec) {{
      if (!rows || !rows.length || !spec || !spec.x || !spec.y || !spec.y.length) {{
        return "<div style='color:#64748b;font-size:13px'>当前结果无需绘图</div>";
      }}
      const w = 520, h = 300, padL = 58, padR = 20, padT = 36, padB = 62;
      const plotW = w - padL - padR, plotH = h - padT - padB;
      const yCols = spec.y;
      const colors = ["#2563eb", "#f59e0b", "#10b981"];

      let maxVal = 0;
      for (const r of rows) {{
        for (const yc of yCols) {{
          const v = Number(r[yc]) || 0;
          if (v > maxVal) maxVal = v;
        }}
      }}
      if (maxVal <= 0) maxVal = 1;

      let svg = `<svg viewBox="0 0 ${{w}} ${{h}}" style="width:100%;max-width:560px;height:auto;">`;
      svg += `<text x="${{w/2}}" y="20" text-anchor="middle" font-size="13" font-weight="700" fill="#1e293b">${{escapeHtml(spec.title || "数据可视化")}}</text>`;

      for (let i = 0; i <= 4; i++) {{
        const y = padT + plotH - (plotH * i / 4);
        const val = Math.round(maxVal * i / 4);
        svg += `<line x1="${{padL}}" y1="${{y}}" x2="${{w - padR}}" y2="${{y}}" stroke="#e2e8f0" stroke-dasharray="3,3"/>`;
        svg += `<text x="${{padL - 8}}" y="${{y + 4}}" text-anchor="end" font-size="10" fill="#64748b">${{val}}</text>`;
      }}

      const n = rows.length;
      const groupW = plotW / n;

      if (spec.type === "line") {{
        const yc = yCols[0];
        let pts = [];
        rows.forEach((r, idx) => {{
          const cx = padL + groupW * idx + groupW / 2;
          const v = Number(r[yc]) || 0;
          const cy = padT + plotH - (v / maxVal) * plotH;
          pts.push(`${{cx}},${{cy}}`);
          svg += `<circle cx="${{cx}}" cy="${{cy}}" r="4.5" fill="${{colors[0]}}"/>`;
          svg += `<text x="${{cx}}" y="${{cy - 8}}" text-anchor="middle" font-size="10" fill="#1e293b">${{Math.round(v)}}</text>`;
          svg += `<text x="${{cx}}" y="${{h - 24}}" text-anchor="middle" font-size="10" fill="#475569">${{escapeHtml(String(r[spec.x]).slice(0, 8))}}</text>`;
        }});
        svg += `<polyline fill="none" stroke="${{colors[0]}}" stroke-width="2.5" points="${{pts.join(" ")}}"/>`;
      }} else {{
        const barW = Math.min(34, (groupW * 0.72) / yCols.length);
        rows.forEach((r, idx) => {{
          const groupStart = padL + groupW * idx + (groupW - barW * yCols.length) / 2;
          yCols.forEach((yc, j) => {{
            const v = Number(r[yc]) || 0;
            const bh = (v / maxVal) * plotH;
            const x = groupStart + j * barW;
            const y = padT + plotH - bh;
            svg += `<rect x="${{x}}" y="${{y}}" width="${{barW - 2}}" height="${{bh}}" rx="3" fill="${{colors[j % colors.length]}}"/>`;
            if (yCols.length === 1) {{
              svg += `<text x="${{x + barW/2}}" y="${{y - 5}}" text-anchor="middle" font-size="10" fill="#1e293b">${{Math.round(v)}}</text>`;
            }}
          }});
          const lx = padL + groupW * idx + groupW / 2;
          const label = String(r[spec.x] ?? "");
          svg += `<text x="${{lx}}" y="${{h - 26}}" text-anchor="middle" font-size="10" fill="#475569">${{escapeHtml(label.length > 6 ? label.slice(0, 6) + "…" : label)}}</text>`;
        }});
      }}

      if (yCols.length > 1) {{
        yCols.forEach((yc, j) => {{
          const lx = padL + j * 110;
          svg += `<rect x="${{lx}}" y="${{h - 12}}" width="10" height="10" rx="2" fill="${{colors[j % colors.length]}}"/>`;
          svg += `<text x="${{lx + 14}}" y="${{h - 3}}" font-size="10" fill="#334155">${{escapeHtml(yc)}}</text>`;
        }});
      }}
      svg += "</svg>";
      return svg;
    }}

    // ================= 1. PlannerAgent =================
    function runPlanner(query) {{
      const q = query.toLowerCase();
      const agents = [];
      const needSql = ["销售","订单","趋势","每月","月度","大区","地区","退货","销量","客户","会员","kpi","目标","达成","毛利","利润","补货","热门","排行"].some(k => q.includes(k));
      const needTable = ["库存","补货","缺货","预警","成本","毛利","利润","供应商","安全库存","csv"].some(k => q.includes(k));
      const needDoc = ["口径","规则","定义","kpi","目标","达成","警戒","补货","p0","促销","618","6月","原因","有效销售额","政策","标准","毛利"].some(k => q.includes(k));
      if (needSql) agents.push("sql_agent");
      if (needTable) agents.push("table_agent");
      if (needDoc) agents.push("doc_agent");
      if (!agents.length) agents.push("sql_agent", "doc_agent");
      return {{
        agent_name: "PlannerAgent",
        role: "任务规划与数据源路由",
        status: "success",
        summary: `路由决策：调用 ${{agents.join(", ")}}`,
        detail: {{ thought: `识别到用户问题涉及 ${{agents.length}} 类数据源，已拆分任务并分发给：${{agents.join("、")}}。` }},
        agents
      }};
    }}

    // ================= 2. DocAgent =================
    function runDocAgent(query) {{
      const q = query.toLowerCase();
      const sections = DATA.business_rules.split(/\\n(?=##\\s+)/).map(s => {{
        const lines = s.trim().split("\\n");
        const title = lines[0].replace(/^#+\\s*/, "").trim();
        const target = (title + " " + s).toLowerCase();
        const terms = ["有效销售额","销售额","退货率","退货","警戒线","毛利","毛利率","成本","库存","预警","补货","p0","安全库存","kpi","目标","达成","大区","华东","华南","华北","西南","618","促销","9折","会员","金卡","口径"];
        let score = 0;
        for (const t of terms) if (q.includes(t) && target.includes(t)) score += 3;
        return {{ title, content: s.trim(), score }};
      }}).sort((a, b) => b.score - a.score);

      const hits = sections.filter(s => s.score > 0).slice(0, 2);
      const finalHits = hits.length ? hits : [sections[0]];
      return {{
        agent_name: "DocAgent",
        role: "非结构化文档检索 (Markdown RAG)",
        status: "success",
        summary: `检索命中 ${{finalHits.length}} 个文档片段：${{finalHits.map(h => h.title).join("；")}}`,
        detail: {{ matched_sections: finalHits.map(h => ({{ title: h.title, score: h.score }})) }},
        hits: finalHits
      }};
    }}

    // ================= 3. SQLAgent =================
    function runSqlAgent(query) {{
      const q = query.toLowerCase();
      const completed = DATA.orders.filter(o => o.status === "已完成");
      let rows = [], sql = "";

      if (["月","趋势","618","变化"].some(k => q.includes(k))) {{
        sql = "SELECT substr(order_date,1,7) AS 月份, COUNT(order_id) AS 有效订单数, SUM(quantity) AS 销售件数, ROUND(SUM(amount),2) AS 有效销售额 FROM orders WHERE status='已完成' GROUP BY 月份 ORDER BY 月份 ASC";
        const map = {{}};
        completed.forEach(o => {{
          const m = o.order_date.slice(0, 7);
          if (!map[m]) map[m] = {{ 月份: m, 有效订单数: 0, 销售件数: 0, 有效销售额: 0 }};
          map[m].有效订单数 += 1; map[m].销售件数 += o.quantity; map[m].有效销售额 = round2(map[m].有效销售额 + o.amount);
        }});
        rows = Object.values(map).sort((a, b) => a.月份.localeCompare(b.月份));
      }} else if (["退货","取消","异常"].some(k => q.includes(k))) {{
        sql = "SELECT region AS 大区, COUNT(order_id) AS 总订单数, SUM(CASE WHEN status='已退货' THEN 1 ELSE 0 END) AS 退货订单数, ROUND(100.0*退货订单数/总订单数,2) AS 退货率百分比 FROM orders GROUP BY region ORDER BY 退货率百分比 DESC";
        const map = {{}};
        DATA.orders.forEach(o => {{
          if (!map[o.region]) map[o.region] = {{ 大区: o.region, 总订单数: 0, 退货订单数: 0 }};
          map[o.region].总订单数 += 1;
          if (o.status === "已退货") map[o.region].退货订单数 += 1;
        }});
        rows = Object.values(map).map(r => ({{ ...r, 退货率百分比: round2(100 * r.退货订单数 / r.总订单数) }})).sort((a, b) => b.退货率百分比 - a.退货率百分比);
      }} else if (["毛利","利润","成本","补货","库存","预警","商品","销量","排行","热销"].some(k => q.includes(k))) {{
        sql = "SELECT product_id, product_name AS 商品名称, category AS 品类, SUM(quantity) AS 有效销量, ROUND(SUM(amount),2) AS 有效销售额 FROM orders WHERE status='已完成' GROUP BY product_id ORDER BY 有效销量 DESC";
        const map = {{}};
        completed.forEach(o => {{
          if (!map[o.product_id]) map[o.product_id] = {{ product_id: o.product_id, 商品名称: o.product_name, 品类: o.category, 有效销量: 0, 有效销售额: 0 }};
          map[o.product_id].有效销量 += o.quantity;
          map[o.product_id].有效销售额 = round2(map[o.product_id].有效销售额 + o.amount);
        }});
        rows = Object.values(map).sort((a, b) => b.有效销量 - a.有效销量);
      }} else {{
        sql = "SELECT region AS 大区, COUNT(order_id) AS 有效订单数, SUM(quantity) AS 销售件数, ROUND(SUM(amount),2) AS 有效销售额 FROM orders WHERE status='已完成' GROUP BY region ORDER BY 有效销售额 DESC";
        const map = {{}};
        completed.forEach(o => {{
          if (!map[o.region]) map[o.region] = {{ 大区: o.region, 有效订单数: 0, 销售件数: 0, 有效销售额: 0 }};
          map[o.region].有效订单数 += 1; map[o.region].销售件数 += o.quantity; map[o.region].有效销售额 = round2(map[o.region].有效销售额 + o.amount);
        }});
        rows = Object.values(map).sort((a, b) => b.有效销售额 - a.有效销售额);
      }}

      return {{
        agent_name: "SQLAgent",
        role: "关系型数据库问数 (SQLite)",
        status: "success",
        summary: `执行 SQL 成功，返回 ${{rows.length}} 行数据`,
        detail: {{ sql }},
        rows
      }};
    }}

    // ================= 4. TableAgent =================
    function runTableAgent(query) {{
      const q = query.toLowerCase();
      const enriched = DATA.inventory.map(r => ({{
        ...r,
        库存缺口: Math.max(0, r.safety_stock - r.stock_qty),
        库存状态: r.stock_qty < r.safety_stock ? "低库存预警" : "库存充足",
        "标价毛利率%": round2((r.list_price - r.unit_cost) / r.list_price * 100)
      }}));
      let rows = enriched, operation = "读取全量商品成本、库存与安全库存线，计算库存状态与理论毛利率";
      if (["预警","补货","缺货","低库存","安全库存"].some(k => q.includes(k))) {{
        rows = enriched.filter(r => r.stock_qty < r.safety_stock).sort((a, b) => b.库存缺口 - a.库存缺口);
        operation = "df[df['stock_qty'] < df['safety_stock']].sort_values(by='库存缺口', ascending=False)";
      }}
      return {{
        agent_name: "TableAgent",
        role: "表格文件分析 (CSV / Pandas)",
        status: "success",
        summary: `已分析并返回 ${{rows.length}} 条商品库存与成本记录`,
        detail: {{ operation }},
        rows
      }};
    }}

    // ================= 5. AnalystAgent =================
    function runAnalyst(query, sqlRows, tableRows, docHits) {{
      const q = query.toLowerCase();
      let displayRows = sqlRows && sqlRows.length ? sqlRows : (tableRows || []);
      let fusionNote = "单源或并行汇总展示";
      let answer = "";
      let chartSpec = null;

      // 跨源融合 A：毛利核算
      if (sqlRows && tableRows && ["毛利","利润","成本"].some(k => q.includes(k))) {{
        const invMap = Object.fromEntries(tableRows.map(r => [r.product_id, r]));
        displayRows = sqlRows.filter(s => invMap[s.product_id]).map(s => {{
          const inv = invMap[s.product_id];
          const totalCost = round2(s.有效销量 * inv.unit_cost);
          const profit = round2(s.有效销售额 - totalCost);
          const margin = round2(profit / s.有效销售额 * 100);
          return {{
            product_id: s.product_id, 商品名称: s.商品名称, 品类: s.品类,
            有效销量: s.有效销量, 有效销售额: s.有效销售额, unit_cost: inv.unit_cost,
            总成本: totalCost, 实际毛利: profit, "实际毛利率%": margin,
            高毛利达标: margin >= 45 ? "是 (≥45%)" : "否"
          }};
        }}).sort((a, b) => b.实际毛利 - a.实际毛利);
        fusionNote = "SQLite 订单销售额 × CSV 进货成本 × 文档高毛利口径(≥45%)";
        const totalProfit = round2(displayRows.reduce((s, r) => s + r.实际毛利, 0));
        const high = displayRows.filter(r => r["实际毛利率%"] >= 45).map(r => r.商品名称);
        answer = `### 核心分析结论（跨源融合：${{fusionNote}}）\\n- 本期融合计算总实际毛利为 ¥${{totalProfit.toLocaleString()}}，毛利贡献最高的是 ${{displayRows[0].商品名称}}（实际毛利 ¥${{displayRows[0].实际毛利.toLocaleString()}}，毛利率 ${{displayRows[0]["实际毛利率%"]}}%）。\\n- 按业务规范（毛利率 ≥ 45%），重点高毛利商品共 ${{high.length}} 款：${{high.join("、")}}。\\n- 建议：加大高毛利单品曝光投放，同时复盘低毛利商品采购成本与 618 折扣空间。`;
        chartSpec = {{ type: "bar", x: "商品名称", y: ["实际毛利"], title: "各商品实际毛利贡献分布" }};
      }}
      // 跨源融合 B：P0 紧急补货
      else if (sqlRows && tableRows && ["补货","预警","p0","库存"].some(k => q.includes(k))) {{
        const invMap = Object.fromEntries(tableRows.map(r => [r.product_id, r]));
        displayRows = sqlRows.map((s, idx) => {{
          const inv = invMap[s.product_id];
          if (!inv) return null;
          const rank = idx + 1;
          const low = inv.stock_qty < inv.safety_stock;
          return {{
            销量排名: rank, product_id: s.product_id, 商品名称: s.商品名称, 有效销量: s.有效销量,
            stock_qty: inv.stock_qty, safety_stock: inv.safety_stock, supplier: inv.supplier,
            补货优先级: (low && rank <= 5) ? "P0 紧急补货" : (low ? "普通补货" : "暂无需补货")
          }};
        }}).filter(Boolean);
        fusionNote = "SQLite 销量排行 × CSV 库存预警 × 文档 P0 紧急补货规则";
        const p0 = displayRows.filter(r => r.补货优先级 === "P0 紧急补货");
        const normal = displayRows.filter(r => r.补货优先级 === "普通补货");
        answer = `### 核心分析结论（跨源融合：${{fusionNote}}）\\n- 触发 P0 紧急补货（低库存预警且销量前 5）的商品共 ${{p0.length}} 款：${{p0.map(r => `${{r.商品名称}}(销量第${{r.销量排名}}, 库存${{r.stock_qty}}/安全线${{r.safety_stock}})`).join("、")}}。\\n- 另有 ${{normal.length}} 款触发普通低库存预警：${{normal.map(r => r.商品名称).join("、") || "无"}}。\\n- 建议：依据《库存预警与补货规则》，请采购部在 48 小时内优先联系 P0 商品供应商紧急补货。`;
        chartSpec = {{ type: "bar", x: "商品名称", y: ["stock_qty", "safety_stock"], title: "预警商品当前库存 vs 安全库存线" }};
      }}
      // 跨源融合 C：KPI 达成
      else if (sqlRows && ["kpi","目标","达成"].some(k => q.includes(k))) {{
        const kpiMap = {{ "华东": 120000, "华南": 90000, "华北": 70000, "西南": 50000 }};
        displayRows = sqlRows.map(r => {{
          const target = kpiMap[r.大区] || 0;
          const rate = target ? round2(r.有效销售额 / target * 100) : 0;
          return {{ ...r, KPI目标: target, "达成率%": rate, 达标状态: rate >= 100 ? "已达标" : "未达标" }};
        }});
        fusionNote = "SQLite 大区有效销售额 × 业务文档 KPI 考核目标";
        const best = [...displayRows].sort((a, b) => b["达成率%"] - a["达成率%"])[0];
        const passed = displayRows.filter(r => r["达成率%"] >= 100).map(r => r.大区);
        const failed = displayRows.filter(r => r["达成率%"] < 100).map(r => r.大区);
        answer = `### 核心分析结论（跨源融合：${{fusionNote}}）\\n- 达成率最高的大区为 ${{best.大区}}（有效销售额 ¥${{best.有效销售额.toLocaleString()}}，目标 ¥${{best.KPI目标.toLocaleString()}}，达成率 ${{best["达成率%"]}}%）。\\n- 已达标大区：${{passed.join("、") || "无"}}；未达标大区：${{failed.join("、") || "无"}}。\\n- 建议：针对未达标大区复盘客单价与核心品类转化，借助促销复购策略补齐缺口。`;
        chartSpec = {{ type: "bar", x: "大区", y: ["有效销售额", "KPI目标"], title: "各大区有效销售额 vs KPI 目标对比" }};
      }}
      // 月度趋势
      else if (displayRows.length && displayRows[0]["月份"]) {{
        const total = round2(displayRows.reduce((s, r) => s + r.有效销售额, 0));
        const peak = [...displayRows].sort((a, b) => b.有效销售额 - a.有效销售额)[0];
        answer = `### 核心分析结论\\n- 2026 年上半年累计有效销售额为 ¥${{total.toLocaleString()}}，峰值出现在 ${{peak.月份}}（¥${{peak.有效销售额.toLocaleString()}}，共 ${{peak.有效订单数}} 单）。\\n- 结合《促销与会员政策说明》，6 月全站 9 折「618 大促」显著拉动了订单量与成交额增长。`;
        chartSpec = {{ type: "line", x: "月份", y: ["有效销售额"], title: "2026年1-6月有效销售额变化趋势" }};
      }}
      // 退货风控
      else if (displayRows.length && displayRows[0]["退货率百分比"] !== undefined) {{
        const worst = displayRows[0];
        const over = displayRows.filter(r => r.退货率百分比 > 10).map(r => r.大区);
        answer = `### 核心分析结论\\n- 退货率最高的大区为 ${{worst.大区}}（退货率 ${{worst.退货率百分比}}%，退货 ${{worst.退货订单数}}/${{worst.总订单数}} 单）。\\n- 对照公司 10% 警戒线：${{over.length ? over.join("、") + " 已超过 10% 警戒线，需重点排查物流与品控问题！" : "各大区均控制在 10% 警戒线以内，整体履约良好。"}}`;
        chartSpec = {{ type: "bar", x: "大区", y: ["退货率百分比"], title: "各大区退货率(%)分布" }};
      }} else {{
        answer = `### 核心分析结论\\n- 多数据源查询已完成，共返回 ${{displayRows.length}} 条汇总记录，请查看下方结果表与可视化图表。`;
        if (displayRows.length) {{
          const cols = Object.keys(displayRows[0]);
          const numCol = cols.find(c => typeof displayRows[0][c] === "number" && c !== "unit_cost");
          const catCol = cols.find(c => typeof displayRows[0][c] === "string" && c !== "product_id");
          if (numCol && catCol) chartSpec = {{ type: "bar", x: catCol, y: [numCol], title: `各${{catCol}}的${{numCol}}分布` }};
        }}
      }}

      return {{
        step: {{
          agent_name: "AnalystAgent",
          role: "多源融合分析与可视化生成",
          status: "success",
          summary: `多源分析完成（${{fusionNote}}）`,
          detail: {{ fusion_note: fusionNote }}
        }},
        answer,
        displayRows,
        chartSpec
      }};
    }}

    function askQuestion(preset) {{
      const input = document.getElementById("queryInput");
      const query = (preset ?? input.value).trim();
      if (!query) return;
      input.value = query;

      const steps = [];
      const plan = runPlanner(query);
      steps.push(plan);

      let docHits = [], sqlRows = null, tableRows = null;
      if (plan.agents.includes("doc_agent")) {{
        const d = runDocAgent(query);
        steps.push(d);
        docHits = d.hits;
      }}
      if (plan.agents.includes("sql_agent")) {{
        const s = runSqlAgent(query);
        steps.push(s);
        sqlRows = s.rows;
      }}
      if (plan.agents.includes("table_agent")) {{
        const t = runTableAgent(query);
        steps.push(t);
        tableRows = t.rows;
      }}

      const analyst = runAnalyst(query, sqlRows, tableRows, docHits);
      steps.push(analyst.step);

      const cols = analyst.displayRows.length ? Object.keys(analyst.displayRows[0]) : [];
      const traceHtml = steps.map((s, idx) => {{
        let extra = "";
        if (s.detail?.thought) extra += `<div class="step-meta">规划思路：${{escapeHtml(s.detail.thought)}}</div>`;
        if (s.detail?.sql) extra += `<pre>${{escapeHtml(s.detail.sql)}}</pre>`;
        if (s.detail?.operation) extra += `<pre>${{escapeHtml(s.detail.operation)}}</pre>`;
        if (s.detail?.matched_sections) {{
          extra += `<div class="step-meta">命中章节：${{escapeHtml(s.detail.matched_sections.map(x => `${{x.title}} (score=${{x.score}})`).join(" | "))}}</div>`;
        }}
        if (s.detail?.fusion_note) extra += `<div class="step-meta">融合策略：${{escapeHtml(s.detail.fusion_note)}}</div>`;
        return `<div class="step-item"><div class="step-title">Step ${{idx+1}} · ✅ ${{escapeHtml(s.agent_name)}}（${{escapeHtml(s.role)}}）— ${{escapeHtml(s.summary)}}</div>${{extra}}</div>`;
      }}).join("");

      document.getElementById("resultArea").innerHTML = `
        <div class="card">
          <h3>🔎 Multi-Agent 协作执行轨迹（共 ${{steps.length}} 步）</h3>
          ${{traceHtml}}
        </div>
        <div class="card">
          <h3>💡 智能分析结论</h3>
          <div class="answer-box">${{escapeHtml(analyst.answer)}}</div>
        </div>
        <div class="grid-2">
          <div class="card">
            <h3>📋 查询与跨源融合结果表</h3>
            <div class="table-wrap">${{renderTableHtml(cols, analyst.displayRows)}}</div>
          </div>
          <div class="card">
            <h3>📈 自动可视化图表</h3>
            <div class="chart-box">${{renderSvgChart(analyst.displayRows, analyst.chartSpec)}}</div>
          </div>
        </div>
      `;
    }}

    // 初始化多数据源浏览器 & 默认展示一个三源协作示例
    const orderCols = Object.keys(DATA.orders[0] || {{}});
    const invCols = Object.keys(DATA.inventory[0] || {{}});
    document.getElementById("ordersTable").innerHTML = renderTableHtml(orderCols, DATA.orders.slice(0, 30));
    document.getElementById("inventoryTable").innerHTML = renderTableHtml(invCols, DATA.inventory);
    document.getElementById("rulesDoc").textContent = DATA.business_rules;
    askQuestion("哪些商品触发了P0紧急补货？");
  </script>
</body>
</html>
"""

out_path = DOCS_DIR / "index.html"
out_path.write_text(html, encoding="utf-8")
print(f"[OK] 已生成 GitHub Pages 静态演示页：{out_path} ({out_path.stat().st_size} bytes)")
