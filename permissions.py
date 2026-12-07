from pathlib import Path
from database.db import get_conn

PAGE_PERMISSIONS = {
    "pos": {"admin", "staff"},
    "orders": {"admin", "staff"},
    "revenue": {"admin"},
    "products": {"admin"},
    "inventory": {"admin", "staff"},
    "employees": {"admin"},
}

PAGE_LABELS = {
    "pos": "Bán hàng",
    "orders": "Hóa đơn",
    "revenue": "Doanh thu",
    "products": "Sản phẩm",
    "inventory": "Tồn kho",
    "employees": "Nhân viên",
}

TOPBAR_PAGES = ["pos", "orders", "revenue", "products"]


class PermissionErrorDenied(PermissionError):
    """Raised when a user lacks backend permission for an action."""


def get_active_user(user_id: int | None, db_path: Path | None = None) -> dict | None:
    if not user_id:
        return None
    with get_conn(db_path) as conn:
        row = conn.execute(
            "SELECT id, username, full_name, role, can_discount, active FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    if not row or not row["active"]:
        return None
    return dict(row)


def require_authenticated(user: dict | None, db_path: Path | None = None) -> dict:
    if not user:
        raise PermissionErrorDenied("Phiên đăng nhập không hợp lệ.")
    fresh = get_active_user(user.get("id"), db_path=db_path)
    if not fresh:
        raise PermissionErrorDenied("Tài khoản đã bị khóa hoặc không tồn tại.")
    return fresh


def require_admin(user: dict | None, db_path: Path | None = None) -> dict:
    fresh = require_authenticated(user, db_path=db_path)
    if fresh["role"] != "admin":
        raise PermissionErrorDenied("Chỉ Quản trị viên mới có quyền thực hiện thao tác này.")
    return fresh


def can_access(role: str, page: str) -> bool:
    return role in PAGE_PERMISSIONS.get(page, set())


def allowed_pages(role: str) -> list[str]:
    return [page for page, roles in PAGE_PERMISSIONS.items() if role in roles]
