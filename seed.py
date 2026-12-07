from pathlib import Path
from database.db import get_conn, now_iso


def seed_data(db_path: Path | None = None) -> None:
    ts = now_iso()
    with get_conn(db_path) as conn:
        if conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 0:
            categories = [
                ("Trà sữa", 1),
                ("Trà trái cây", 2),
                ("Matcha", 3),
                ("Cà phê", 4),
                ("Đá xay", 5),
                ("Topping", 6),
            ]
            conn.executemany(
                "INSERT INTO categories (name, sort_order, active, created_at, updated_at) VALUES (?, ?, 1, ?, ?)",
                [(n, o, ts, ts) for n, o in categories],
            )

        if conn.execute("SELECT COUNT(*) FROM sizes").fetchone()[0] == 0:
            sizes = [
                ("S", "Nhỏ (S)", 0, 1),
                ("M", "Vừa (M)", 5000, 2),
                ("L", "Lớn (L)", 12000, 3),
            ]
            conn.executemany(
                "INSERT INTO sizes (code, name, extra_price, sort_order, active, created_at, updated_at) VALUES (?, ?, ?, ?, 1, ?, ?)",
                [(c, n, p, o, ts, ts) for c, n, p, o in sizes],
            )

        if conn.execute("SELECT COUNT(*) FROM toppings").fetchone()[0] == 0:
            toppings = [
                ("Trân châu đen", 5000),
                ("Trân châu trắng", 7000),
                ("Pudding", 7000),
                ("Thạch trái cây", 5000),
                ("Kem cheese", 10000),
                ("Thạch phô mai", 8000),
            ]
            conn.executemany(
                "INSERT INTO toppings (name, price, active, created_at, updated_at) VALUES (?, ?, 1, ?, ?)",
                [(n, p, ts, ts) for n, p in toppings],
            )

        if conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
            cat_map = {
                r["name"]: r["id"]
                for r in conn.execute("SELECT id, name FROM categories").fetchall()
            }
            products = [
                ("TS01", "Trà sữa", "Trà sữa đường đen", "Hương vị kinh điển, đậm đà với trân châu đường đen", 45000, 16000, "assets/products/ts01.png", "Bán chạy"),
                ("MC01", "Matcha", "Matcha Latte", "Matcha Uji Nhật Bản hòa quyện sữa tươi béo ngậy", 49000, 18000, "assets/products/ts02.png", "Bán chạy"),
                ("TS02", "Trà sữa", "Trà sữa dâu", "Trà sữa kem dâu tươi thanh ngọt dịu nhẹ", 48000, 17000, "assets/products/ts03.png", "Mới"),
                ("TS03", "Trà sữa", "Trà sữa ô long", "Ô long rang thơm nồng hậu vị ngọt thanh", 42000, 15000, "assets/products/ts04.png", ""),
                ("TT01", "Trà trái cây", "Trà xoài nhiệt đới", "Trà ủ lạnh cùng xoài tươi chín mọng", 52000, 18000, "assets/products/tt01.png", "Mới"),
                ("TT02", "Trà trái cây", "Trà chanh dây", "Chanh dây tươi chua ngọt giải nhiệt sảng khoái", 49000, 16000, "assets/products/tt03.png", ""),
                ("DX01", "Đá xay", "Socola đá xay", "Socola nguyên chất xay mịn cùng kem tươi", 55000, 20000, "assets/products/dx01.png", "Bán chạy"),
                ("TT03", "Trà trái cây", "Trà vải hoa nhài", "Trà nhài thanh mát kết hợp vải thiều ngọt dịu", 52000, 18000, "assets/products/tt02.png", "Bán chạy"),
                ("CF01", "Cà phê", "Cà phê sữa đá", "Cà phê pha phin truyền thống đậm đà", 35000, 11000, "assets/products/tn01.png", ""),
                ("CF02", "Cà phê", "Bạc xỉu kem muối", "Sữa tươi béo ngậy cùng espresso và kem muối", 42000, 14000, "assets/products/sk01.png", ""),
                ("TP01", "Topping", "Set Kem Cheese", "Lớp kem phô mai mặn béo dùng thêm", 15000, 5000, "assets/products/mc01.png", ""),
                ("TS04", "Trà sữa", "Hồng trà sữa cổ điển", "Hồng trà ủ chuẩn vị kết hợp sữa béo", 39000, 14000, "assets/products/tn02.png", ""),
            ]
            for sku, cat_name, name, desc, base_p, cost_p, img_p, badge in products:
                cur = conn.execute(
                    """
                    INSERT INTO products (
                        sku, category_id, name, description, base_price,
                        cost_price, image_path, badge, active, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                    """,
                    (sku, cat_map[cat_name], name, desc, base_p, cost_p, img_p, badge, ts, ts),
                )
                pid = cur.lastrowid
                for s in conn.execute("SELECT id FROM sizes").fetchall():
                    conn.execute("INSERT INTO product_sizes (product_id, size_id, active) VALUES (?, ?, 1)", (pid, s["id"]))
                for t in conn.execute("SELECT id FROM toppings").fetchall():
                    conn.execute("INSERT INTO product_toppings (product_id, topping_id, active) VALUES (?, ?, 1)", (pid, t["id"]))

        if conn.execute("SELECT COUNT(*) FROM promo_codes").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO promo_codes (code, discount_type, discount_value, active, created_at, updated_at) VALUES (?, ?, ?, 1, ?, ?)",
                [
                    ("ATELIER10", "percent", 10, ts, ts),
                    ("GIAM20K", "amount", 20000, ts, ts),
                ],
            )

        if conn.execute("SELECT COUNT(*) FROM inventory_items").fetchone()[0] == 0:
            inv = [
                ("NL01", "Trà đen thượng hạng", "kg", 12.5, 3.0),
                ("NL02", "Bột Matcha Uji", "kg", 4.2, 2.0),
                ("NL03", "Sữa tươi thanh trùng", "lít", 28.0, 10.0),
                ("NL04", "Đường đen Hàn Quốc", "kg", 3.5, 5.0),
                ("NL05", "Trân châu đen", "kg", 15.0, 5.0),
                ("NL06", "Kem phô mai (Cheese)", "hộp", 8.0, 3.0),
                ("NL07", "Vải thiều ngâm", "lon", 14.0, 4.0),
                ("NL08", "Ly nhựa 500ml & 700ml", "cái", 420.0, 100.0),
            ]
            conn.executemany(
                "INSERT INTO inventory_items (sku, name, unit, quantity, min_quantity, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                [(sku, name, unit, qty, minq, ts) for sku, name, unit, qty, minq in inv],
            )

        defaults = {
            "store_name": "Atelier Tea — Milk Tea & More",
            "store_address": "123 Nguyễn Huệ, Quận 1, TP. Hồ Chí Minh",
            "store_phone": "0901 234 567",
        }
        for k, v in defaults.items():
            conn.execute("INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES (?, ?, ?)", (k, v, ts))
