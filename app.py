import sys
from pathlib import Path
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from auth.login import render_login, verify_session_user
from auth.permissions import PAGE_LABELS, TOPBAR_PAGES, PermissionErrorDenied, allowed_pages, can_access
from components.styles import inject_custom_css
from config import APP_SUBTITLE, APP_TITLE, LOGO_IMG, ROLE_LABELS
from database.db import init_db
from database.seed import seed_data
from modules.dashboard import render_dashboard
from modules.employees import render_employees
from modules.inventory import get_low_stock_alerts, render_inventory
from modules.orders import render_orders
from modules.pos import render_pos
from modules.products import render_products

PAGE_HANDLERS = {
    "pos": render_pos,
    "orders": render_orders,
    "revenue": render_dashboard,
    "products": render_products,
    "inventory": render_inventory,
    "employees": render_employees,
}


def _render_sidebar(user: dict, pages: list[str], current_page: str) -> None:
    with st.sidebar:
        if LOGO_IMG.exists():
            _, c_logo, _ = st.columns([1, 1.5, 1])
            c_logo.image(str(LOGO_IMG), width=64)
        st.markdown(
            f"<div style='text-align:center;margin-bottom:18px'>"
            f"<div style='font-family:Georgia,serif;font-size:22px;font-weight:700;color:#E6C98C'>{APP_TITLE}</div>"
            f"<div style='font-size:10px;letter-spacing:2px;color:#94A3B8'>{APP_SUBTITLE}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )

        for p in pages:
            is_active = p == current_page
            if st.button(
                PAGE_LABELS[p],
                key=f"sb_nav_{p}",
                type="primary" if is_active else "secondary",
                use_container_width=True,
            ):
                st.session_state["active_page"] = p
                st.rerun()

        st.markdown("<div style='height:48px'></div>", unsafe_allow_html=True)
        st.divider()
        if st.button("Đăng xuất", key="sb_logout", use_container_width=True):
            st.session_state.pop("user", None)
            st.session_state.pop("cart", None)
            st.session_state.pop("pos_idempotency_key", None)
            st.session_state.pop("active_page", None)
            st.rerun()


def _render_topbar(user: dict, pages: list[str], current_page: str) -> None:
    tb_left, tb_center, tb_right = st.columns([2.4, 1.4, 1.8])

    with tb_left:
        visible_top = [p for p in TOPBAR_PAGES if p in pages]
        if visible_top:
            cols = st.columns(len(visible_top))
            for idx, p in enumerate(visible_top):
                is_active = p == current_page
                if cols[idx].button(
                    PAGE_LABELS[p],
                    key=f"top_nav_{p}",
                    type="primary" if is_active else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["active_page"] = p
                    st.rerun()

    with tb_center:
        st.markdown(
            f"<div class='topbar-brand'>"
            f"<div class='topbar-brand-title'>{APP_TITLE}</div>"
            f"<div class='topbar-brand-sub'>{APP_SUBTITLE}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )

    with tb_right:
        c_bell, c_user = st.columns([0.8, 2.2])
        low_stock = get_low_stock_alerts()
        bell_label = f"Thông báo ({len(low_stock)})" if low_stock else "Thông báo"
        with c_bell.popover(bell_label, use_container_width=True):
            if low_stock:
                st.warning(f"{len(low_stock)} nguyên liệu sắp hết:")
                for item in low_stock:
                    st.write(f"- **{item['name']}**: còn {item['quantity']:g} {item['unit']}")
            else:
                st.success("Kho nguyên liệu ổn định.")

        initials = "".join(w[0].upper() for w in user["full_name"].split()[:2]) or "NV"
        role_text = ROLE_LABELS.get(user["role"], user["role"])
        c_user.markdown(
            f"<div class='avatar-chip'>"
            f"<div class='avatar-circle'>{initials}</div>"
            f"<div class='avatar-meta'>"
            f"<div class='avatar-name'>{user['full_name']}</div>"
            f"<div class='avatar-role'>{role_text}</div>"
            f"</div></div>",
            unsafe_allow_html=True,
        )


def main() -> None:
    st.set_page_config(
        page_title=f"{APP_TITLE} — {APP_SUBTITLE}",
        page_icon=str(LOGO_IMG) if LOGO_IMG.exists() else None,
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_custom_css()
    init_db()
    seed_data()

    user = verify_session_user()
    if not user:
        render_login()
        return

    pages = allowed_pages(user["role"])
    if st.session_state.get("active_page") not in pages:
        st.session_state["active_page"] = pages[0]
    current_page = st.session_state["active_page"]

    _render_sidebar(user, pages, current_page)
    _render_topbar(user, pages, current_page)
    st.markdown("<hr style='margin:6px 0 14px 0;border:none;border-top:1px solid #E5E7EB'>", unsafe_allow_html=True)

    if not can_access(user["role"], current_page):
        st.error("Bạn không có quyền truy cập chức năng này.")
        return

    try:
        PAGE_HANDLERS[current_page](user)
    except PermissionErrorDenied as exc:
        st.error(str(exc))
    except Exception:
        st.error("Đã xảy ra lỗi hệ thống. Vui lòng thử lại hoặc liên hệ Quản trị viên.")


if __name__ == "__main__":
    main()
