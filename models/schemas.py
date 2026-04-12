"""
Modelos/Dataclasses del bot
"""
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime

@dataclass
class Plan:
    id: int
    name: str
    max_compressions_monthly: int
    max_video_conversions_monthly: int
    is_default: bool = False
    created_at: Optional[datetime] = None

@dataclass
class User:
    id: int
    telegram_id: int
    username: str
    alias: str
    plan_id: Optional[int] = None
    storage_limit_mb: int = 4096
    current_storage_mb: int = 0
    is_active: bool = True
    plan_name: Optional[str] = None
    max_compressions_monthly: int = 0
    max_video_conversions_monthly: int = 0
    created_at: Optional[datetime] = None

    @property
    def available_storage_mb(self) -> int:
        return max(0, self.storage_limit_mb - self.current_storage_mb)
    
    @property
    def storage_percentage(self) -> float:
        if self.storage_limit_mb == 0:
            return 0
        return (self.current_storage_mb / self.storage_limit_mb) * 100

@dataclass
class File:
    id: int
    user_id: int
    filename: str
    filepath: str
    size_bytes: int
    is_video: bool = False
    created_at: Optional[datetime] = None
    telegram_id: Optional[int] = None

    @property
    def size_mb(self) -> float:
        return self.size_bytes / (1024 * 1024)
    
    @property
    def is_expired(self) -> bool:
        if not self.created_at:
            return False
        from datetime import timedelta
        return datetime.now() - self.created_at > timedelta(days=3)

@dataclass
class Job:
    id: int
    user_id: int
    job_type: str
    status: str
    input_file: str
    output_file: Optional[str] = None
    position: int = 0
    created_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    telegram_id: Optional[int] = None

    @property
    def is_pending(self) -> bool:
        return self.status == "pending"
    
    @property
    def is_processing(self) -> bool:
        return self.status == "processing"
    
    @property
    def is_completed(self) -> bool:
        return self.status == "completed"
    
    @property
    def is_failed(self) -> bool:
        return self.status == "failed"

@dataclass
class UserStats:
    id: int
    user_id: int
    month_year: str
    compressions_count: int = 0
    video_conversions_count: int = 0

@dataclass
class JobData:
    job_id: int
    user_id: int
    telegram_id: int
    job_type: str
    input_file: str
    output_file: Optional[str] = None
    filename: str = ""
