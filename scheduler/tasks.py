"""
Scheduler para tareas periódicas
"""
import asyncio
import logging
import os
import threading
import time
from datetime import datetime
import schedule
from pathlib import Path

from config import DB_PATH, DATA_DIR, FILE_RETENTION_DAYS
from database import db

logger = logging.getLogger(__name__)

def cleanup_old_files():
    """Elimina archivos con más de 3 días de antigüedad"""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        async def _cleanup():
            try:
                await db.connect()
                await db.init_db()
                
                old_files = await db.get_old_files(FILE_RETENTION_DAYS)
                deleted_count = 0
                
                for file in old_files:
                    try:
                        filepath = Path(file["filepath"])
                        if filepath.exists():
                            filepath.unlink()
                        
                        await db.delete_file(file["id"])
                        await db.update_user_storage(file["user_id"], -file["size_bytes"])
                        
                        deleted_count += 1
                        logger.info(f"Archivo eliminado: {file['filename']}")
                    except Exception as e:
                        logger.error(f"Error eliminando {file['filename']}: {e}")
                
                logger.info(f"Cleanup completado: {deleted_count} archivos eliminados")
                
            finally:
                await db.close()
        
        loop.run_until_complete(_cleanup())
        loop.close()
        
    except Exception as e:
        logger.error(f"Error en cleanup: {e}")

def reset_monthly_stats():
    """Resetea las estadísticas mensuales el día 1 de cada mes"""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        async def _reset():
            try:
                await db.connect()
                await db.init_db()
                
                await db.reset_monthly_stats()
                logger.info("Estadísticas mensuales reseteadas")
                
            finally:
                await db.close()
        
        loop.run_until_complete(_reset())
        loop.close()
        
    except Exception as e:
        logger.error(f"Error en reset mensual: {e}")

def cleanup_empty_dirs():
    """Limpia directorios vacíos de usuarios"""
    try:
        if DATA_DIR.exists():
            for user_dir in DATA_DIR.iterdir():
                if user_dir.is_dir() and not any(user_dir.iterdir()):
                    user_dir.rmdir()
    except Exception as e:
        logger.error(f"Error limpiando directorios vacíos: {e}")

def run_schedule():
    """Ejecuta el scheduler en un hilo separado"""
    schedule.every(1).hours.do(cleanup_old_files)
    schedule.every().day.at("00:00").do(cleanup_empty_dirs)
    
    current_month = datetime.now().month
    schedule.every().day.at("00:05").do(reset_monthly_stats)
    
    while True:
        schedule.run_pending()
        time.sleep(60)

def start_scheduler():
    """Inicia el scheduler en un hilo daemon"""
    scheduler_thread = threading.Thread(target=run_schedule, daemon=True)
    scheduler_thread.start()
    logger.info("Scheduler iniciado")

def cleanup_on_startup():
    """Limpia archivos viejos al iniciar"""
    logger.info("Ejecutando limpieza inicial...")
    cleanup_old_files()
