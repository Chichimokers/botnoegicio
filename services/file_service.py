"""
Servicio de gestión de archivos
"""
import os
import shutil
import tempfile
from pathlib import Path
from typing import Optional, Tuple
from telegram import Bot
from config import get_user_data_dir, MAX_FILE_SIZE_MB, MAX_VIDEO_SIZE_MB
from utils.helpers import format_bytes, is_video_file, sanitize_filename

class FileService:
    def __init__(self, bot: Bot):
        self.bot = bot
    
    async def save_file(self, file, telegram_id: int) -> Tuple[bool, str, int]:
        user_dir = get_user_data_dir(telegram_id)
        filename = sanitize_filename(file.file_name or "file")
        filepath = user_dir / filename
        
        try:
            temp_dir = Path(tempfile.gettempdir())
            temp_path = temp_dir / filename
            
            file_id = file.file_id
            tg_file = await self.bot.get_file(file_id)
            await tg_file.download_to_destination(temp_path)
            
            if temp_path.exists():
                file_size = temp_path.stat().st_size
                size_mb = file_size / (1024 * 1024)
                
                if is_video_file(filename) and size_mb > MAX_VIDEO_SIZE_MB:
                    temp_path.unlink()
                    return False, f"El video es muy grande. Máximo: {MAX_VIDEO_SIZE_MB}MB", 0
                
                if size_mb > MAX_FILE_SIZE_MB:
                    temp_path.unlink()
                    return False, f"El archivo es muy grande. Máximo: {MAX_FILE_SIZE_MB}MB", 0
                
                shutil.move(str(temp_path), str(filepath))
                return True, str(filepath), file_size
            else:
                return False, "Error al descargar el archivo", 0
                
        except Exception as e:
            if filepath.exists():
                filepath.unlink()
            return False, f"Error: {str(e)}", 0
    
    async def delete_file(self, filepath: str) -> bool:
        try:
            path = Path(filepath)
            if path.exists():
                path.unlink()
                return True
            return False
        except Exception:
            return False
    
    def get_user_storage_used(self, telegram_id: int) -> int:
        user_dir = get_user_data_dir(telegram_id)
        total = 0
        if user_dir.exists():
            for file in user_dir.rglob("*"):
                if file.is_file():
                    total += file.stat().st_size
        return total
    
    async def send_file(self, chat_id: int, filepath: str, caption: str = None):
        try:
            path = Path(filepath)
            if not path.exists():
                return False, "Archivo no encontrado"
            
            with open(path, "rb") as f:
                await self.bot.send_document(
                    chat_id=chat_id,
                    document=f,
                    filename=path.name,
                    caption=caption
                )
            return True, "Enviado"
        except Exception as e:
            return False, str(e)
    
    async def send_video(self, chat_id: int, filepath: str, caption: str = None):
        try:
            path = Path(filepath)
            if not path.exists():
                return False, "Video no encontrado"
            
            with open(path, "rb") as f:
                await self.bot.send_video(
                    chat_id=chat_id,
                    video=f,
                    filename=path.name,
                    caption=caption
                )
            return True, "Enviado"
        except Exception as e:
            return False, str(e)
    
    def cleanup_user_dir(self, telegram_id: int):
        user_dir = get_user_data_dir(telegram_id)
        if user_dir.exists():
            shutil.rmtree(user_dir)
            user_dir.mkdir(parents=True, exist_ok=True)
    
    def get_file_path(self, telegram_id: int, filename: str) -> Optional[Path]:
        user_dir = get_user_data_dir(telegram_id)
        filepath = user_dir / filename
        return filepath if filepath.exists() else None
