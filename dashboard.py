from datetime import date, timedelta
import plotly.express as px
import streamlit as st

from auth.permissions import require_admin
from components.ui import render_kpi_card
from config import COLORS, PAYMENT_METHODS
from database.db import backup_database
from services.analytics_service import export_report_excel, get_analytics_bundle
from services.pricing_service import money


def _resolve_date_range(preset: str) -> tuple[date, date]:
    today = date.today()
    if preset == "Hôm nay":
        return today, today
    if preset == "Hôm qua":
        y = today - timedelta(days=1)
        return y, y
    if preset == "7 ngày gần nhất":
        return today - timedelta(days=6), today
    if preset == "30 ngày gần nhất":
        return today - timedelta(days=29), today
    if preset == "Tháng này":
        return today.replace(day=1), today
    if preset == "Tháng trước":
        first_this = today.replace(day=1)
        last_prev = first_this - timedelta(days=1)
        return last_prev.replace(day=1), last_prev
    return today - timedelta(days=6), today


def render_dashboard(user: dict) -> None:
    admin = require_admin(user)
    st.title("Doanh thu & Báo cáo quản trị")

    presets = [
        "Hôm nay",
        "Hôm qua",
        "7 ngày gần nhất",
        "30 ngày gần nhất",
        "Tháng này",
        "Tháng trước",
        "Tùy chỉnh",
    ]
    c_f1, c_f2, c_f3 = st.columns([1.5, 1, 1])
    preset = c_f1.selectbox("Khoảng thời gian", presets, index=3)
    if preset == "Tùy chỉnh":
        start_d = c_f2.date_input("Từ ngày", value=date.today() - timedelta(days=29))
        end_d = c_f3.date_input("Đến ngày", value=date.today())
    else:
        start_d, end_d = _resolve_date_range(preset)
        c_f2.date_input("Từ ngày", value=start_d, disabled=True)
        c_f3.date_input("Đến ngày", value=end_d, disabled=True)

    if start_d > end_d:
        st.error("Ngày bắt đầu phải nhỏ hơn hoặc bằng ngày kết thúc.")
        return

    bundle = get_analytics_bundle(admin, start_d.isoformat(), end_d.isoformat())
    kpis = bundle["kpis"]

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi_card("Tổng doanh thu", money(kpis["total_revenue"]))
    with k2:
        render_kpi_card("Tổng đơn hàng", str(kpis["total_orders"]))
    with k3:
        render_kpi_card("Giá trị đơn TB", money(kpis["avg_order"]))
    with k4:
        render_kpi_card("Sản phẩm đã bán", str(kpis["total_cups"]))
    with k5:
        render_kpi_card("Lợi nhuận gộp", money(kpis["total_profit"]))

    st.markdown("<br>", unsafe_allow_html=True)
    tab_chart, tab_export = st.tabs(["Biểu đồ & Phân tích", "Xuất Excel & Sao lưu SQLite"])

    with tab_chart:
        orders_df = bundle["orders_df"]
        c_rev, c_gran = st.columns([3, 1])
        c_rev.subheader("Biểu đồ doanh thu")
        gran = c_gran.selectbox("Theo kỳ", ["Ngày", "Tuần", "Tháng", "Năm"])
        gran_col = {"Ngày": "day", "Tuần": "week", "Tháng": "month", "Năm": "year"}[gran]

        if not orders_df.empty:
            rev_df = orders_df.groupby(gran_col, as_index=False)["total"].sum().sort_values(gran_col)
            fig_rev = px.bar(
                rev_df,
                x=gran_col,
                y="total",
                labels={gran_col: gran, "total": "Doanh thu (VNĐ)"},
                color_discrete_sequence=[COLORS["primary"]],
            )
            fig_rev.update_layout(margin=dict(l=10, r=10, t=20, b=10), plot_bgcolor="white")
            st.plotly_chart(fig_rev, use_container_width=True)
        else:
            st.info("Chưa có đơn hàng đã thanh toán trong khoảng thời gian này.")

        col_cat, col_pay = st.columns(2)
        with col_cat:
            st.subheader("Cơ cấu theo danh mục")
            cat_df = bundle["category_revenue"]
            if not cat_df.empty:
                fig_cat = px.pie(
                    cat_df,
                    names="category_name",
                    values="total_revenue",
                    hole=0.45,
                    color_discrete_sequence=[COLORS["primary"], COLORS["gold"], "#334155", "#D9B99B", "#64748B"],
                )
                st.plotly_chart(fig_cat, use_container_width=True)
            else:
                st.caption("Chưa có dữ liệu.")

        with col_pay:
            st.subheader("Phương thức thanh toán")
            if not orders_df.empty:
                pay_df = orders_df.groupby("payment_method", as_index=False)["total"].sum()
                pay_df["method_label"] = pay_df["payment_method"].map(lambda m: PAYMENT_METHODS.get(m, m))
                fig_pay = px.pie(
                    pay_df,
                    names="method_label",
                    values="total",
                    hole=0.45,
                    color_discrete_sequence=[COLORS["primary"], COLORS["gold"], "#64748B"],
                )
                st.plotly_chart(fig_pay, use_container_width=True)
            else:
                st.caption("Chưa có dữ liệu.")

        col_top, col_slow = st.columns(2)
        with col_top:
            st.subheader("Top 10 sản phẩm bán chạy")
            top_df = bundle["top_products"]
            if not top_df.empty:
                fig_top = px.bar(
                    top_df.sort_values("total_qty", ascending=True),
                    x="total_qty",
                    y="product_name",
                    orientation="h",
                    labels={"total_qty": "Số ly", "product_name": "Sản phẩm"},
                    color_discrete_sequence=[COLORS["primary"]],
                )
                fig_top.update_layout(margin=dict(l=10, r=10, t=20, b=10), plot_bgcolor="white")
                st.plotly_chart(fig_top, use_container_width=True)
            else:
                st.caption("Chưa có dữ liệu.")

        with col_slow:
            st.subheader("Sản phẩm bán chậm")
            slow_df = bundle["slow_products"]
            if not slow_df.empty:
                st.dataframe(
                    slow_df.rename(columns={"product_name": "Sản phẩm", "total_qty": "Số ly", "total_revenue": "Doanh thu"}),
                    use_container_width=True,
                    hide_index=True,
                )

        col_staff, col_recent = st.columns(2)
        with col_staff:
            st.subheader("Doanh thu theo nhân viên")
            if not orders_df.empty:
                emp_df = (
                    orders_df.groupby("cashier", as_index=False)
                    .agg(orders=("id", "count"), revenue=("total", "sum"))
                    .sort_values("revenue", ascending=False)
                )
                emp_df["revenue"] = emp_df["revenue"].map(money)
                st.dataframe(
                    emp_df.rename(columns={"cashier": "Nhân viên", "orders": "Số đơn", "revenue": "Doanh thu"}),
                    use_container_width=True,
                    hide_index=True,
                )
        with col_recent:
            st.subheader("Đơn hàng gần đây")
            if not orders_df.empty:
                rec = orders_df.head(10)[["order_code", "cashier", "total", "created_at"]].copy()
                rec["total"] = rec["total"].map(money)
                rec["created_at"] = rec["created_at"].str.slice(0, 19).str.replace("T", " ")
                st.dataframe(
                    rec.rename(columns={"order_code": "Mã đơn", "cashier": "Thu ngân", "total": "Tổng tiền", "created_at": "Thời gian"}),
                    use_container_width=True,
                    hide_index=True,
                )

    with tab_export:
        excel_bytes = export_report_excel(bundle, start_d.isoformat(), end_d.isoformat())
        st.download_button(
            "Xuất báo cáo Excel (.xlsx)",
            data=excel_bytes,
            file_name=f"BaoCao_AtelierTea_{start_d}_{end_d}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary",
        )
        st.divider()
        st.subheader("Sao lưu cơ sở dữ liệu SQLite")
        if st.button("Tạo bản sao lưu SQLite ngay"):
            dest = backup_database()
            st.success(f"Đã tạo bản sao lưu: {dest.name}")
            st.download_button(
                f"Tải file sao lưu ({dest.name})",
                data=dest.read_bytes(),
                file_name=dest.name,
                mime="application/octet-stream",
            )
