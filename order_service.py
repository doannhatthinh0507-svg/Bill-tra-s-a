from pathlib import Path
import secrets
from datetime import datetime
from zoneinfo import ZoneInfo

from auth.permissions import PermissionErrorDenied, require_admin, require_authenticated
from config import ORDER_TYPES, PAYMENT_METHODS, TIMEZONE
from database.db import get_conn, logger, now_iso
from services.pricing_service import calc_bill_totals, calc_discount_amount, calc_item_unit_price, calc_line_total


def log_activity(
    user: dict | None,
    action: str,
    entity_type: str = "",
    entity_id: str = "",
    detail: str = "",
    db_path: Path | None = None,
) -> None:
    ts = now_iso()
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO activity_logs (user_id, username, action, entity_type, entity_id, detail, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user.get("id") if user else None,
                user.get("username", "") if user else "",
                action,
                entity_type,
                str(entity_id),
                detail,
                ts,
            ),
        )


def _generate_order_code() -> str:
    stamp = datetime.now(ZoneInfo(TIMEZONE)).strftime("%y%m%d%H%M%S")
    return f"HD{stamp}{secrets.token_hex(1).upper()}"


def lookup_promo_discount(code: str, subtotal: int, db_path: Path | None = None) -> tuple[int, str]:
    clean = code.strip().upper()
    if not clean:
        return 0, ""
    with get_conn(db_path) as conn:
        row = conn.execute(
            "SELECT code, discount_type, discount_value, active FROM promo_codes WHERE code = ?",
            (clean,),
        ).fetchone()
    if not row or not row["active"]:
        raise ValueError(f"Mã giảm giá '{clean}' không tồn tại hoặc đã hết hạn.")
    amt = calc_discount_amount(subtotal, row["discount_type"], row["discount_value"])
    return amt, row["code"]


def create_order(
    user: dict,
    cart: list[dict],
    payment_method: str,
    amount_tendered: int = 0,
    discount_amount: int = 0,
    promo_code: str = "",
    order_type: str = "dine_in",
    surcharge_amount: int = 0,
    note: str = "",
    idempotency_key: str | None = None,
    db_path: Path | None = None,
) -> dict:
    fresh_user = require_authenticated(user, db_path=db_path)
    if not cart:
        raise ValueError("Giỏ hàng đang trống.")
    if payment_method not in PAYMENT_METHODS:
        raise ValueError("Phương thức thanh toán không hợp lệ.")
    if order_type not in ORDER_TYPES:
        raise ValueError("Loại đơn hàng không hợp lệ.")

    idem = idempotency_key or secrets.token_hex(12)
    ts = now_iso()

    with get_conn(db_path) as conn:
        existing = conn.execute("SELECT id FROM orders WHERE idempotency_key = ?", (idem,)).fetchone()
        if existing:
            return get_order_detail(existing["id"], fresh_user, db_path=db_path)

        computed_items: list[dict] = []
        for raw in cart:
            prod = conn.execute(
                "SELECT id, name, base_price, cost_price, active FROM products WHERE id = ?",
                (raw["product_id"],),
            ).fetchone()
            if not prod or not prod["active"]:
                raise ValueError(f"Sản phẩm '{raw.get('product_name', '')}' hiện không còn kinh doanh.")

            size_row = conn.execute(
                "SELECT id, code, extra_price, active FROM sizes WHERE code = ?",
                (raw["size_code"],),
            ).fetchone()
            if not size_row or not size_row["active"]:
                raise ValueError(f"Size '{raw['size_code']}' không hợp lệ.")

            override = conn.execute(
                "SELECT extra_price_override, active FROM product_sizes WHERE product_id = ? AND size_id = ?",
                (prod["id"], size_row["id"]),
            ).fetchone()
            if override and not override["active"]:
                raise ValueError(f"Size '{size_row['code']}' không áp dụng cho {prod['name']}.")
            size_extra = (
                override["extra_price_override"]
                if override and override["extra_price_override"] is not None
                else size_row["extra_price"]
            )

            top_ids = raw.get("topping_ids", [])
            top_snapshots = []
            if top_ids:
                placeholders = ",".join("?" for _ in top_ids)
                top_rows = conn.execute(
                    f"SELECT id, name, price, active FROM toppings WHERE id IN ({placeholders})",
                    top_ids,
                ).fetchall()
                if len(top_rows) != len(set(top_ids)):
                    raise ValueError("Có topping không tồn tại.")
                for tr in top_rows:
                    if not tr["active"]:
                        raise ValueError(f"Topping '{tr['name']}' hiện tạm hết.")
                    top_snapshots.append({
                        "topping_id": tr["id"],
                        "topping_name_snapshot": tr["name"],
                        "topping_price_snapshot": int(tr["price"]),
                    })

            top_total = sum(t["topping_price_snapshot"] for t in top_snapshots)
            unit_price = calc_item_unit_price(prod["base_price"], size_extra, [t["topping_price_snapshot"] for t in top_snapshots])
            qty = int(raw["qty"])
            line_total = calc_line_total(unit_price, qty)

            computed_items.append({
                "product_id": prod["id"],
                "product_name_snapshot": prod["name"],
                "size_code": size_row["code"],
                "sugar_level": raw.get("sugar_level", "100%"),
                "ice_level": raw.get("ice_level", "Bình thường"),
                "base_price_snapshot": int(prod["base_price"]),
                "cost_price_snapshot": int(prod["cost_price"]),
                "size_extra_snapshot": int(size_extra),
                "topping_total_snapshot": top_total,
                "unit_price": unit_price,
                "qty": qty,
                "line_total": line_total,
                "note": str(raw.get("note", "")).strip(),
                "toppings": top_snapshots,
            })

        subtotal = sum(it["line_total"] for it in computed_items)
        final_promo = ""
        final_discount = int(discount_amount or 0)
        if promo_code.strip():
            final_discount, final_promo = lookup_promo_discount(promo_code, subtotal, db_path=db_path)
        elif final_discount > 0 and fresh_user["role"] != "admin" and not fresh_user["can_discount"]:
            raise PermissionErrorDenied("Bạn chưa được cấp quyền áp dụng giảm giá thủ công.")

        totals = calc_bill_totals(
            [it["line_total"] for it in computed_items],
            discount_amount=final_discount,
            surcharge_amount=surcharge_amount,
            amount_tendered=amount_tendered,
            payment_method=payment_method,
        )
        if payment_method == "cash" and totals["shortfall"] > 0:
            raise ValueError("Số tiền khách đưa nhỏ hơn tổng tiền cần thanh toán.")

        order_code = _generate_order_code()
        cur = conn.execute(
            """
            INSERT INTO orders (
                order_code, idempotency_key, user_id, cashier_name_snapshot, order_type,
                subtotal, discount_amount, promo_code, surcharge_amount, total, status, note, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'paid', ?, ?, ?)
            """,
            (
                order_code,
                idem,
                fresh_user["id"],
                fresh_user["full_name"],
                order_type,
                totals["subtotal"],
                totals["discount_amount"],
                final_promo,
                totals["surcharge_amount"],
                totals["total"],
                note.strip(),
                ts,
                ts,
            ),
        )
        order_id = cur.lastrowid

        for it in computed_items:
            icur = conn.execute(
                """
                INSERT INTO order_items (
                    order_id, product_id, product_name_snapshot, size_code,
                    sugar_level, ice_level, base_price_snapshot, cost_price_snapshot,
                    size_extra_snapshot, topping_total_snapshot, unit_price, qty,
                    line_total, note, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    it["product_id"],
                    it["product_name_snapshot"],
                    it["size_code"],
                    it["sugar_level"],
                    it["ice_level"],
                    it["base_price_snapshot"],
                    it["cost_price_snapshot"],
                    it["size_extra_snapshot"],
                    it["topping_total_snapshot"],
                    it["unit_price"],
                    it["qty"],
                    it["line_total"],
                    it["note"],
                    ts,
                    ts,
                ),
            )
            order_item_id = icur.lastrowid
            for tp in it["toppings"]:
                conn.execute(
                    """
                    INSERT INTO order_item_toppings (
                        order_item_id, topping_id, topping_name_snapshot, topping_price_snapshot
                    ) VALUES (?, ?, ?, ?)
                    """,
                    (
                        order_item_id,
                        tp["topping_id"],
                        tp["topping_name_snapshot"],
                        tp["topping_price_snapshot"],
                    ),
                )

        conn.execute(
            """
            INSERT INTO payments (
                order_id, method, amount_due, amount_tendered, change_amount, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'completed', ?, ?)
            """,
            (
                order_id,
                payment_method,
                totals["total"],
                totals["amount_tendered"],
                totals["change_amount"],
                ts,
                ts,
            ),
        )

    log_activity(
        fresh_user,
        "CREATE_ORDER",
        "order",
        str(order_id),
        f"Tạo hóa đơn {order_code} ({ORDER_TYPES[order_type]}) tổng {totals['total']}",
        db_path=db_path,
    )
    logger.info("Created order %s by user %s", order_code, fresh_user["username"])
    return get_order_detail(order_id, fresh_user, db_path=db_path)


def list_orders(
    user: dict,
    search_code: str = "",
    start_date: str | None = None,
    end_date: str | None = None,
    filter_user_id: int | None = None,
    limit: int = 300,
    db_path: Path | None = None,
) -> list[dict]:
    fresh_user = require_authenticated(user, db_path=db_path)
    query = """
        SELECT o.*, COALESCE(p.method, 'cash') AS payment_method,
               COALESCE(SUM(oi.qty), 0) AS item_count
        FROM orders o
        LEFT JOIN payments p ON p.order_id = o.id
        LEFT JOIN order_items oi ON oi.order_id = o.id
        WHERE 1=1
    """
    params: list = []
    if fresh_user["role"] != "admin":
        query += " AND o.user_id = ?"
        params.append(fresh_user["id"])
    elif filter_user_id:
        query += " AND o.user_id = ?"
        params.append(filter_user_id)

    if search_code.strip():
        query += " AND o.order_code LIKE ?"
        params.append(f"%{search_code.strip()}%")
    if start_date:
        query += " AND substr(o.created_at, 1, 10) >= ?"
        params.append(start_date)
    if end_date:
        query += " AND substr(o.created_at, 1, 10) <= ?"
        params.append(end_date)

    query += " GROUP BY o.id ORDER BY o.id DESC LIMIT ?"
    params.append(limit)

    with get_conn(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_order_detail(order_id: int, user: dict, db_path: Path | None = None) -> dict | None:
    fresh_user = require_authenticated(user, db_path=db_path)
    with get_conn(db_path) as conn:
        order = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not order:
            return None
        if fresh_user["role"] != "admin" and order["user_id"] != fresh_user["id"]:
            raise PermissionErrorDenied("Bạn không có quyền xem hóa đơn của nhân viên khác.")

        items = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM order_items WHERE order_id = ? ORDER BY id ASC",
                (order_id,),
            ).fetchall()
        ]
        for it in items:
            it["toppings"] = [
                dict(t)
                for t in conn.execute(
                    "SELECT * FROM order_item_toppings WHERE order_item_id = ? ORDER BY id ASC",
                    (it["id"],),
                ).fetchall()
            ]
        payment = conn.execute("SELECT * FROM payments WHERE order_id = ? ORDER BY id DESC LIMIT 1", (order_id,)).fetchone()

    return {
        "order": dict(order),
        "items": items,
        "payment": dict(payment) if payment else {"method": "cash", "amount_tendered": order["total"], "change_amount": 0},
    }


def refund_or_cancel_order(
    order_id: int,
    new_status: str,
    reason: str,
    user: dict,
    db_path: Path | None = None,
) -> None:
    admin = require_admin(user, db_path=db_path)
    if new_status not in ("refunded", "cancelled"):
        raise ValueError("Trạng thái xử lý không hợp lệ.")
    if not reason.strip():
        raise ValueError("Vui lòng nhập lý do hủy hoặc hoàn tiền.")
    ts = now_iso()

    with get_conn(db_path) as conn:
        order = conn.execute("SELECT id, order_code, status FROM orders WHERE id = ?", (order_id,)).fetchone()
        if not order:
            raise ValueError("Không tìm thấy hóa đơn.")
        if order["status"] != "paid":
            raise ValueError("Chỉ có thể hoàn tiền hoặc hủy các hóa đơn đã thanh toán.")
        conn.execute(
            "UPDATE orders SET status = ?, refund_reason = ?, updated_at = ? WHERE id = ?",
            (new_status, reason.strip(), ts, order_id),
        )
        conn.execute(
            "UPDATE payments SET status = ?, updated_at = ? WHERE order_id = ?",
            (new_status, ts, order_id),
        )

    log_activity(
        admin,
        "REFUND_OR_CANCEL_ORDER",
        "order",
        str(order_id),
        f"Đơn {order['order_code']} -> {new_status}: {reason.strip()}",
        db_path=db_path,
    )
