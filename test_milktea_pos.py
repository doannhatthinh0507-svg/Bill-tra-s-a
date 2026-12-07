import sys
from pathlib import Path
import pytest

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from auth.login import authenticate, create_user_account
from auth.permissions import PermissionErrorDenied, can_access, require_admin
from database.db import get_conn, init_db, now_iso
from database.seed import seed_data
from services.analytics_service import export_report_excel, get_analytics_bundle
from services.order_service import create_order, get_order_detail
from services.pricing_service import calc_bill_totals, calc_item_unit_price, calc_line_total, money
from services.receipt_service import generate_receipt_pdf


@pytest.fixture
def test_db(tmp_path):
    db_path = tmp_path / "test_milktea.db"
    init_db(db_path)
    seed_data(db_path)
    create_user_account("admin_test", "Admin@123", "Quản trị", role="admin", can_discount=True, db_path=db_path)
    create_user_account("staff_test", "Staff@123", "Thu ngân", role="staff", can_discount=False, db_path=db_path)
    return db_path


def test_login_admin_and_staff(test_db):
    admin = authenticate("admin_test", "Admin@123", db_path=test_db)
    staff = authenticate("staff_test", "Staff@123", db_path=test_db)
    wrong = authenticate("admin_test", "wrongpass", db_path=test_db)

    assert admin is not None and admin["role"] == "admin"
    assert staff is not None and staff["role"] == "staff"
    assert wrong is None


def test_permissions_and_rbac(test_db):
    admin = authenticate("admin_test", "Admin@123", db_path=test_db)
    staff = authenticate("staff_test", "Staff@123", db_path=test_db)

    assert can_access("admin", "revenue") is True
    assert can_access("staff", "revenue") is False
    assert can_access("staff", "pos") is True
    assert can_access("staff", "inventory") is True

    assert require_admin(admin, db_path=test_db)["role"] == "admin"
    with pytest.raises(PermissionErrorDenied):
        require_admin(staff, db_path=test_db)


def test_pricing_size_topping_total_and_change():
    unit = calc_item_unit_price(35000, 12000, [5000, 10000])
    assert unit == 62000
    line = calc_line_total(unit, 2)
    assert line == 124000
    totals = calc_bill_totals([line], discount_amount=14000, surcharge_amount=0, amount_tendered=150000, payment_method="cash")
    assert totals["total"] == 110000
    assert totals["change_amount"] == 40000
    assert money(totals["total"]) == "110.000đ"


def test_add_product_update_price_and_order_snapshot(test_db, tmp_path):
    admin = authenticate("admin_test", "Admin@123", db_path=test_db)
    staff = authenticate("staff_test", "Staff@123", db_path=test_db)
    ts = now_iso()

    with get_conn(test_db) as conn:
        cat_id = conn.execute("SELECT id FROM categories LIMIT 1").fetchone()["id"]
        cur = conn.execute(
            """
            INSERT INTO products (sku, category_id, name, description, base_price, cost_price, image_path, badge, active, created_at, updated_at)
            VALUES ('NEW01', ?, 'Trà sữa Hoa Nhài', 'Thơm dịu', 40000, 15000, '', 'Mới', 1, ?, ?)
            """,
            (cat_id, ts, ts),
        )
        prod_id = cur.lastrowid
        top_id = conn.execute("SELECT id FROM toppings WHERE name = 'Trân châu đen'").fetchone()["id"]

    cart = [{
        "product_id": prod_id,
        "product_name": "Trà sữa Hoa Nhài",
        "size_code": "L",
        "sugar_level": "70%",
        "ice_level": "Ít đá",
        "topping_ids": [top_id],
        "qty": 2,
        "note": "Ít ngọt",
    }]

    # 40000 + 12000 (L) + 5000 (Trân châu đen) = 57000 * 2 = 114000
    detail = create_order(
        user=staff,
        cart=cart,
        payment_method="cash",
        amount_tendered=120000,
        idempotency_key="idem-test-001",
        db_path=test_db,
    )
    order = detail["order"]
    assert order["total"] == 114000
    assert detail["payment"]["change_amount"] == 6000

    # Ngăn tạo đơn trùng với cùng idempotency_key
    dup = create_order(
        user=staff,
        cart=cart,
        payment_method="cash",
        amount_tendered=120000,
        idempotency_key="idem-test-001",
        db_path=test_db,
    )
    assert dup["order"]["id"] == order["id"]

    # Admin thay đổi giá sản phẩm sau khi bán
    with get_conn(test_db) as conn:
        conn.execute("UPDATE products SET base_price = 99000 WHERE id = ?", (prod_id,))

    # Hóa đơn cũ vẫn giữ nguyên snapshot giá 40000 / tổng 114000
    old_detail = get_order_detail(order["id"], admin, db_path=test_db)
    assert old_detail["order"]["total"] == 114000
    assert old_detail["items"][0]["base_price_snapshot"] == 40000

    # Admin xem báo cáo và xuất Excel
    day = order["created_at"][:10]
    bundle = get_analytics_bundle(admin, day, day, db_path=test_db)
    assert bundle["kpis"]["total_revenue"] == 114000
    assert bundle["kpis"]["total_orders"] == 1
    xlsx_bytes = export_report_excel(bundle, day, day)
    assert len(xlsx_bytes) > 0

    # Nhân viên không được xem báo cáo
    with pytest.raises(PermissionErrorDenied):
        get_analytics_bundle(staff, day, day, db_path=test_db)

    # Xuất PDF tiếng Việt
    pdf_path = generate_receipt_pdf(old_detail["order"], old_detail["items"], old_detail["payment"], out_dir=tmp_path)
    assert pdf_path.exists()
    assert pdf_path.name == f"BILL_{order['order_code']}.pdf"
    assert pdf_path.stat().st_size > 1000
