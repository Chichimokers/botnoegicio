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
        import aiosqlite
        from config import DB_PATH as db_path
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        async def _do_cleanup():
            try:
                db = await aiosqlite.connect(db_path)
                db.row_factory = aiosqlite.Row
                
                old_files = []
                async with db.execute("""
                    SELECT f.*, u.telegram_id FROM files f
                    JOIN users u ON f.user_id = u.id
                    WHERE f.created_at < datetime('now', '-' || ? || ' days')
                """, (FILE_RETENTION_DAYS,)) as cursor:
                    async for row in cursor:
                        old_files.append(dict(row))
                
                deleted_count = 0
                for file in old_files:
                    try:
                        filepath = Path(file["filepath"])
                        if filepath.exists():
                            filepath.unlink()
                        
                        await db.execute("DELETE FROM files WHERE id = ?", (file["id"],))
                        await db.execute("""
                            UPDATE users SET current_storage_mb = current_storage_mb - ?
                            WHERE id = ?
                        """, (file["size_bytes"] // (1024 * 1024), file["user_id"]))
                        deleted_count += 1
                        logger.info(f"Archivo eliminado: {file['filename']}")
                    except Exception as e:
                        logger.error(f"Error eliminando {file['filename']}: {e}")
                
                await db.commit()
                logger.info(f"Cleanup completado: {deleted_count} archivos eliminados")
                
            except Exception as e:
                logger.error(f"Error en cleanup: {e}")
            finally:
                if 'db' in locals():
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
        import aiosqlite
        from config import DB_PATH as db_path
        
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        async def _do_reset():
            try:
                db = await aiosqlite.connect(db_path)
                month_year = datetime.now().strftime("%Y-%m")
                await db.execute("DELETE FROM user_stats WHERE month_year != ?", (month_year,))
                await db.commit()
                await db.close()
                logger.info("Estadísticas mensuales reseteadas")
            except Exception as e:
                logger.error(f"Error en reset: {e}")
        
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
