"""
Funciones auxiliares
"""
import os
import re
from pathlib import Path
from typing import Optional
from datetime import datetime, timedelta

def format_bytes(size_bytes: int) -> str:
    if size_bytes == 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    size = float(size_bytes)
    while size >= 1024 and i < len(units) - 1:
        size /= 1024
        i += 1
    return f"{size:.2f} {units[i]}"

def format_mb(size_mb: int) -> str:
    if size_mb >= 1024:
        return f"{size_mb / 1024:.2f} GB"
    return f"{size_mb} MB"

def get_file_extension(filename: str) -> str:
    return Path(filename).suffix.lower()

def is_video_file(filename: str) -> bool:
    from config import VIDEO_EXTENSIONS
    return get_file_extension(filename) in VIDEO_EXTENSIONS

def is_compressible_file(filename: str) -> bool:
    from config import COMPRESSIBLE_EXTENSIONS
    ext = get_file_extension(filename)
    return ext in COMPRESSIBLE_EXTENSIONS or ext not in VIDEO_EXTENSIONS

def sanitize_filename(filename: str) -> str:
    filename = re.sub(r'[<>:"/\\|?*]', '', filename)
    return filename[:200]

def get_days_until_expiry(created_at) -> int:
    if isinstance(created_at, str):
        created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    expiry = created_at + timedelta(days=3)
    remaining = expiry - datetime.now()
    return max(0, remaining.days)

def format_datetime(dt: Optional[datetime]) -> str:
    if not dt:
        return "N/A"
    return dt.strftime("%d/%m/%Y %H:%M")

def parse_quality(quality: str) -> Optional[dict]:
    from config import VIDEO_QUALITIES
    quality = quality.lower().strip()
    if quality in VIDEO_QUALITIES:
        return VIDEO_QUALITIES[quality]
    return None

def generate_output_filename(input_file: str, suffix: str) -> str:
    path = Path(input_file)
    stem = path.stem
    ext = path.suffix
    return str(path.parent / f"{stem}_{suffix}{ext}")

def validate_alias(alias: str) -> bool:
    if not alias or len(alias) < 2 or len(alias) > 30:
        return False
    return bool(re.match(r'^[a-zA-Z0-9_]+$', alias))

def calculate_storage_bar(current: int, total: int, width: int = 20) -> str:
    if total == 0:
        return "█" * width
    filled = int((current / total) * width)
    empty = width - filled
    return "█" * filled + "░" * empty
