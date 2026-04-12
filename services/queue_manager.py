"""
Gestor de colas FIFO para trabajos
"""
import asyncio
import logging
from typing import Optional, Callable, Awaitable
from dataclasses import dataclass
from models.schemas import JobData

logger = logging.getLogger(__name__)

@dataclass
class QueueJob:
    job_id: int
    user_id: int
    telegram_id: int
    job_type: str
    input_file: str
    output_file: Optional[str]
    filename: str
    callback: Optional[Callable] = None

class QueueManager:
    def __init__(self):
        self.compression_queue: asyncio.Queue = asyncio.Queue()
        self.video_queue: asyncio.Queue = asyncio.Queue()
        self.compression_worker_task: Optional[asyncio.Task] = None
        self.video_worker_task: Optional[asyncio.Task] = None
        self._running = False
    
    async def start(self):
        self._running = True
        self.compression_worker_task = asyncio.create_task(self._compression_worker())
        self.video_worker_task = asyncio.create_task(self._video_worker())
        logger.info("Workers de cola iniciados")
    
    async def stop(self):
        self._running = False
        if self.compression_worker_task:
            self.compression_worker_task.cancel()
        if self.video_worker_task:
            self.video_worker_task.cancel()
        logger.info("Workers de cola detenidos")
    
    async def add_compression_job(self, job: QueueJob) -> int:
        await self.compression_queue.put(job)
        position = self.compression_queue.qsize()
        logger.info(f"Job {job.job_id} agregado a cola de compresión. Posición: {position}")
        return position
    
    async def add_video_job(self, job: QueueJob) -> int:
        await self.video_queue.put(job)
        position = self.video_queue.qsize()
        logger.info(f"Job {job.job_id} agregado a cola de video. Posición: {position}")
        return position
    
    async def _compression_worker(self):
        from services.compression import CompressionService
        from database import db
        
        compression_service = CompressionService()
        
        while self._running:
            try:
                job = await asyncio.wait_for(
                    self.compression_queue.get(),
                    timeout=1.0
                )
                
                logger.info(f"Procesando compresión: {job.filename}")
                
                try:
                    await db.update_job_status(job.job_id, "processing")
                    
                    success, result_path, final_size = compression_service.compress_single_file(job.input_file)
                    
                    if success:
                        await db.update_job_status(job.job_id, "completed", result_path)
                        await db.increment_stat(job.user_id, "compression")
                        
                        if job.callback:
                            await job.callback(job, success=True, output=result_path, size=final_size)
                        
                        logger.info(f"Compresión completada: {job.filename} -> {result_path}")
                    else:
                        await db.update_job_status(job.job_id, "failed")
                        
                        if job.callback:
                            await job.callback(job, success=False, error=result_path)
                        
                        logger.error(f"Error en compresión: {result_path}")
                        
                except Exception as e:
                    logger.error(f"Error en worker de compresión: {e}")
                    await db.update_job_status(job.job_id, "failed")
                
                finally:
                    self.compression_queue.task_done()
                    
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error en compression_worker: {e}")
                await asyncio.sleep(1)
    
    async def _video_worker(self):
        from services.video_converter import VideoConverter
        from database import db
        
        video_converter = VideoConverter()
        
        while self._running:
            try:
                job = await asyncio.wait_for(
                    self.video_queue.get(),
                    timeout=1.0
                )
                
                logger.info(f"Procesando video: {job.filename}")
                
                try:
                    await db.update_job_status(job.job_id, "processing")
                    
                    quality = job.output_file or "720p"
                    success, result_path, final_size = video_converter.convert_video(job.input_file, quality)
                    
                    if success:
                        await db.update_job_status(job.job_id, "completed", result_path)
                        await db.increment_stat(job.user_id, "video")
                        
                        if job.callback:
                            await job.callback(job, success=True, output=result_path, size=final_size)
                        
                        logger.info(f"Conversión completada: {job.filename} -> {result_path}")
                    else:
                        await db.update_job_status(job.job_id, "failed")
                        
                        if job.callback:
                            await job.callback(job, success=False, error=result_path)
                        
                        logger.error(f"Error en conversión: {result_path}")
                        
                except Exception as e:
                    logger.error(f"Error en worker de video: {e}")
                    await db.update_job_status(job.job_id, "failed")
                
                finally:
                    self.video_queue.task_done()
                    
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error en video_worker: {e}")
                await asyncio.sleep(1)
    
    def get_queue_position(self, job_type: str) -> int:
        if job_type == "compression":
            return self.compression_queue.qsize()
        elif job_type == "video":
            return self.video_queue.qsize()
        return 0

queue_manager = QueueManager()
