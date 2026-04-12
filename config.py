"""
Configuración del bot
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = BASE_DIR / "bot.db"

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
BOT_API_SERVER_URL = os.getenv("BOT_API_SERVER_URL", None)

API_ID = os.getenv("API_ID", "")
API_HASH = os.getenv("API_HASH", "")

MAX_FILE_SIZE_MB = 400000000
MAX_VIDEO_SIZE_MB = 400000000
FILE_RETENTION_DAYS = 3
DEFAULT_STORAGE_MB = 4096

VIDEO_QUALITIES = {
    "480p": {"width": 854, "height": 480, "crf": 26, "audio_bitrate": "128k"},
    "720p": {"width": 1280, "height": 720, "crf": 23, "audio_bitrate": "192k"}
}

VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv", ".m4v"}
COMPRESSIBLE_EXTENSIONS = {".txt", ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".csv", ".json", ".xml", ".html", ".css", ".js"}
ZIP_EXTENSION = ".zip"

ADMIN_COMMANDS = [
    "adduser", "removeuser", "listusers", "setstorage",
    "plans", "addplan", "editplan", "deleteplan", "assignplan",
    "userinfo", "admin"
]

def get_user_data_dir(telegram_id: int) -> Path:
    user_dir = DATA_DIR / str(telegram_id)
    user_dir.mkdir(parents=True, exist_ok=True)
    return user_dir

def ensure_directories():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
