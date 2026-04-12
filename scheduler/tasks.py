"""
Scheduler para tareas periódicas
"""
import asyncio
import logging
import threading
import time
from datetime import datetime
from pathlib import Path

from config import DATA_DIR, FILE_RETENTION_DAYS

logger = logging.getLogger(__name__)

_cleanup_thread_started = False

def _run_cleanup_sync():
    """Ejecuta cleanup en un hilo separado con su propio event loop"""
    def _cleanup():
        from database import db
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        async def _do_cleanup():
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
        
        try:
            loop.run_until_complete(_do_cleanup())
        finally:
            loop.close()
    
    thread = threading.Thread(target=_cleanup, daemon=True)
    thread.start()
    thread.join(timeout=30)

def _run_reset_sync():
    """Ejecuta reset mensual en un hilo separado"""
    def _reset():
        from database import db
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        async def _do_reset():
            try:
                await db.connect()
                await db.init_db()
                await db.reset_monthly_stats()
                logger.info("Estadísticas mensuales reseteadas")
            finally:
                await db.close()
        
        try:
            loop.run_until_complete(_do_reset())
        finally:
            loop.close()
    
    thread = threading.Thread(target=_reset, daemon=True)
    thread.start()
    thread.join(timeout=30)

def cleanup_empty_dirs():
    """Limpia directorios vacíos de usuarios"""
    try:
        if DATA_DIR.exists():
            for user_dir in DATA_DIR.iterdir():
                if user_dir.is_dir() and not any(user_dir.iterdir()):
                    user_dir.rmdir()
    except Exception as e:
        logger.error(f"Error limpiando directorios vacíos: {e}")

def _schedule_loop():
    """Loop principal del scheduler"""
    while True:
        try:
            now = datetime.now()
            
            if now.hour == 0 and now.minute == 0:
                cleanup_empty_dirs()
            
            if now.hour == 0 and now.minute == 5:
                _run_reset_sync()
            
            _run_cleanup_sync()
            
        except Exception as e:
            logger.error(f"Error en scheduler: {e}")
        
        time.sleep(3600)

def start_scheduler():
    """Inicia el scheduler en un hilo daemon"""
    global _cleanup_thread_started
    if not _cleanup_thread_started:
        scheduler_thread = threading.Thread(target=_schedule_loop, daemon=True)
        scheduler_thread.start()
        _cleanup_thread_started = True
        logger.info("Scheduler iniciado")

def cleanup_on_startup():
    """Limpia archivos viejos al iniciar"""
    logger.info("Ejecutando limpieza inicial...")
    _run_cleanup_sync()
