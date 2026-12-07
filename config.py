import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("MILKTEA_DB_PATH", BASE_DIR / "database" / "milktea.db"))
SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"
BACKUP_DIR = BASE_DIR / "database" / "backups"

ASSETS_DIR = BASE_DIR / "assets"
PRODUCTS_ASSETS_DIR = ASSETS_DIR / "products"
FONTS_DIR = ASSETS_DIR / "fonts"
DEFAULT_PRODUCT_IMG = ASSETS_DIR / "default_product.png"
LOGO_IMG = ASSETS_DIR / "logo.png"
BANNER_IMG = ASSETS_DIR / "banner_brown_sugar.png"
RECEIPTS_DIR = BASE_DIR / "receipts"
LOGS_DIR = BASE_DIR / "logs"

APP_TITLE = "Atelier Tea"
APP_SUBTITLE = "MILK TEA & MORE"
STORE_NAME = "Atelier Tea — Milk Tea & More"
STORE_ADDRESS = "123 Nguyễn Huệ, Quận 1, TP. Hồ Chí Minh"
STORE_PHONE = "0901 234 567"
TIMEZONE = "Asia/Ho_Chi_Minh"

MAX_IMAGE_SIZE_BYTES = 2 * 1024 * 1024  # 2 MB
ALLOWED_IMAGE_EXTS = {"png", "jpg", "jpeg", "webp"}

SUGAR_LEVELS = ["0%", "30%", "50%", "70%", "100%"]
ICE_LEVELS = ["Không đá", "Ít đá", "Bình thường"]

ORDER_TYPES = {
    "dine_in": "Tại quầy",
    "takeaway": "Mang đi",
    "delivery": "Giao hàng",
}

PAYMENT_METHODS = {
    "cash": "Tiền mặt",
    "bank_transfer": "Chuyển khoản",
    "card": "Thẻ",
}

ORDER_STATUS_LABELS = {
    "paid": "Đã thanh toán",
    "refunded": "Đã hoàn tiền",
    "cancelled": "Đã hủy",
}

ROLE_LABELS = {
    "admin": "Quản trị viên",
    "staff": "Nhân viên",
}

COLORS = {
    "background": "#FAF8F5",
    "sidebar": "#0F1E36",
    "primary": "#0F1E36",
    "gold": "#C59B56",
    "gold_light": "#E6C98C",
    "secondary": "#D9B99B",
    "white": "#FFFFFF",
    "text": "#1E293B",
    "success": "#16A34A",
    "danger": "#DC2626",
}
