from io import BytesIO
from pathlib import Path
import secrets
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from PIL import Image, UnidentifiedImageError

from config import ALLOWED_IMAGE_EXTS, MAX_IMAGE_SIZE_BYTES

_ph = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)


def hash_password(password: str) -> str:
    if not password or len(password) < 6:
        raise ValueError("Mật khẩu phải có ít nhất 6 ký tự.")
    return _ph.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    if not password or not stored_hash:
        return False
    try:
        return _ph.verify(stored_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def save_validated_product_image(filename: str, raw_bytes: bytes, dest_dir: Path) -> str:
    if not filename or "." not in filename:
        raise ValueError("Tên tệp ảnh không hợp lệ.")
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        raise ValueError("Chỉ chấp nhận ảnh định dạng PNG, JPG, JPEG hoặc WEBP.")
    if len(raw_bytes) > MAX_IMAGE_SIZE_BYTES:
        raise ValueError("Dung lượng ảnh tối đa là 2 MB.")

    try:
        with Image.open(BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(BytesIO(raw_bytes)) as img:
            rgb = img.convert("RGB")
            w, h = rgb.size
            side = min(w, h)
            left = (w - side) // 2
            top = (h - side) // 2
            cropped = rgb.crop((left, top, left + side, top + side))
            resized = cropped.resize((600, 600), Image.Resampling.LANCZOS)
            dest_dir.mkdir(parents=True, exist_ok=True)
            out_name = f"prod_{secrets.token_hex(6)}.png"
            out_path = dest_dir / out_name
            resized.save(out_path, format="PNG", optimize=True)
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Tệp tải lên không phải là hình ảnh hợp lệ.") from exc

    return f"assets/products/{out_name}"
