"""
Servicio de gestión de archivos con Pyrogram
"""
import os
import shutil
import tempfile
import subprocess
import zipfile
import asyncio
from pathlib import Path
from typing import Optional, Tuple
from config import get_user_data_dir, MAX_FILE_SIZE_MB, MAX_VIDEO_SIZE_MB, VIDEO_QUALITIES
from utils.helpers import format_bytes, is_video_file, sanitize_filename

class FileService:
    def __init__(self, client):
        self.client = client
    
    async def save_file(self, file, telegram_id: int, progress_callback=None) -> Tuple[bool, str, int]:
        user_dir = get_user_data_dir(telegram_id)
        filename = sanitize_filename(file.file_name or f"file_{file.file_id}")
        filepath = user_dir / filename
        
        last_update = [0]
        
        async def progress_hook(current, total):
            if progress_callback and total > 0:
                pct = int(current * 100 / total)
                if pct - last_update[0] >= 5:
                    last_update[0] = pct
                    await progress_callback(pct)
        
        try:
            temp_dir = Path(tempfile.gettempdir())
            temp_path = temp_dir / filename
            
            downloaded_path = await self.client.download_media(
                file,
                file_name=str(temp_path),
                progress=progress_hook
            )
            
            if downloaded_path and Path(downloaded_path).exists():
                file_size = Path(downloaded_path).stat().st_size
                size_mb = file_size / (1024 * 1024)
                
                if is_video_file(filename) and size_mb > MAX_VIDEO_SIZE_MB:
                    Path(downloaded_path).unlink()
                    return False, f"El video es muy grande. Máximo: {MAX_VIDEO_SIZE_MB}MB", 0
                
                if size_mb > MAX_FILE_SIZE_MB:
                    Path(downloaded_path).unlink()
                    return False, f"El archivo es muy grande. Máximo: {MAX_FILE_SIZE_MB}MB", 0
                
                shutil.move(str(downloaded_path), str(filepath))
                return True, str(filepath), file_size
            else:
                return False, "Error al descargar el archivo", 0
                
        except Exception as e:
            if filepath.exists():
                filepath.unlink()
            return False, f"Error: {str(e)}", 0
    
    async def compress_file(self, filepath: str, user_id: int) -> Tuple[bool, str, int]:
        try:
            path = Path(filepath)
            if not path.exists():
                return False, "Archivo no encontrado", 0
            
            user_dir = path.parent
            zip_filename = path.stem + ".zip"
            zip_filepath = user_dir / zip_filename
            
            with zipfile.ZipFile(zip_filepath, 'w', zipfile.ZIP_DEFLATED) as zipf:
                zipf.write(path, path.name)
            
            new_size = zip_filepath.stat().st_size
            
            path.unlink()
            
            return True, str(zip_filepath), new_size
        except Exception as e:
            return False, f"Error al comprimir: {str(e)}", 0
    
    async def convert_video(self, filepath: str, quality: str, user_id: int, progress_callback=None) -> Tuple[bool, str, int]:
        try:
            path = Path(filepath)
            if not path.exists():
                return False, "Archivo de video no encontrado", 0
            
            if quality not in VIDEO_QUALITIES:
                return False, f"Calidad no válida: {quality}", 0
            
            quality_settings = VIDEO_QUALITIES[quality]
            
            user_dir = path.parent
            new_filename = path.stem + f"_{quality}.mp4"
            new_filepath = user_dir / new_filename
            
            width = quality_settings["width"]
            height = quality_settings["height"]
            crf = quality_settings["crf"]
            audio_bitrate = quality_settings["audio_bitrate"]
            
            duration = await self._get_duration_async(str(path))
            
            cmd = [
                "ffmpeg", "-y",
                "-i", str(path),
                "-vf", f"scale={width}:{height}",
                "-c:v", "libx264",
                "-crf", str(crf),
                "-c:a", "aac",
                "-b:a", audio_bitrate,
                "-preset", "fast",
                "-progress", "pipe:1",
                str(new_filepath)
            ]
            
            progress_queue = asyncio.Queue()
            
            async def run_ffmpeg_nonblocking():
                def ffmpeg_worker():
                    proc = subprocess.Popen(
                        cmd,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        bufsize=1
                    )
                    last_pct = 0
                    while True:
                        line = proc.stdout.readline()
                        if not line and proc.poll() is not None:
                            break
                        if line.startswith("out_time_ms="):
                            try:
                                ms = int(line.split("=")[1].strip())
                                secs = ms // 1000000
                                pct = int((secs / duration) * 100) if duration > 0 else 0
                                if pct > last_pct and pct % 5 == 0:
                                    progress_queue.put_nowait(pct)
                                    last_pct = pct
                            except:
                                pass
                    proc.wait()
                    progress_queue.put_nowait(-1)
                    return proc.returncode
                
                loop = asyncio.get_event_loop()
                return await loop.run_in_executor(None, ffmpeg_worker)
            
            async def monitor_progress():
                while True:
                    pct = await progress_queue.get()
                    if pct == -1:
                        break
                    if progress_callback:
                        try:
                            await progress_callback(pct)
                        except:
                            pass
            
            monitor_task = asyncio.create_task(monitor_progress())
            returncode = await run_ffmpeg_nonblocking()
            await progress_queue.join()
            monitor_task.cancel()
            
            if returncode != 0:
                return False, f"Error en conversión", 0
            
            if new_filepath.exists():
                new_size = new_filepath.stat().st_size
                path.unlink()
                return True, str(new_filepath), new_size
            return False, "No se creó", 0
            
        except subprocess.TimeoutExpired:
            return False, "Tiempo excedido", 0
        except Exception as e:
            return False, f"Error: {str(e)}", 0
    
    def _get_duration(self, filepath: str) -> float:
        try:
            res = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", filepath],
                capture_output=True, text=True, timeout=30
            )
            return float(res.stdout.strip()) if res.stdout.strip() else 60
        except:
            return 60
    
    async def _get_duration_async(self, filepath: str) -> float:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._get_duration, filepath)
    
    async def replace_file(self, original_path: str, new_path: str) -> bool:
        try:
            orig = Path(original_path)
            new = Path(new_path)
            
            if new.exists():
                new.replace(orig)
                return True
            return False
        except Exception:
            return False
    
    async def send_file_to_chat(self, chat_id: int, filepath: str, caption: str = None, progress_callback=None):
        try:
            path = Path(filepath)
            if not path.exists():
                return False, "Archivo no encontrado"
            
            file_size = path.stat().st_size
            if file_size > 2000 * 1024 * 1024:
                return False, "Archivo demasiado grande para enviar"
            
            last_update = [0]
            
            async def up_progress(current, total):
                if progress_callback and total > 0:
                    pct = int(current * 100 / total)
                    if pct - last_update[0] >= 5:
                        last_update[0] = pct
                        await progress_callback(pct)
            
            if path.suffix.lower() in ['.mp4', '.avi', '.mov', '.mkv', '.webm']:
                await self.client.send_video(
                    chat_id=chat_id,
                    video=str(path),
                    caption=caption,
                    progress=up_progress
                )
            else:
                await self.client.send_document(
                    chat_id=chat_id,
                    document=str(path),
                    caption=caption,
                    progress=up_progress
                )
            return True, "Enviado"
        except Exception as e:
            return False, str(e)
    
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
        return await self.send_file_to_chat(chat_id, filepath, caption)
    
    async def send_video(self, chat_id: int, filepath: str, caption: str = None):
        return await self.send_file_to_chat(chat_id, filepath, caption)
    
    def cleanup_user_dir(self, telegram_id: int):
        user_dir = get_user_data_dir(telegram_id)
        if user_dir.exists():
            shutil.rmtree(user_dir)
            user_dir.mkdir(parents=True, exist_ok=True)
    
    def get_file_path(self, telegram_id: int, filename: str) -> Optional[Path]:
        user_dir = get_user_data_dir(telegram_id)
        filepath = user_dir / filename
        return filepath if filepath.exists() else None