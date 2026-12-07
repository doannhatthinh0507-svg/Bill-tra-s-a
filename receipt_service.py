from pathlib import Path
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from config import FONTS_DIR, LOGO_IMG, PAYMENT_METHODS, RECEIPTS_DIR, STORE_ADDRESS, STORE_NAME, STORE_PHONE
from services.pricing_service import money

_FONT_REG = "MilkTeaSans"
_FONT_BOLD = "MilkTeaSansBold"
_FONTS_REGISTERED = False


def _ensure_fonts() -> None:
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    reg_path = FONTS_DIR / "DejaVuSans.ttf"
    bold_path = FONTS_DIR / "DejaVuSans-Bold.ttf"
    if not reg_path.exists() or not bold_path.exists():
        raise FileNotFoundError("Thiếu font Unicode DejaVuSans trong assets/fonts/")
    pdfmetrics.registerFont(TTFont(_FONT_REG, str(reg_path)))
    pdfmetrics.registerFont(TTFont(_FONT_BOLD, str(bold_path)))
    _FONTS_REGISTERED = True


def _wrap_text(text: str, max_chars: int = 34) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if len(cand) <= max_chars:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def generate_receipt_pdf(order: dict, items: list[dict], payment: dict, out_dir: Path | None = None) -> Path:
    _ensure_fonts()
    target_dir = out_dir or RECEIPTS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = target_dir / f"BILL_{order['order_code']}.pdf"

    # 80mm thermal receipt width; dynamic height so text never overflows or clips
    width = 80 * mm
    estimated_lines = 28 + sum(2 + len(_wrap_text(it["product_name_snapshot"], 30)) + (1 if it.get("toppings") else 0) for it in items)
    height = max(145 * mm, (estimated_lines * 4.8 + 30) * mm)

    c = canvas.Canvas(str(pdf_path), pagesize=(width, height))
    y = height - 8 * mm
    left = 5 * mm
    right = width - 5 * mm
    center = width / 2

    if LOGO_IMG.exists():
        c.drawImage(str(LOGO_IMG), center - 7 * mm, y - 14 * mm, width=14 * mm, height=14 * mm, mask="auto")
        y -= 17 * mm

    c.setFont(_FONT_BOLD, 10)
    c.drawCentredString(center, y, STORE_NAME)
    y -= 4.2 * mm
    c.setFont(_FONT_REG, 7.5)
    for addr_line in _wrap_text(STORE_ADDRESS, 42):
        c.drawCentredString(center, y, addr_line)
        y -= 3.6 * mm
    c.drawCentredString(center, y, f"ĐT: {STORE_PHONE}")
    y -= 4.5 * mm

    c.setDash(2, 2)
    c.line(left, y, right, y)
    c.setDash()
    y -= 4.5 * mm

    c.setFont(_FONT_BOLD, 9.5)
    c.drawCentredString(center, y, "HÓA ĐƠN BÁN HÀNG")
    y -= 4.8 * mm

    c.setFont(_FONT_REG, 8)
    c.drawString(left, y, f"Mã HĐ: {order['order_code']}")
    y -= 3.8 * mm
    c.drawString(left, y, f"Ngày : {order['created_at'][:19].replace('T', ' ')}")
    y -= 3.8 * mm
    c.drawString(left, y, f"Thu ngân: {order['cashier_name_snapshot']}")
    y -= 4 * mm

    c.setDash(2, 2)
    c.line(left, y, right, y)
    c.setDash()
    y -= 4.2 * mm

    for it in items:
        c.setFont(_FONT_BOLD, 8)
        name_lines = _wrap_text(f"{it['product_name_snapshot']} ({it['size_code']})", 32)
        for nl in name_lines:
            c.drawString(left, y, nl)
            y -= 3.6 * mm

        c.setFont(_FONT_REG, 7.5)
        c.drawString(left + 2 * mm, y, f"Đường {it['sugar_level']} · Đá {it['ice_level']}")
        y -= 3.5 * mm

        tops = it.get("toppings", [])
        if tops:
            top_text = "Topping: " + ", ".join(t["topping_name_snapshot"] for t in tops)
            for tl in _wrap_text(top_text, 34):
                c.drawString(left + 2 * mm, y, tl)
                y -= 3.5 * mm

        if it.get("note"):
            for nline in _wrap_text(f"Ghi chú: {it['note']}", 34):
                c.drawString(left + 2 * mm, y, nline)
                y -= 3.5 * mm

        c.drawString(left + 2 * mm, y, f"{it['qty']} x {money(it['unit_price'])}")
        c.drawRightString(right, y, money(it["line_total"]))
        y -= 4.4 * mm

    c.setDash(2, 2)
    c.line(left, y, right, y)
    c.setDash()
    y -= 4.5 * mm

    c.setFont(_FONT_REG, 8)
    c.drawString(left, y, "Tổng tiền hàng:")
    c.drawRightString(right, y, money(order["subtotal"]))
    y -= 4 * mm

    if order["discount_amount"] > 0:
        c.drawString(left, y, "Giảm giá:")
        c.drawRightString(right, y, f"-{money(order['discount_amount'])}")
        y -= 4 * mm

    if order["surcharge_amount"] > 0:
        c.drawString(left, y, "Phụ thu:")
        c.drawRightString(right, y, money(order["surcharge_amount"]))
        y -= 4 * mm

    c.setFont(_FONT_BOLD, 9.5)
    c.drawString(left, y, "TỔNG THANH TOÁN:")
    c.drawRightString(right, y, money(order["total"]))
    y -= 4.8 * mm

    c.setFont(_FONT_REG, 8)
    method_label = PAYMENT_METHODS.get(payment["method"], payment["method"])
    c.drawString(left, y, f"Thanh toán: {method_label}")
    y -= 3.8 * mm
    c.drawString(left, y, "Khách đưa:")
    c.drawRightString(right, y, money(payment["amount_tendered"]))
    y -= 3.8 * mm
    c.drawString(left, y, "Tiền thừa:")
    c.drawRightString(right, y, money(payment["change_amount"]))
    y -= 6 * mm

    c.setDash(2, 2)
    c.line(left, y, right, y)
    c.setDash()
    y -= 5 * mm

    c.setFont(_FONT_BOLD, 8.5)
    c.drawCentredString(center, y, "Cảm ơn quý khách và hẹn gặp lại!")
    c.save()
    return pdf_path
