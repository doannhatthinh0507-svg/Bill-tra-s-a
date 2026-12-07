import streamlit as st

from auth.permissions import require_admin, require_authenticated
from database.db import get_conn, now_iso
from services.order_service import log_activity


def get_low_stock_alerts() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT sku, name, unit, quantity, min_quantity FROM inventory_items WHERE quantity <= min_quantity ORDER BY name"
        ).fetchall()
    return [dict(r) for r in rows]


def render_inventory(user: dict) -> None:
    fresh_user = require_authenticated(user)
    st.title("Quản lý Tồn kho nguyên liệu")

    low_items = get_low_stock_alerts()
    if low_items:
        st.warning(
            f"Cảnh báo: Có {len(low_items)} nguyên liệu dưới mức tồn tối thiểu: "
            + ", ".join(f"{i['name']} ({i['quantity']:g} {i['unit']})" for i in low_items)
        )

    if fresh_user["role"] == "admin":
        with st.expander("Thêm nguyên liệu mới"):
            with st.form("add_inv_form", clear_on_submit=True):
                c1, c2, c3 = st.columns(3)
                sku = c1.text_input("Mã NL", placeholder="VD: NL09")
                name = c2.text_input("Tên nguyên liệu")
                unit = c3.text_input("Đơn vị", value="kg")
                c4, c5 = st.columns(2)
                qty = float(c4.number_input("Số lượng hiện có", min_value=0.0, value=10.0, step=0.5))
                min_qty = float(c5.number_input("Mức cảnh báo tối thiểu", min_value=0.0, value=3.0, step=0.5))
                if st.form_submit_button("Lưu nguyên liệu", type="primary"):
                    if not sku.strip() or not name.strip():
                        st.error("Mã và tên nguyên liệu không được để trống.")
                    else:
                        try:
                            with get_conn() as conn:
                                conn.execute(
                                    "INSERT INTO inventory_items (sku, name, unit, quantity, min_quantity, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                                    (sku.strip().upper(), name.strip(), unit.strip(), qty, min_qty, now_iso()),
                                )
                            log_activity(fresh_user, "CREATE_INVENTORY", "inventory", sku.strip().upper(), f"Thêm {name.strip()}")
                            st.success("Đã thêm nguyên liệu.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Lỗi: {exc}")

    with get_conn() as conn:
        items = [dict(r) for r in conn.execute("SELECT * FROM inventory_items ORDER BY sku ASC").fetchall()]

    st.dataframe(
        [
            {
                "Mã": it["sku"],
                "Nguyên liệu": it["name"],
                "Tồn kho": f"{it['quantity']:g} {it['unit']}",
                "Tối thiểu": f"{it['min_quantity']:g} {it['unit']}",
                "Trạng thái": "Sắp hết" if it["quantity"] <= it["min_quantity"] else "Đủ hàng",
                "Cập nhật": it["updated_at"][:19].replace("T", " "),
            }
            for it in items
        ],
        use_container_width=True,
        hide_index=True,
    )

    if fresh_user["role"] == "admin" and items:
        st.subheader("Điều chỉnh số lượng tồn kho (Admin)")
        item_map = {it["id"]: it for it in items}
        sel_id = st.selectbox(
            "Chọn nguyên liệu",
            list(item_map.keys()),
            format_func=lambda iid: f"[{item_map[iid]['sku']}] {item_map[iid]['name']} ({item_map[iid]['quantity']:g} {item_map[iid]['unit']})",
        )
        sel = item_map[sel_id]
        with st.form("adj_inv_form"):
            c1, c2 = st.columns(2)
            new_qty = float(c1.number_input("Số lượng mới", min_value=0.0, value=float(sel["quantity"]), step=0.5))
            new_min = float(c2.number_input("Mức tối thiểu", min_value=0.0, value=float(sel["min_quantity"]), step=0.5))
            if st.form_submit_button("Cập nhật tồn kho", type="primary"):
                require_admin(fresh_user)
                with get_conn() as conn:
                    conn.execute(
                        "UPDATE inventory_items SET quantity = ?, min_quantity = ?, updated_at = ? WHERE id = ?",
                        (new_qty, new_min, now_iso(), sel["id"]),
                    )
                log_activity(fresh_user, "UPDATE_INVENTORY", "inventory", str(sel["id"]), f"{sel['name']} -> {new_qty} {sel['unit']}")
                st.success("Đã cập nhật tồn kho.")
                st.rerun()
