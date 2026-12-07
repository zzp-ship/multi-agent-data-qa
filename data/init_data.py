"""
初始化模拟多数据源：
1. data/sales.db          -> 关系型数据库 (SQLite)：订单表 orders、客户表 customers
2. data/inventory.csv     -> 表格文件 (CSV)：商品分类、进货成本、当前库存、安全库存预警线
3. data/business_rules.md -> 非结构化文档 (Markdown)：业务指标口径、退货/补贴规则、考核标准
"""

from pathlib import Path
import sqlite3
import random
from datetime import datetime, timedelta
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent
DB_PATH = DATA_DIR / "sales.db"
CSV_PATH = DATA_DIR / "inventory.csv"
DOC_PATH = DATA_DIR / "business_rules.md"


def init_inventory_csv() -> pd.DataFrame:
    """生成商品库存与成本表 (CSV 数据源)"""
    products = [
        {"product_id": "P001", "product_name": "无线降噪耳机 Pro", "category": "数码配件", "unit_cost": 420, "list_price": 799, "stock_qty": 35, "safety_stock": 50, "supplier": "声科电子"},
        {"product_id": "P002", "product_name": "机械键盘 K87", "category": "数码配件", "unit_cost": 180, "list_price": 349, "stock_qty": 120, "safety_stock": 60, "supplier": "键趣科技"},
        {"product_id": "P003", "product_name": "智能运动手表 S3", "category": "智能穿戴", "unit_cost": 550, "list_price": 1099, "stock_qty": 18, "safety_stock": 40, "supplier": "智环精密"},
        {"product_id": "P004", "product_name": "便携充电宝 20000mAh", "category": "数码配件", "unit_cost": 65, "list_price": 149, "stock_qty": 260, "safety_stock": 100, "supplier": "能量源制造"},
        {"product_id": "P005", "product_name": "人体工学护腰椅", "category": "办公家具", "unit_cost": 680, "list_price": 1399, "stock_qty": 22, "safety_stock": 30, "supplier": "舒坐家居"},
        {"product_id": "P006", "product_name": "护眼台灯 L2", "category": "办公家具", "unit_cost": 95, "list_price": 229, "stock_qty": 145, "safety_stock": 80, "supplier": "明光照明"},
        {"product_id": "P007", "product_name": "27寸 4K 显示器", "category": "电脑外设", "unit_cost": 1150, "list_price": 1999, "stock_qty": 12, "safety_stock": 25, "supplier": "视界显示"},
        {"product_id": "P008", "product_name": "轻薄蓝牙鼠标", "category": "电脑外设", "unit_cost": 45, "list_price": 119, "stock_qty": 310, "safety_stock": 100, "supplier": "键趣科技"},
    ]
    df = pd.DataFrame(products)
    df.to_csv(CSV_PATH, index=False, encoding="utf-8-sig")
    return df


def init_sales_sqlite(products_df: pd.DataFrame) -> None:
    """生成销售订单与客户数据库 (SQLite 数据源)"""
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE customers (
        customer_id TEXT PRIMARY KEY,
        customer_name TEXT NOT NULL,
        region TEXT NOT NULL,
        vip_level TEXT NOT NULL,
        register_date TEXT NOT NULL
    )
    """)

    cur.execute("""
    CREATE TABLE orders (
        order_id TEXT PRIMARY KEY,
        order_date TEXT NOT NULL,
        customer_id TEXT NOT NULL,
        region TEXT NOT NULL,
        product_id TEXT NOT NULL,
        product_name TEXT NOT NULL,
        category TEXT NOT NULL,
        quantity INTEGER NOT NULL,
        unit_price REAL NOT NULL,
        amount REAL NOT NULL,
        status TEXT NOT NULL,
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
    )
    """)

    random.seed(42)
    regions = ["华东", "华南", "华北", "西南"]
    vip_levels = ["普通会员", "银卡会员", "金卡会员"]
    first_names = ["张", "李", "王", "刘", "陈", "杨", "赵", "黄", "周", "吴"]
    second_names = ["伟", "芳", "敏", "静", "磊", "洋", "勇", "艳", "杰", "明"]

    customers = []
    for i in range(1, 31):
        cid = f"C{i:03d}"
        name = random.choice(first_names) + random.choice(second_names)
        region = regions[i % len(regions)]
        vip = random.choices(vip_levels, weights=[0.5, 0.3, 0.2])[0]
        reg_date = (datetime(2025, 1, 1) + timedelta(days=random.randint(0, 300))).strftime("%Y-%m-%d")
        customers.append((cid, name, region, vip, reg_date))

    cur.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?)", customers)

    # 生成 2026 年 1 月到 6 月的 180 条订单数据
    orders = []
    product_rows = products_df.to_dict(orient="records")
    # 设定不同大区的权重，让数据有明显的业务特征（华东最强，西南增长快）
    region_weights = {"华东": 0.38, "华南": 0.27, "华北": 0.20, "西南": 0.15}
    customer_by_region = {r: [c[0] for c in customers if c[2] == r] for r in regions}

    start_date = datetime(2026, 1, 1)
    for idx in range(1, 181):
        oid = f"ORD2026{idx:04d}"
        # 越接近 5-6 月订单越多（模拟 618 促销趋势）
        month_choices = [1, 2, 3, 4, 5, 6]
        month = random.choices(month_choices, weights=[12, 10, 15, 16, 20, 27])[0]
        day = random.randint(1, 28)
        order_date = f"2026-{month:02d}-{day:02d}"

        region = random.choices(list(region_weights.keys()), weights=list(region_weights.values()))[0]
        cid = random.choice(customer_by_region[region])
        prod = random.choice(product_rows)
        qty = random.randint(1, 5)
        # 6 月 618 促销九折
        discount = 0.9 if month == 6 else 1.0
        unit_price = round(prod["list_price"] * discount, 2)
        amount = round(unit_price * qty, 2)
        status = random.choices(["已完成", "已退货", "已取消"], weights=[0.88, 0.08, 0.04])[0]

        orders.append((
            oid, order_date, cid, region,
            prod["product_id"], prod["product_name"], prod["category"],
            qty, unit_price, amount, status
        ))

    cur.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", orders)
    conn.commit()
    conn.close()


def init_business_rules_doc() -> None:
    """生成企业业务指标口径与运营制度文档 (Markdown 非结构化数据源)"""
    content = """# 电商平台业务指标口径与运营规范（2026版）

## 1. 核心销售指标口径
- **有效销售额（GMV_Net）**：仅统计订单状态为 `已完成` 的订单总金额（`amount`），不包含 `已退货` 和 `已取消` 的订单。
- **退货率**：退货率 = 状态为 `已退货` 的订单数 / 总订单数 × 100%。公司警戒线为 **10%**，若某品类或大区退货率超过 10% 需重点排查。
- **毛利与毛利率**：
  - 单件毛利 = 实际成交单价（`unit_price`） - 进货成本（`unit_cost`，见库存表 `inventory.csv`）。
  - 商品毛利率 = (有效销售额 - 对应商品总成本) / 有效销售额 × 100%。
  - 重点高毛利商品定义：毛利率 ≥ 45% 的商品。

## 2. 库存预警与补货规则
- **低库存预警**：当商品的当前库存量（`stock_qty`）低于安全库存线（`safety_stock`）时，系统必须触发**补货预警**。
- **紧急补货优先级**：若某商品处于低库存预警状态，且近半年销量排名前 5，则标记为 **P0 紧急补货**，采购部需在 48 小时内联系供应商补货。

## 3. 2026 年上半年大区考核目标（KPI）
- **华东区**：上半年有效销售额目标为 **120,000 元**。
- **华南区**：上半年有效销售额目标为 **90,000 元**。
- **华北区**：上半年有效销售额目标为 **70,000 元**。
- **西南区**：上半年有效销售额目标为 **50,000 元**。

## 4. 促销与会员政策说明
- **618 大促政策**：2026 年 6 月全站商品实行 9 折优惠，因此 6 月订单量通常显著高于其他月份，但单品毛利率会略有下降。
- **金卡会员权益**：金卡会员享受优先发货和 7 天无理由退换服务，是平台复购的核心群体。
"""
    DOC_PATH.write_text(content.strip() + "\n", encoding="utf-8")


def init_all() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    df = init_inventory_csv()
    init_sales_sqlite(df)
    init_business_rules_doc()
    print(f"[OK] 已生成多数据源：\n  1. {DB_PATH}\n  2. {CSV_PATH}\n  3. {DOC_PATH}")


if __name__ == "__main__":
    init_all()
