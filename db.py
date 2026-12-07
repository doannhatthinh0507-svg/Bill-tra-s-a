import logging
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from config import BACKUP_DIR, DB_PATH, LOGS_DIR, PRODUCTS_ASSETS_DIR, RECEIPTS_DIR, SCHEMA_PATH, TIMEZONE

LOGS_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    filename=LOGS_DIR / "milktea_pos.log",
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("milktea_pos")


def now_iso() -> str:
    return datetime.now(ZoneInfo(TIMEZONE)).isoformat(timespec="seconds")


def get_conn(db_path: Path | None = None) -> sqlite3.Connection:
    target = db_path or DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, check_same_thread=False, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def init_db(db_path: Path | None = None) -> None:
    RECEIPTS_DIR.mkdir(parents=True, exist_ok=True)
    PRODUCTS_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    with get_conn(db_path) as conn:
        conn.executescript(schema)


def backup_database(db_path: Path | None = None) -> Path:
    src = db_path or DB_PATH
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(ZoneInfo(TIMEZONE)).strftime("%Y%m%d_%H%M%S")
    dest = BACKUP_DIR / f"milktea_backup_{stamp}.db"
    with get_conn(src) as src_conn:
        with sqlite3.connect(dest) as dst_conn:
            src_conn.backup(dst_conn)
    return dest


def restore_database(backup_file: Path, db_path: Path | None = None) -> None:
    target = db_path or DB_PATH
    if not backup_file.exists():
        raise FileNotFoundError("Không tìm thấy file sao lưu.")
    shutil.copy2(backup_file, target)
