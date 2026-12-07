from datetime import date, timedelta
import streamlit as st

from auth.permissions import require_admin
from database.db import backup_database
from services.analytics_service import export_report_excel, get_analytics_bundle
from services.pricing_service import money


def render_reports(user: dict) -> None:
    admin = require_admin(user)
    st.title("Báo cáo doanh thu & Sao lưu dữ liệu")

    c1, c2 = st.columns(2)
    start_d = c1.date_input("Từ ngày", value=date.today() - timedelta(days=30))
    end_d = c2.date_input("Đến ngày", value=date.today())

    if start_d > end_d:
        st.error("Ngày bắt đầu phải nhỏ hơn hoặc bằng ngày kết thúc.")
        return

    bundle = get_analytics_bundle(admin, start_d.isoformat(), end_d.isoformat())
    kpis = bundle["kpis"]

    m1, m2, m3 = st.columns(3)
    m1.metric("Số đơn đã thanh toán", kpis["total_orders"])
    m2.metric("Tổng doanh thu", money(kpis["total_revenue"]))
    m3.metric("Lợi nhuận gộp", money(kpis["total_profit"]))

    st.subheader("Sản phẩm bán chạy trong kỳ")
    if not bundle["top_products"].empty:
        st.dataframe(
            bundle["top_products"].rename(columns={"product_name": "Sản phẩm", "total_qty": "Số ly", "total_revenue": "Doanh thu"}),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Chưa có dữ liệu trong khoảng thời gian này.")

    excel_bytes = export_report_excel(bundle, start_d.isoformat(), end_d.isoformat())
    st.download_button(
        "Xuất báo cáo Excel (.xlsx)",
        data=excel_bytes,
        file_name=f"BaoCao_MilkTeaPOS_{start_d}_{end_d}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
    )

    st.divider()
    st.subheader("Sao lưu cơ sở dữ liệu SQLite")
    if st.button("Tạo bản sao lưu ngay"):
        dest = backup_database()
        st.success(f"Đã sao lưu cơ sở dữ liệu tại: {dest.name}")
        st.download_button(
            f"Tải file sao lưu ({dest.name})",
            data=dest.read_bytes(),
            file_name=dest.name,
            mime="application/octet-stream",
        )
