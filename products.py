import streamlit as st

from auth.permissions import require_admin
from auth.security import save_validated_product_image
from components.ui import resolve_product_image
from config import PRODUCTS_ASSETS_DIR
from database.db import get_conn, now_iso
from services.order_service import log_activity
from services.pricing_service import money


def render_products(user: dict) -> None:
    admin = require_admin(user)
    st.title("Quản lý Sản phẩm, Danh mục & Khuyến mãi")

    tab_prod, tab_cat, tab_size, tab_top, tab_promo = st.tabs(
        ["Sản phẩm", "Danh mục", "Size đồ uống", "Topping", "Mã giảm giá"]
    )

    with tab_prod:
        with get_conn() as conn:
            cats = [dict(r) for r in conn.execute("SELECT id, name FROM categories WHERE active = 1 ORDER BY sort_order, id").fetchall()]
            prods = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT p.*, c.name AS category_name
                    FROM products p
                    JOIN categories c ON c.id = p.category_id
                    ORDER BY c.sort_order, p.name
                    """
                ).fetchall()
            ]

        if cats:
            with st.expander("Thêm sản phẩm mới"):
                with st.form("add_product_form", clear_on_submit=True):
                    cat_map = {c["id"]: c["name"] for c in cats}
                    c1, c2 = st.columns(2)
                    sku = c1.text_input("Mã sản phẩm (SKU)", placeholder="VD: TS05")
                    name = c2.text_input("Tên sản phẩm")
                    c3, c4, c5 = st.columns(3)
                    cat_id = c3.selectbox("Danh mục", list(cat_map.keys()), format_func=lambda cid: cat_map[cid])
                    base_price = int(c4.number_input("Giá bán cơ bản (VNĐ)", min_value=0, step=1000, value=45000))
                    cost_price = int(c5.number_input("Giá vốn (VNĐ)", min_value=0, step=1000, value=16000))
                    desc = st.text_input("Mô tả ngắn")
                    c6, c7 = st.columns(2)
                    badge = c6.selectbox("Nhãn nổi bật", ["", "Mới", "Bán chạy"])
                    active = c7.checkbox("Đang kinh doanh", value=True)
                    uploaded = st.file_uploader("Ảnh sản phẩm (PNG/JPG/WEBP, tối đa 2MB)", type=["png", "jpg", "jpeg", "webp"])

                    if st.form_submit_button("Lưu sản phẩm", type="primary"):
                        if not sku.strip() or not name.strip():
                            st.error("Mã SKU và Tên sản phẩm không được để trống.")
                        else:
                            try:
                                img_rel = ""
                                if uploaded is not None:
                                    img_rel = save_validated_product_image(uploaded.name, uploaded.getvalue(), PRODUCTS_ASSETS_DIR)
                                ts = now_iso()
                                with get_conn() as conn:
                                    cur = conn.execute(
                                        """
                                        INSERT INTO products (
                                            sku, category_id, name, description, base_price,
                                            cost_price, image_path, badge, active, created_at, updated_at
                                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                        """,
                                        (sku.strip().upper(), cat_id, name.strip(), desc.strip(), base_price, cost_price, img_rel, badge, 1 if active else 0, ts, ts),
                                    )
                                    pid = cur.lastrowid
                                    for s in conn.execute("SELECT id FROM sizes").fetchall():
                                        conn.execute("INSERT OR IGNORE INTO product_sizes (product_id, size_id, active) VALUES (?, ?, 1)", (pid, s["id"]))
                                    for t in conn.execute("SELECT id FROM toppings").fetchall():
                                        conn.execute("INSERT OR IGNORE INTO product_toppings (product_id, topping_id, active) VALUES (?, ?, 1)", (pid, t["id"]))
                                log_activity(admin, "CREATE_PRODUCT", "product", str(pid), f"Thêm món {name.strip()}")
                                st.success("Đã thêm sản phẩm mới.")
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Không thể lưu sản phẩm: {exc}")

        if prods:
            st.subheader("Chỉnh sửa sản phẩm")
            prod_map = {p["id"]: p for p in prods}
            edit_id = st.selectbox(
                "Chọn sản phẩm cần chỉnh sửa",
                list(prod_map.keys()),
                format_func=lambda pid: f"[{prod_map[pid]['sku']}] {prod_map[pid]['name']} — {money(prod_map[pid]['base_price'])}",
            )
            ep = prod_map[edit_id]
            with st.form("edit_product_form"):
                col_img, col_fields = st.columns([1, 3])
                img_file = resolve_product_image(ep["image_path"])
                if img_file:
                    col_img.image(img_file, width="stretch")
                with col_fields:
                    cat_map = {c["id"]: c["name"] for c in cats}
                    e_name = st.text_input("Tên sản phẩm", value=ep["name"])
                    ec1, ec2, ec3 = st.columns(3)
                    e_cat = ec1.selectbox(
                        "Danh mục",
                        list(cat_map.keys()),
                        index=list(cat_map.keys()).index(ep["category_id"]) if ep["category_id"] in cat_map else 0,
                        format_func=lambda cid: cat_map[cid],
                    )
                    e_price = int(ec2.number_input("Giá bán (VNĐ)", min_value=0, step=1000, value=int(ep["base_price"])))
                    e_cost = int(ec3.number_input("Giá vốn (VNĐ)", min_value=0, step=1000, value=int(ep["cost_price"])))
                    e_badge = st.selectbox("Nhãn", ["", "Mới", "Bán chạy"], index=["", "Mới", "Bán chạy"].index(ep["badge"]) if ep["badge"] in ("", "Mới", "Bán chạy") else 0)
                    e_active = st.checkbox("Đang bán (bỏ chọn để ngừng kinh doanh)", value=bool(ep["active"]))
                    e_upload = st.file_uploader("Thay ảnh mới", type=["png", "jpg", "jpeg", "webp"], key="edit_img_up")

                if st.form_submit_button("Cập nhật sản phẩm", type="primary"):
                    try:
                        img_rel = ep["image_path"]
                        if e_upload is not None:
                            img_rel = save_validated_product_image(e_upload.name, e_upload.getvalue(), PRODUCTS_ASSETS_DIR)
                        ts = now_iso()
                        with get_conn() as conn:
                            conn.execute(
                                """
                                UPDATE products
                                SET name = ?, category_id = ?, base_price = ?, cost_price = ?,
                                    image_path = ?, badge = ?, active = ?, updated_at = ?
                                WHERE id = ?
                                """,
                                (e_name.strip(), e_cat, e_price, e_cost, img_rel, e_badge, 1 if e_active else 0, ts, ep["id"]),
                            )
                        log_activity(admin, "UPDATE_PRODUCT", "product", str(ep["id"]), f"Cập nhật {e_name.strip()} giá {e_price}")
                        st.success("Đã cập nhật sản phẩm.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Lỗi cập nhật: {exc}")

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
            cat_rows = [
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
        for c in cat_rows:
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

    with tab_top:
        with get_conn() as conn:
            tops = [dict(r) for r in conn.execute("SELECT * FROM toppings ORDER BY name").fetchall()]
        with st.form("add_topping_form", clear_on_submit=True):
            tc1, tc2 = st.columns([2, 1])
            t_name = tc1.text_input("Tên topping")
            t_price = int(tc2.number_input("Giá topping (VNĐ)", min_value=0, step=1000, value=5000))
            if st.form_submit_button("Thêm topping", type="primary"):
                if not t_name.strip():
                    st.error("Tên topping không được để trống.")
                else:
                    try:
                        ts = now_iso()
                        with get_conn() as conn:
                            conn.execute(
                                "INSERT INTO toppings (name, price, active, created_at, updated_at) VALUES (?, ?, 1, ?, ?)",
                                (t_name.strip(), t_price, ts, ts),
                            )
                        log_activity(admin, "CREATE_TOPPING", "topping", "", f"Thêm topping {t_name.strip()}")
                        st.success("Đã thêm topping.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Lỗi: {exc}")

        for t in tops:
            c1, c2, c3, c4 = st.columns([3, 2, 1.5, 1.5])
            c1.write(f"**{t['name']}**")
            c2.write(money(t["price"]))
            c3.write("Còn bán" if t["active"] else "Tạm hết")
            if c4.button("Bật / Tắt", key=f"top_tog_{t['id']}"):
                with get_conn() as conn:
                    conn.execute("UPDATE toppings SET active = ?, updated_at = ? WHERE id = ?", (0 if t["active"] else 1, now_iso(), t["id"]))
                st.rerun()

    with tab_promo:
        with st.form("add_promo_form", clear_on_submit=True):
            pc1, pc2, pc3 = st.columns([2, 1.5, 1.5])
            p_code = pc1.text_input("Mã giảm giá", placeholder="VD: SUMMER15")
            p_type = pc2.selectbox("Loại", ["percent", "amount"], format_func=lambda x: "Phần trăm (%)" if x == "percent" else "Số tiền (VNĐ)")
            p_val = int(pc3.number_input("Giá trị", min_value=1, step=5, value=10))
            if st.form_submit_button("Thêm mã giảm giá", type="primary"):
                if not p_code.strip():
                    st.error("Mã giảm giá không được để trống.")
                else:
                    try:
                        ts = now_iso()
                        with get_conn() as conn:
                            conn.execute(
                                "INSERT INTO promo_codes (code, discount_type, discount_value, active, created_at, updated_at) VALUES (?, ?, ?, 1, ?, ?)",
                                (p_code.strip().upper(), p_type, p_val, ts, ts),
                            )
                        log_activity(admin, "CREATE_PROMO", "promo", p_code.strip().upper(), f"Tạo mã {p_code.strip().upper()}")
                        st.success("Đã thêm mã giảm giá.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Lỗi: {exc}")

        with get_conn() as conn:
            promos = [dict(r) for r in conn.execute("SELECT * FROM promo_codes ORDER BY id DESC").fetchall()]
        for pr in promos:
            c1, c2, c3, c4 = st.columns([2, 2, 1.5, 1.5])
            c1.write(f"**{pr['code']}**")
            c2.write(f"{pr['discount_value']}%" if pr["discount_type"] == "percent" else money(pr["discount_value"]))
            c3.write("Hoạt động" if pr["active"] else "Đã tắt")
            if c4.button("Bật / Tắt", key=f"promo_tog_{pr['id']}"):
                with get_conn() as conn:
                    conn.execute("UPDATE promo_codes SET active = ?, updated_at = ? WHERE id = ?", (0 if pr["active"] else 1, now_iso(), pr["id"]))
                st.rerun()
