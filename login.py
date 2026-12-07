import os
from pathlib import Path
import streamlit as st

from auth.permissions import get_active_user
from auth.security import hash_password, verify_password
from config import LOGO_IMG, ROLE_LABELS
from database.db import get_conn, now_iso


def has_any_admin(db_path: Path | None = None) -> bool:
    with get_conn(db_path) as conn:
        cnt = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0]
    return cnt > 0


def bootstrap_admin_from_env(db_path: Path | None = None) -> bool:
    if has_any_admin(db_path):
        return True
    username = os.environ.get("MILKTEA_ADMIN_USER", "").strip()
    password = os.environ.get("MILKTEA_ADMIN_PASSWORD", "")
    full_name = os.environ.get("MILKTEA_ADMIN_NAME", "Quản trị viên").strip()
    if not username or not password:
        try:
            username = str(st.secrets.get("MILKTEA_ADMIN_USER", "")).strip()
            password = str(st.secrets.get("MILKTEA_ADMIN_PASSWORD", ""))
            full_name = str(st.secrets.get("MILKTEA_ADMIN_NAME", full_name)).strip()
        except Exception:
            pass
    if username and len(password) >= 6:
        create_user_account(username, password, full_name, "admin", can_discount=True, db_path=db_path)
        return True
    return False


def create_user_account(
    username: str,
    password: str,
    full_name: str,
    role: str = "staff",
    can_discount: bool = False,
    db_path: Path | None = None,
) -> int:
    uname = username.strip()
    fname = full_name.strip()
    if not uname or len(uname) < 3:
        raise ValueError("Tên đăng nhập phải có ít nhất 3 ký tự.")
    if not fname:
        raise ValueError("Họ tên không được để trống.")
    if role not in ("admin", "staff"):
        raise ValueError("Vai trò không hợp lệ.")

    pw_hash = hash_password(password)
    ts = now_iso()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO users (username, password_hash, full_name, role, can_discount, active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (uname, pw_hash, fname, role, 1 if (role == "admin" or can_discount) else 0, ts, ts),
        )
        return int(cur.lastrowid)


def authenticate(username: str, password: str, db_path: Path | None = None) -> dict | None:
    with get_conn(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, username, password_hash, full_name, role, can_discount, active
            FROM users
            WHERE username = ?
            """,
            (username.strip(),),
        ).fetchone()
    if not row or not row["active"]:
        return None
    if not verify_password(password, row["password_hash"]):
        return None
    return {
        "id": row["id"],
        "username": row["username"],
        "full_name": row["full_name"],
        "role": row["role"],
        "can_discount": bool(row["can_discount"]),
    }


def verify_session_user() -> dict | None:
    session_user = st.session_state.get("user")
    if not session_user:
        return None
    fresh = get_active_user(session_user.get("id"))
    if not fresh:
        st.session_state.pop("user", None)
        return None
    fresh["can_discount"] = bool(fresh["can_discount"])
    st.session_state["user"] = fresh
    return fresh


def render_bootstrap_setup() -> None:
    _, col, _ = st.columns([1, 1.4, 1])
    with col:
        if LOGO_IMG.exists():
            st.image(str(LOGO_IMG), width=84)
        st.title("Thiết lập Quản trị viên ban đầu")
        st.info(
            "Hệ thống chưa có tài khoản Quản trị viên. Vui lòng tạo tài khoản Admin đầu tiên để bắt đầu sử dụng MilkTea POS."
        )
        with st.form("bootstrap_admin_form"):
            username = st.text_input("Tên đăng nhập Admin", placeholder="vd: admin")
            full_name = st.text_input("Họ và tên", value="Quản trị viên")
            password = st.text_input("Mật khẩu (tối thiểu 6 ký tự)", type="password")
            confirm = st.text_input("Nhập lại mật khẩu", type="password")
            submitted = st.form_submit_button("Tạo tài khoản Quản trị viên", type="primary", use_container_width=True)
            if submitted:
                if password != confirm:
                    st.error("Mật khẩu xác nhận không khớp.")
                else:
                    try:
                        create_user_account(username, password, full_name, role="admin", can_discount=True)
                        st.success("Đã tạo tài khoản Quản trị viên. Vui lòng đăng nhập.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))


def render_login() -> None:
    if not bootstrap_admin_from_env():
        render_bootstrap_setup()
        return

    _, col, _ = st.columns([1, 1.3, 1])
    with col:
        if LOGO_IMG.exists():
            st.image(str(LOGO_IMG), width=84)
        st.title("MilkTea POS")
        st.caption("Đăng nhập để bắt đầu ca làm việc")
        with st.form("login_form"):
            username = st.text_input("Tên đăng nhập")
            password = st.text_input("Mật khẩu", type="password")
            submitted = st.form_submit_button("Đăng nhập", type="primary", use_container_width=True)
            if submitted:
                user = authenticate(username, password)
                if user:
                    st.session_state["user"] = user
                    st.rerun()
                else:
                    st.error("Sai tên đăng nhập, mật khẩu hoặc tài khoản đã bị khóa.")


def render_user_badge(user: dict) -> None:
    role_text = ROLE_LABELS.get(user["role"], user["role"])
    st.sidebar.markdown(
        f"<div class='user-badge'><strong>{user['full_name']}</strong><br>"
        f"<span>{role_text} · @{user['username']}</span></div>",
        unsafe_allow_html=True,
    )
    if st.sidebar.button("Đăng xuất", use_container_width=True):
        st.session_state.pop("user", None)
        st.session_state.pop("cart", None)
        st.session_state.pop("pos_idempotency_key", None)
        st.rerun()
