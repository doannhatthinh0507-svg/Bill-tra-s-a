import streamlit as st

from auth.login import create_user_account
from auth.permissions import require_admin
from auth.security import hash_password
from config import ROLE_LABELS
from database.db import get_conn, now_iso
from services.order_service import log_activity


def render_employees(user: dict) -> None:
    admin = require_admin(user)
    st.title("Quản lý Nhân viên & Nhật ký hoạt động")

    tab_emp, tab_logs = st.tabs(["Tài khoản nhân viên", "Nhật ký hoạt động"])

    with tab_emp:
        with st.expander("Tạo tài khoản nhân viên mới"):
            with st.form("create_emp_form", clear_on_submit=True):
                c1, c2 = st.columns(2)
                uname = c1.text_input("Tên đăng nhập")
                fname = c2.text_input("Họ và tên")
                c3, c4, c5 = st.columns([1.5, 1.5, 1])
                role = c3.selectbox("Vai trò", ["staff", "admin"], format_func=lambda r: ROLE_LABELS[r])
                pw = c4.text_input("Mật khẩu ban đầu (>= 6 ký tự)", type="password")
                can_disc = c5.checkbox("Quyền giảm giá", value=False)
                if st.form_submit_button("Tạo tài khoản", type="primary"):
                    try:
                        uid = create_user_account(uname, pw, fname, role=role, can_discount=can_disc)
                        log_activity(admin, "CREATE_USER", "user", str(uid), f"Tạo tài khoản {uname} ({role})")
                        st.success("Đã tạo tài khoản thành công.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

        with get_conn() as conn:
            users = [
                dict(r)
                for r in conn.execute(
                    "SELECT id, username, full_name, role, can_discount, active, created_at FROM users ORDER BY id ASC"
                ).fetchall()
            ]

        for u in users:
            with st.container(border=True):
                c1, c2, c3, c4, c5 = st.columns([2.4, 1.5, 1.2, 1.3, 1.6])
                c1.markdown(f"**{u['full_name']}** (`@{u['username']}`)<br><span style='font-size:12px;color:#5F6368'>Tạo lúc: {u['created_at'][:10]}</span>", unsafe_allow_html=True)
                c2.write(ROLE_LABELS.get(u["role"], u["role"]))
                c3.write("Hoạt động" if u["active"] else "Đã khóa")
                if u["role"] == "staff":
                    if c4.button("Tắt/Bật giảm giá", key=f"disc_{u['id']}"):
                        with get_conn() as conn:
                            conn.execute(
                                "UPDATE users SET can_discount = ?, updated_at = ? WHERE id = ?",
                                (0 if u["can_discount"] else 1, now_iso(), u["id"]),
                            )
                        log_activity(admin, "TOGGLE_DISCOUNT_PERM", "user", str(u["id"]), f"User {u['username']}")
                        st.rerun()
                else:
                    c4.caption("Toàn quyền")

                is_self = u["id"] == admin["id"]
                if c5.button("Khóa / Mở khóa", key=f"lock_{u['id']}", disabled=is_self):
                    new_state = 0 if u["active"] else 1
                    with get_conn() as conn:
                        conn.execute("UPDATE users SET active = ?, updated_at = ? WHERE id = ?", (new_state, now_iso(), u["id"]))
                    log_activity(admin, "TOGGLE_USER_ACTIVE", "user", str(u["id"]), f"{u['username']} -> active={new_state}")
                    st.rerun()

                with st.expander("Đổi mật khẩu"):
                    with st.form(f"pw_form_{u['id']}", clear_on_submit=True):
                        new_pw = st.text_input("Mật khẩu mới (>= 6 ký tự)", type="password", key=f"npw_{u['id']}")
                        if st.form_submit_button("Cập nhật mật khẩu"):
                            try:
                                new_hash = hash_password(new_pw)
                                with get_conn() as conn:
                                    conn.execute("UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?", (new_hash, now_iso(), u["id"]))
                                log_activity(admin, "RESET_PASSWORD", "user", str(u["id"]), f"Đổi mật khẩu cho {u['username']}")
                                st.success("Đã đổi mật khẩu.")
                            except Exception as exc:
                                st.error(str(exc))

    with tab_logs:
        with get_conn() as conn:
            logs = [
                dict(r)
                for r in conn.execute(
                    "SELECT created_at, username, action, entity_type, detail FROM activity_logs ORDER BY id DESC LIMIT 200"
                ).fetchall()
            ]
        if logs:
            st.dataframe(
                [
                    {
                        "Thời gian": l["created_at"][:19].replace("T", " "),
                        "Tài khoản": l["username"],
                        "Hành động": l["action"],
                        "Đối tượng": l["entity_type"],
                        "Chi tiết": l["detail"],
                    }
                    for l in logs
                ],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("Chưa có nhật ký hoạt động.")
