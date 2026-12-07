def money(amount: int) -> str:
    return f"{int(amount):,}".replace(",", ".") + "đ"


def calc_item_unit_price(base_price: int, size_extra: int, topping_prices: list[int]) -> int:
    unit = int(base_price) + int(size_extra) + sum(int(p) for p in topping_prices)
    if unit < 0:
        raise ValueError("Đơn giá sản phẩm không hợp lệ.")
    return unit


def calc_line_total(unit_price: int, qty: int) -> int:
    if int(qty) <= 0:
        raise ValueError("Số lượng phải lớn hơn 0.")
    return int(unit_price) * int(qty)


def calc_discount_amount(subtotal: int, discount_mode: str, discount_value: int) -> int:
    val = int(discount_value or 0)
    if val < 0:
        raise ValueError("Giá trị giảm giá không được âm.")
    if discount_mode == "percent":
        if val > 100:
            raise ValueError("Phần trăm giảm giá phải từ 0 đến 100.")
        return (int(subtotal) * val) // 100
    if val > int(subtotal):
        raise ValueError("Số tiền giảm giá không được vượt quá tổng tiền hàng.")
    return val


def calc_bill_totals(
    line_totals: list[int],
    discount_amount: int = 0,
    surcharge_amount: int = 0,
    amount_tendered: int = 0,
    payment_method: str = "cash",
) -> dict:
    subtotal = sum(int(x) for x in line_totals)
    disc = int(discount_amount or 0)
    sur = int(surcharge_amount or 0)
    if disc < 0 or sur < 0:
        raise ValueError("Giảm giá và phụ thu không được âm.")
    if disc > subtotal + sur:
        disc = subtotal + sur

    total = max(0, subtotal - disc + sur)
    tendered = int(amount_tendered or 0)

    if payment_method in ("bank_transfer", "card"):
        tendered = total
        change_amount = 0
        shortfall = 0
    else:
        change_amount = max(0, tendered - total)
        shortfall = max(0, total - tendered)

    return {
        "subtotal": subtotal,
        "discount_amount": disc,
        "surcharge_amount": sur,
        "total": total,
        "amount_tendered": tendered,
        "change_amount": change_amount,
        "shortfall": shortfall,
    }
