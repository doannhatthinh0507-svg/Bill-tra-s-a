from datetime import datetime
import math
import secrets
from zoneinfo import ZoneInfo
import streamlit as st

from auth.permissions import require_authenticated
from components.ui import resolve_product_image
from config import BANNER_IMG, ICE_LEVELS, ORDER_TYPES, PAYMENT_METHODS, SUGAR_LEVELS, TIMEZONE
from database.db import get_conn
from services.order_service import create_order, lookup_promo_discount
from services.pricing_service import (
    calc_bill_totals,
    calc_discount_amount,
    calc_item_unit_price,
    calc_line_total,
    money,
)
from services.receipt_service import generate_receipt_pdf


def _load_pos_catalog():
    with get_conn() as conn:
        categories = [
            dict(r)
            for r in conn.execute(
                "SELECT id, name FROM categories WHERE active = 1 ORDER BY sort_order ASC, id ASC"
            ).fetchall()
        ]
        products = [
            dict(r)
            for r in conn.execute(
                """
                SELECT p.*, c.name AS category_name
                FROM products p
                JOIN categories c ON c.id = p.category_id
                ORDER BY p.active DESC, c.sort_order ASC, p.id ASC
                """
            ).fetchall()
        ]
        sizes = [
            dict(r)
            for r in conn.execute(
                "SELECT id, code, name, extra_price FROM sizes WHERE active = 1 ORDER BY sort_order ASC"
            ).fetchall()
        ]
        toppings = [
            dict(r)
            for r in conn.execute(
                "SELECT id, name, price FROM toppings WHERE active = 1 ORDER BY name ASC"
            ).fetchall()
        ]
    return categories, products, sizes, toppings


@st.dialog("Tùy chỉnh đồ uống")
def _customize_product_dialog(product: dict, sizes: list[dict], toppings: list[dict]) -> None:
    col_img, col_info = st.columns([1, 2])
    img_path = resolve_product_image(product["image_path"])
    if img_path:
        col_img.image(img_path, width="stretch")
    col_info.markdown(f"### {product['name']}")
    if product.get("description"):
        col_info.caption(product["description"])
    col_info.markdown(f"Giá cơ bản: **{money(product['base_price'])}**")

    size_map = {s["code"]: s for s in sizes}
    size_code = st.radio(
        "Chọn Size",
        list(size_map.keys()),
        index=1 if "M" in size_map else 0,
        horizontal=True,
        format_func=lambda c: f"{size_map[c]['name']} (+{money(size_map[c]['extra_price'])})"
        if size_map[c]["extra_price"] > 0
        else size_map[c]["name"],
    )

    c_sugar, c_ice = st.columns(2)
    sugar_level = c_sugar.selectbox("Mức đường", SUGAR_LEVELS, index=3)
    ice_level = c_ice.selectbox("Mức đá", ICE_LEVELS, index=1)

    top_map = {t["id"]: t for t in toppings}
    selected_top_ids = st.multiselect(
        "Chọn Topping",
        list(top_map.keys()),
        format_func=lambda tid: f"{top_map[tid]['name']} (+{money(top_map[tid]['price'])})",
    )

    c_qty, c_note = st.columns([1, 2])
    qty = int(c_qty.number_input("Số lượng", min_value=1, max_value=99, value=1, step=1))
    item_note = c_note.text_input("Ghi chú món", placeholder="VD: Trân châu để riêng...")

    size_extra = size_map[size_code]["extra_price"]
    top_prices = [top_map[tid]["price"] for tid in selected_top_ids]
    unit_price = calc_item_unit_price(product["base_price"], size_extra, top_prices)
    line_total = calc_line_total(unit_price, qty)

    st.info(f"Đơn giá: **{money(unit_price)}** | Thành tiền: **{money(line_total)}**")

    if st.button("Thêm vào hóa đơn", type="primary", use_container_width=True):
        sorted_top_ids = sorted(selected_top_ids)
        top_names = [top_map[tid]["name"] for tid in sorted_top_ids]
        cart = st.session_state.setdefault("cart", [])

        for it in cart:
            if (
                it["product_id"] == product["id"]
                and it["size_code"] == size_code
                and it["sugar_level"] == sugar_level
                and it["ice_level"] == ice_level
                and it["topping_ids"] == sorted_top_ids
                and it["note"] == item_note.strip()
            ):
                it["qty"] += qty
                it["line_total"] = calc_line_total(it["unit_price"], it["qty"])
                break
        else:
            cart.append({
                "product_id": product["id"],
                "product_name": product["name"],
                "image_path": product["image_path"],
                "size_code": size_code,
                "sugar_level": sugar_level,
                "ice_level": ice_level,
                "topping_ids": sorted_top_ids,
                "topping_names": top_names,
                "unit_price": unit_price,
                "qty": qty,
                "line_total": line_total,
                "note": item_note.strip(),
            })
        st.rerun()


def render_pos(user: dict) -> None:
    fresh_user = require_authenticated(user)

    if "cart" not in st.session_state:
        st.session_state["cart"] = []
    if "favorites" not in st.session_state:
        st.session_state["favorites"] = set()
    if "pos_idempotency_key" not in st.session_state:
        st.session_state["pos_idempotency_key"] = secrets.token_hex(12)
    if "pos_order_type" not in st.session_state:
        st.session_state["pos_order_type"] = "dine_in"
    if "pos_pay_method" not in st.session_state:
        st.session_state["pos_pay_method"] = "cash"

    categories, products, sizes, toppings = _load_pos_catalog()
    cart = st.session_state["cart"]
    favs = st.session_state["favorites"]

    col_left, col_right = st.columns([3.3, 1.9], gap="large")

    # Left: Banner + Categories + 4-column Product Grid
    with col_left:
        if BANNER_IMG.exists():
            st.image(str(BANNER_IMG), width="stretch")

        cat_options = ["Tất cả"] + [c["name"] for c in categories]
        c_cat, c_search = st.columns([2.6, 1.2])
        selected_cat = c_cat.segmented_control(
            "Danh mục",
            cat_options,
            default="Tất cả",
            label_visibility="collapsed",
        )
        if not selected_cat:
            selected_cat = "Tất cả"
        search_q = c_search.text_input(
            "Tìm món",
            placeholder="Tìm tên món / mã...",
            label_visibility="collapsed",
        )

        filtered = [
            p for p in products
            if (selected_cat == "Tất cả" or p["category_name"] == selected_cat)
            and (
                not search_q.strip()
                or search_q.strip().lower() in p["name"].lower()
                or search_q.strip().lower() in p["sku"].lower()
            )
        ]

        page_size = 8
        total_pages = max(1, math.ceil(len(filtered) / page_size))
        cur_page = st.session_state.get("pos_page", 1)
        if cur_page > total_pages:
            cur_page = 1
        start_idx = (cur_page - 1) * page_size
        page_items = filtered[start_idx : start_idx + page_size]

        if not page_items:
            st.info("Không tìm thấy sản phẩm phù hợp.")
        else:
            cols_per_row = 4
            for row_start in range(0, len(page_items), cols_per_row):
                row_cols = st.columns(cols_per_row, gap="small")
                for idx, prod in enumerate(page_items[row_start : row_start + cols_per_row]):
                    with row_cols[idx]:
                        with st.container(border=True):
                            img_path = resolve_product_image(prod["image_path"])
                            if img_path:
                                st.image(img_path, width="stretch")

                            is_fav = prod["id"] in favs
                            b_txt = (
                                "<span class='badge-pill badge-active'>Còn bán</span>"
                                if prod["active"]
                                else "<span class='badge-pill badge-inactive'>Tạm hết</span>"
                            )
                            tag = (
                                f"<span class='badge-pill badge-highlight'>{prod['badge']}</span>"
                                if prod.get("badge")
                                else ""
                            )
                            st.markdown(
                                f"{b_txt}{tag}"
                                f"<div class='pos-title'>{prod['name']}</div>",
                                unsafe_allow_html=True,
                            )
                            p_col, btn_col, fav_col = st.columns([2.2, 1.2, 1])
                            p_col.markdown(f"<div class='pos-price'>{money(prod['base_price'])}</div>", unsafe_allow_html=True)
                            if btn_col.button("+", key=f"add_btn_{prod['id']}", type="primary", disabled=not prod["active"], help="Chọn món & tùy chỉnh"):
                                _customize_product_dialog(prod, sizes, toppings)
                            if fav_col.button("♥" if is_fav else "♡", key=f"fav_{prod['id']}", help="Yêu thích"):
                                if is_fav:
                                    favs.discard(prod["id"])
                                else:
                                    favs.add(prod["id"])
                                st.rerun()

            if total_pages > 1:
                p_prev, p_info, p_next = st.columns([1, 2, 1])
                if p_prev.button("Trang trước", disabled=cur_page <= 1, use_container_width=True):
                    st.session_state["pos_page"] = cur_page - 1
                    st.rerun()
                p_info.markdown(f"<div style='text-align:center;padding-top:6px'>Trang {cur_page}/{total_pages}</div>", unsafe_allow_html=True)
                if p_next.button("Trang sau", disabled=cur_page >= total_pages, use_container_width=True):
                    st.session_state["pos_page"] = cur_page + 1
                    st.rerun()

    # Right: Hóa đơn & Thanh toán
    with col_right:
        with st.container(border=True):
            now_str = datetime.now(ZoneInfo(TIMEZONE)).strftime("%d/%m/%Y - %H:%M")
            h1, h2 = st.columns([1.4, 1])
            h1.markdown("### Hóa đơn mới")
            h2.markdown(f"<div style='text-align:right;color:#64748B;font-size:12px;padding-top:8px'>{now_str}</div>", unsafe_allow_html=True)

            ot_cols = st.columns(3)
            for idx, (ot_key, ot_label) in enumerate(ORDER_TYPES.items()):
                is_sel = st.session_state["pos_order_type"] == ot_key
                if ot_cols[idx].button(
                    ot_label,
                    key=f"ot_{ot_key}",
                    type="primary" if is_sel else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["pos_order_type"] = ot_key
                    st.rerun()

            st.divider()

            if not cart:
                st.caption("Chưa có món trong hóa đơn. Nhấn nút + trên sản phẩm để thêm.")
            else:
                for idx, it in enumerate(cart):
                    c_thumb, c_desc, c_act = st.columns([0.9, 2.8, 1.8])
                    thumb = resolve_product_image(it.get("image_path"))
                    if thumb:
                        c_thumb.image(thumb, width="stretch")

                    top_str = f" · {', '.join(it['topping_names'])}" if it["topping_names"] else ""
                    c_desc.markdown(
                        f"**{it['product_name']}**<br>"
                        f"<span style='font-size:11px;color:#64748B'>"
                        f"Size {it['size_code']} · {it['sugar_level']} đường · {it['ice_level']}{top_str}</span>",
                        unsafe_allow_html=True,
                    )
                    b_m, b_q, b_p, b_x = c_act.columns([1, 0.8, 1, 1])
                    if b_m.button("-", key=f"cm_{idx}"):
                        it["qty"] -= 1
                        if it["qty"] <= 0:
                            cart.pop(idx)
                        else:
                            it["line_total"] = calc_line_total(it["unit_price"], it["qty"])
                        st.rerun()
                    b_q.markdown(f"<div style='text-align:center;padding-top:6px;font-weight:600'>{it['qty']}</div>", unsafe_allow_html=True)
                    if b_p.button("+", key=f"cp_{idx}"):
                        it["qty"] += 1
                        it["line_total"] = calc_line_total(it["unit_price"], it["qty"])
                        st.rerun()
                    if b_x.button("×", key=f"cx_{idx}"):
                        cart.pop(idx)
                        st.rerun()

                    c_act.markdown(f"<div style='text-align:right;font-weight:700;font-size:13px'>{money(it['line_total'])}</div>", unsafe_allow_html=True)

            st.divider()
            subtotal = sum(it["line_total"] for it in cart)

            promo_col1, promo_col2 = st.columns([2, 1])
            promo_code = promo_col1.text_input("Mã giảm giá", placeholder="VD: ATELIER10, GIAM20K", label_visibility="collapsed")
            discount_amount = 0
            applied_promo = ""
            if promo_code.strip() and subtotal > 0:
                try:
                    discount_amount, applied_promo = lookup_promo_discount(promo_code, subtotal)
                    promo_col2.success(f"-{money(discount_amount)}")
                except ValueError as err:
                    promo_col2.error("Không hợp lệ")
            else:
                can_disc = fresh_user["role"] == "admin" or bool(fresh_user.get("can_discount"))
                if can_disc and subtotal > 0:
                    manual_disc = int(promo_col2.number_input("Giảm (đ)", min_value=0, step=1000, value=0, label_visibility="collapsed"))
                    try:
                        discount_amount = calc_discount_amount(subtotal, "amount", manual_disc)
                    except ValueError:
                        discount_amount = 0

            st.markdown(
                f"<div style='display:flex;justify-content:space-between;font-size:14px'><span>Tạm tính</span><strong>{money(subtotal)}</strong></div>"
                f"<div style='display:flex;justify-content:space-between;font-size:14px;margin-top:4px'><span>Giảm giá</span><span>- {money(discount_amount)}</span></div>",
                unsafe_allow_html=True,
            )

            pm_cols = st.columns(3)
            for idx, (pm_key, pm_label) in enumerate(PAYMENT_METHODS.items()):
                is_sel = st.session_state["pos_pay_method"] == pm_key
                if pm_cols[idx].button(
                    pm_label,
                    key=f"pm_{pm_key}",
                    type="primary" if is_sel else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["pos_pay_method"] = pm_key
                    st.rerun()

            method = st.session_state["pos_pay_method"]
            prelim = calc_bill_totals([it["line_total"] for it in cart], discount_amount=discount_amount, payment_method=method)

            cash_tendered = 0
            if method == "cash" and prelim["total"] > 0:
                cash_tendered = int(
                    st.number_input("Khách đưa (đ)", min_value=0, step=5000, value=prelim["total"])
                )

            totals = calc_bill_totals(
                [it["line_total"] for it in cart],
                discount_amount=discount_amount,
                amount_tendered=cash_tendered,
                payment_method=method,
            )

            st.markdown(
                f"<div style='display:flex;justify-content:space-between;align-items:center;margin:10px 0'>"
                f"<span style='font-size:16px;font-weight:700'>Tổng thanh toán</span>"
                f"<span style='font-size:22px;font-weight:700;color:#B47B2B'>{money(totals['total'])}</span></div>",
                unsafe_allow_html=True,
            )

            if method == "cash" and totals["total"] > 0:
                if totals["shortfall"] > 0:
                    st.error(f"Còn thiếu: {money(totals['shortfall'])}")
                else:
                    st.caption(f"Tiền thừa trả khách: **{money(totals['change_amount'])}**")

            can_submit = bool(cart) and (method != "cash" or totals["shortfall"] == 0)
            if st.button(
                f"Thanh toán   {money(totals['total'])}  →",
                type="primary",
                disabled=not can_submit,
                use_container_width=True,
            ):
                try:
                    detail = create_order(
                        user=fresh_user,
                        cart=cart,
                        payment_method=method,
                        amount_tendered=cash_tendered,
                        discount_amount=discount_amount,
                        promo_code=applied_promo,
                        order_type=st.session_state["pos_order_type"],
                        idempotency_key=st.session_state["pos_idempotency_key"],
                    )
                    pdf_path = generate_receipt_pdf(detail["order"], detail["items"], detail["payment"])
                    st.session_state["last_completed_order"] = {
                        "order_code": detail["order"]["order_code"],
                        "pdf_bytes": pdf_path.read_bytes(),
                        "pdf_name": pdf_path.name,
                    }
                    st.session_state["cart"] = []
                    st.session_state["pos_idempotency_key"] = secrets.token_hex(12)
                    st.rerun()
                except Exception as exc:
                    st.error(f"Lỗi thanh toán: {exc}")

            if "last_completed_order" in st.session_state:
                last = st.session_state["last_completed_order"]
                st.success(f"Đã thanh toán đơn #{last['order_code']}")
                st.download_button(
                    f"In / Tải hóa đơn PDF ({last['pdf_name']})",
                    data=last["pdf_bytes"],
                    file_name=last["pdf_name"],
                    mime="application/pdf",
                    use_container_width=True,
                )
