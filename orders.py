from datetime import date, timedelta
import streamlit as st

from auth.permissions import require_authenticated
from config import ORDER_STATUS_LABELS, PAYMENT_METHODS
from database.db import get_conn
from services.order_service import get_order_detail, list_orders, refund_or_cancel_order
from services.pricing_service import money
from services.receipt_service import generate_receipt_pdf


def render_orders(user: dict) -> None:
    fresh_user = require_authenticated(user)
    st.title("Lịch sử hóa đơn")

    c1, c2, c3, c4 = st.columns([1.5, 1, 1, 1.5])
    search_code = c1.text_input("Tìm mã hóa đơn", placeholder="VD: MT26...")
    start_d = c2.date_input("Từ ngày", value=date.today() - timedelta(days=30))
    end_d = c3.date_input("Đến ngày", value=date.today())

    filter_uid = None
    if fresh_user["role"] == "admin":
        with get_conn() as conn:
            emps = [dict(r) for r in conn.execute("SELECT id, full_name FROM users ORDER BY full_name").fetchall()]
        emp_opts = [None] + [e["id"] for e in emps]
        emp_names = {e["id"]: e["full_name"] for e in emps}
        filter_uid = c4.selectbox(
            "Nhân viên",
            emp_opts,
            format_func=lambda uid: "Tất cả nhân viên" if uid is None else emp_names[uid],
        )
    else:
        c4.info("Chỉ hiển thị hóa đơn của bạn")

    orders = list_orders(
        user=fresh_user,
        search_code=search_code,
        start_date=start_d.isoformat(),
        end_date=end_d.isoformat(),
        filter_user_id=filter_uid,
    )

    if not orders:
        st.info("Không có hóa đơn nào phù hợp bộ lọc.")
        return

    st.dataframe(
        [
            {
                "Mã hóa đơn": o["order_code"],
                "Ngày giờ": o["created_at"][:19].replace("T", " "),
                "Nhân viên": o["cashier_name_snapshot"],
                "Số ly": o["item_count"],
                "Tổng thanh toán": money(o["total"]),
                "Thanh toán": PAYMENT_METHODS.get(o["payment_method"], o["payment_method"]),
                "Trạng thái": ORDER_STATUS_LABELS.get(o["status"], o["status"]),
            }
            for o in orders
        ],
        use_container_width=True,
        hide_index=True,
    )

    order_map = {o["id"]: o for o in orders}
    selected_id = st.selectbox(
        "Chọn hóa đơn để xem chi tiết / Xuất PDF",
        list(order_map.keys()),
        format_func=lambda oid: f"{order_map[oid]['order_code']} — {money(order_map[oid]['total'])} ({ORDER_STATUS_LABELS.get(order_map[oid]['status'], '')})",
    )

    detail = get_order_detail(selected_id, fresh_user)
    if not detail:
        return

    order = detail["order"]
    items = detail["items"]
    payment = detail["payment"]

    with st.container(border=True):
        st.subheader(f"Chi tiết hóa đơn {order['order_code']}")
        st.write(
            f"Thu ngân: **{order['cashier_name_snapshot']}** | "
            f"Thời gian: **{order['created_at'][:19].replace('T', ' ')}** | "
            f"Trạng thái: **{ORDER_STATUS_LABELS.get(order['status'], order['status'])}**"
        )
        if order["refund_reason"]:
            st.warning(f"Lý do hủy/hoàn tiền: {order['refund_reason']}")

        for it in items:
            tops = ", ".join(t["topping_name_snapshot"] for t in it["toppings"])
            top_txt = f" | Topping: {tops}" if tops else ""
            st.write(
                f"- **{it['product_name_snapshot']} ({it['size_code']})** — "
                f"Đường {it['sugar_level']}, Đá {it['ice_level']}{top_txt} — "
                f"{it['qty']} × {money(it['unit_price'])} = **{money(it['line_total'])}**"
            )

        st.write(f"Tổng thanh toán: **{money(order['total'])}** ({PAYMENT_METHODS.get(payment['method'], payment['method'])})")
        pdf_path = generate_receipt_pdf(order, items, payment)
        st.download_button(
            f"Xuất lại PDF ({pdf_path.name})",
            data=pdf_path.read_bytes(),
            file_name=pdf_path.name,
            mime="application/pdf",
            type="primary",
        )

        if fresh_user["role"] == "admin" and order["status"] == "paid":
            with st.expander("Xử lý hoàn tiền / Hủy hóa đơn (Admin)"):
                with st.form(f"refund_form_{order['id']}"):
                    new_status = st.selectbox("Hành động", ["refunded", "cancelled"], format_func=lambda s: "Hoàn tiền" if s == "refunded" else "Hủy đơn")
                    reason = st.text_input("Lý do bắt buộc")
                    if st.form_submit_button("Xác nhận xử lý"):
                        try:
                            refund_or_cancel_order(order["id"], new_status, reason, fresh_user)
                            st.success("Đã cập nhật trạng thái hóa đơn.")
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))
