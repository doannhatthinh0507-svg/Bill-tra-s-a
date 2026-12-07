from io import BytesIO
from pathlib import Path
import pandas as pd

from auth.permissions import require_admin
from database.db import get_conn


def get_analytics_bundle(
    user: dict,
    start_date: str,
    end_date: str,
    db_path: Path | None = None,
) -> dict:
    require_admin(user, db_path=db_path)

    with get_conn(db_path) as conn:
        orders_df = pd.read_sql_query(
            """
            SELECT o.id, o.order_code, o.cashier_name_snapshot AS cashier,
                   o.subtotal, o.discount_amount, o.surcharge_amount, o.total,
                   o.status, o.created_at,
                   COALESCE(p.method, 'cash') AS payment_method
            FROM orders o
            LEFT JOIN payments p ON p.order_id = o.id
            WHERE o.status = 'paid'
              AND substr(o.created_at, 1, 10) BETWEEN ? AND ?
            ORDER BY o.created_at DESC
            """,
            conn,
            params=(start_date, end_date),
        )

        items_df = pd.read_sql_query(
            """
            SELECT oi.product_name_snapshot AS product_name,
                   COALESCE(c.name, 'Khác') AS category_name,
                   oi.qty, oi.line_total,
                   (oi.cost_price_snapshot * oi.qty) AS cost_total,
                   substr(o.created_at, 1, 10) AS order_date
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            LEFT JOIN products pr ON pr.id = oi.product_id
            LEFT JOIN categories c ON c.id = pr.category_id
            WHERE o.status = 'paid'
              AND substr(o.created_at, 1, 10) BETWEEN ? AND ?
            """,
            conn,
            params=(start_date, end_date),
        )

        all_products_df = pd.read_sql_query(
            "SELECT name AS product_name FROM products WHERE active = 1",
            conn,
        )

    total_revenue = int(orders_df["total"].sum()) if not orders_df.empty else 0
    total_orders = int(len(orders_df))
    avg_order = int(total_revenue // total_orders) if total_orders > 0 else 0
    total_cups = int(items_df["qty"].sum()) if not items_df.empty else 0
    total_cost = int(items_df["cost_total"].sum()) if not items_df.empty else 0
    total_profit = total_revenue - total_cost

    if not orders_df.empty:
        orders_df["day"] = orders_df["created_at"].str.slice(0, 10)
        dt_series = pd.to_datetime(orders_df["day"])
        orders_df["week"] = dt_series.dt.strftime("%Y-W%W")
        orders_df["month"] = orders_df["created_at"].str.slice(0, 7)
        orders_df["year"] = orders_df["created_at"].str.slice(0, 4)

    if not items_df.empty:
        prod_perf = (
            items_df.groupby("product_name", as_index=False)
            .agg(total_qty=("qty", "sum"), total_revenue=("line_total", "sum"))
            .sort_values(["total_qty", "total_revenue"], ascending=[False, False])
        )
        cat_perf = (
            items_df.groupby("category_name", as_index=False)
            .agg(total_qty=("qty", "sum"), total_revenue=("line_total", "sum"))
            .sort_values("total_revenue", ascending=False)
        )
    else:
        prod_perf = pd.DataFrame(columns=["product_name", "total_qty", "total_revenue"])
        cat_perf = pd.DataFrame(columns=["category_name", "total_qty", "total_revenue"])

    slow_products = all_products_df.merge(prod_perf, on="product_name", how="left").fillna(
        {"total_qty": 0, "total_revenue": 0}
    )
    slow_products["total_qty"] = slow_products["total_qty"].astype(int)
    slow_products["total_revenue"] = slow_products["total_revenue"].astype(int)
    slow_products = slow_products.sort_values(["total_qty", "product_name"], ascending=[True, True]).head(10)

    return {
        "kpis": {
            "total_revenue": total_revenue,
            "total_orders": total_orders,
            "avg_order": avg_order,
            "total_cups": total_cups,
            "total_profit": total_profit,
        },
        "orders_df": orders_df,
        "items_df": items_df,
        "top_products": prod_perf.head(10),
        "slow_products": slow_products,
        "category_revenue": cat_perf,
    }


def export_report_excel(bundle: dict, start_date: str, end_date: str) -> bytes:
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        kpi_df = pd.DataFrame([
            {"Chỉ tiêu": "Từ ngày", "Giá trị": start_date},
            {"Chỉ tiêu": "Đến ngày", "Giá trị": end_date},
            {"Chỉ tiêu": "Tổng doanh thu (VND)", "Giá trị": bundle["kpis"]["total_revenue"]},
            {"Chỉ tiêu": "Lợi nhuận ước tính (VND)", "Giá trị": bundle["kpis"]["total_profit"]},
            {"Chỉ tiêu": "Tổng số đơn hàng", "Giá trị": bundle["kpis"]["total_orders"]},
            {"Chỉ tiêu": "Giá trị đơn trung bình (VND)", "Giá trị": bundle["kpis"]["avg_order"]},
            {"Chỉ tiêu": "Tổng số ly đã bán", "Giá trị": bundle["kpis"]["total_cups"]},
        ])
        kpi_df.to_excel(writer, sheet_name="TongQuan", index=False)
        bundle["orders_df"].to_excel(writer, sheet_name="HoaDon", index=False)
        bundle["top_products"].to_excel(writer, sheet_name="SanPhamBanChay", index=False)
        bundle["category_revenue"].to_excel(writer, sheet_name="TheoDanhMuc", index=False)
    return buf.getvalue()
