import streamlit as st

from auth.permissions import require_admin
from database.db import get_conn, now_iso
from services.order_service import log_activity
from services.pricing_service import money


def render_categories(user: dict) -> None:
    admin = require_admin(user)
    st.title("Quản lý Danh mục & Size")

    tab_cat, tab_size = st.tabs(["Danh mục", "Size đồ uống"])

    with tab_cat:
        with st.form("add_cat_form", clear_on_submit=True):
            c1, c2 = st.columns([3, 1])
            name = c1.text_input("Tên danh mục")
            sort_order = int(c2.number_input("Thứ tự hiển thị", min_value=0, value=10, step=1))
            if st.form_submit_button("Thêm danh mục", type="primary"):
                if not name.strip():
                    st.error("Tên danh mục không được để trống.")
                else:
                    try:
                        ts = now_iso()
                        with get_conn() as conn:
                            conn.execute(
                                "INSERT INTO categories (name, sort_order, active, created_at, updated_at) VALUES (?, ?, 1, ?, ?)",
                                (name.strip(), sort_order, ts, ts),
                            )
                        log_activity(admin, "CREATE_CATEGORY", "category", "", f"Thêm danh mục {name.strip()}")
                        st.success("Đã thêm danh mục.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Lỗi: {exc}")

        with get_conn() as conn:
            cats = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT c.*, COUNT(p.id) AS prod_count
                    FROM categories c
                    LEFT JOIN products p ON p.category_id = c.id
                    GROUP BY c.id
                    ORDER BY c.sort_order ASC, c.id ASC
                    """
                ).fetchall()
            ]
        for c in cats:
            c1, c2, c3, c4 = st.columns([3, 1.5, 1.5, 1.5])
            c1.write(f"**{c['name']}**")
            c2.write(f"Thứ tự: {c['sort_order']}")
            c3.write(f"{c['prod_count']} món")
            if c4.button("Bật / Tắt", key=f"cat_tog_{c['id']}"):
                with get_conn() as conn:
                    conn.execute("UPDATE categories SET active = ?, updated_at = ? WHERE id = ?", (0 if c["active"] else 1, now_iso(), c["id"]))
                st.rerun()

    with tab_size:
        with get_conn() as conn:
            sizes = [dict(r) for r in conn.execute("SELECT * FROM sizes ORDER BY sort_order ASC").fetchall()]
        for s in sizes:
            with st.form(f"size_form_{s['id']}"):
                sc1, sc2, sc3, sc4 = st.columns([1.2, 2, 2, 1.2])
                sc1.write(f"Size **{s['code']}**")
                s_name = sc2.text_input("Tên hiển thị", value=s["name"], label_visibility="collapsed")
                s_extra = int(sc3.number_input("Phụ thu (VNĐ)", min_value=0, step=1000, value=int(s["extra_price"]), label_visibility="collapsed"))
                if sc4.form_submit_button("Lưu"):
                    with get_conn() as conn:
                        conn.execute(
                            "UPDATE sizes SET name = ?, extra_price = ?, updated_at = ? WHERE id = ?",
                            (s_name.strip(), s_extra, now_iso(), s["id"]),
                        )
                    log_activity(admin, "UPDATE_SIZE", "size", str(s["id"]), f"Size {s['code']} phụ thu {money(s_extra)}")
                    st.success(f"Đã cập nhật size {s['code']}")
                    st.rerun()
