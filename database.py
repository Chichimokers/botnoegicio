"""
Base de datos SQLite con aiosqlite
"""
import aiosqlite
from datetime import datetime
from typing import Optional, List, Dict, Any
from config import DB_PATH

DATABASE_SCHEMA = """
CREATE TABLE IF NOT EXISTS admins (
    telegram_id INTEGER PRIMARY KEY,
    username TEXT
);

CREATE TABLE IF NOT EXISTS plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    max_compressions_monthly INTEGER DEFAULT 0,
    max_video_conversions_monthly INTEGER DEFAULT 0,
    is_default BOOLEAN DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER UNIQUE NOT NULL,
    username TEXT,
    alias TEXT UNIQUE NOT NULL,
    plan_id INTEGER,
    storage_limit_mb INTEGER DEFAULT 4096,
    current_storage_mb INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT 1,
    FOREIGN KEY (plan_id) REFERENCES plans(id)
);

CREATE TABLE IF NOT EXISTS files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    filename TEXT NOT NULL,
    filepath TEXT NOT NULL,
    size_bytes INTEGER,
    is_video BOOLEAN DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    job_type TEXT NOT NULL,
    status TEXT DEFAULT 'pending',
    input_file TEXT,
    output_file TEXT,
    position INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS user_stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    month_year TEXT NOT NULL,
    compressions_count INTEGER DEFAULT 0,
    video_conversions_count INTEGER DEFAULT 0,
    FOREIGN KEY (user_id) REFERENCES users(id),
    UNIQUE(user_id, month_year)
);
"""

DEFAULT_PLANS = [
    {"name": "Free", "max_compressions_monthly": 3, "max_video_conversions_monthly": 1, "is_default": 1},
    {"name": "Basic", "max_compressions_monthly": 10, "max_video_conversions_monthly": 5, "is_default": 0},
    {"name": "Pro", "max_compressions_monthly": 30, "max_video_conversions_monthly": 15, "is_default": 0},
    {"name": "Premium", "max_compressions_monthly": 100, "max_video_conversions_monthly": 50, "is_default": 0},
    {"name": "Unlimited", "max_compressions_monthly": 0, "max_video_conversions_monthly": 0, "is_default": 0},
]

class Database:
    def __init__(self, db_path: str = str(DB_PATH)):
        self.db_path = db_path
    
    async def connect(self):
        self.db = await aiosqlite.connect(self.db_path)
        self.db.row_factory = aiosqlite.Row
    
    async def close(self):
        await self.db.close()
    
    async def init_db(self):
        await self.db.executescript(DATABASE_SCHEMA)
        await self.db.commit()
        await self._init_default_plans()
    
    async def _init_default_plans(self):
        for plan in DEFAULT_PLANS:
            await self.db.execute("""
                INSERT OR IGNORE INTO plans (name, max_compressions_monthly, max_video_conversions_monthly, is_default)
                VALUES (?, ?, ?, ?)
            """, (plan["name"], plan["max_compressions_monthly"], plan["max_video_conversions_monthly"], plan["is_default"]))
        await self.db.commit()
    
    async def add_admin(self, telegram_id: int, username: str):
        await self.db.execute("""
            INSERT OR REPLACE INTO admins (telegram_id, username) VALUES (?, ?)
        """, (telegram_id, username))
        await self.db.commit()
    
    async def is_admin(self, telegram_id: int) -> bool:
        async with self.db.execute("SELECT 1 FROM admins WHERE telegram_id = ?", (telegram_id,)) as cursor:
            row = await cursor.fetchone()
            return row is not None
    
    async def add_user(self, telegram_id: int, username: str, alias: str) -> bool:
        try:
            default_plan = await self.get_default_plan()
            await self.db.execute("""
                INSERT INTO users (telegram_id, username, alias, plan_id, storage_limit_mb)
                VALUES (?, ?, ?, ?, 4096)
            """, (telegram_id, username, alias, default_plan["id"]))
            await self.db.commit()
            return True
        except aiosqlite.IntegrityError:
            return False
    
    async def remove_user(self, alias: str) -> bool:
        cursor = await self.db.execute("SELECT id FROM users WHERE alias = ?", (alias,))
        row = await cursor.fetchone()
        if not row:
            return False
        user_id = row[0]
        await self.db.execute("DELETE FROM files WHERE user_id = ?", (user_id,))
        await self.db.execute("DELETE FROM jobs WHERE user_id = ?", (user_id,))
        await self.db.execute("DELETE FROM user_stats WHERE user_id = ?", (user_id,))
        await self.db.execute("DELETE FROM users WHERE id = ?", (user_id,))
        await self.db.commit()
        return True
    
    async def get_user_by_alias(self, alias: str) -> Optional[Dict[str, Any]]:
        async with self.db.execute("""
            SELECT u.*, p.name as plan_name, p.max_compressions_monthly, p.max_video_conversions_monthly
            FROM users u
            LEFT JOIN plans p ON u.plan_id = p.id
            WHERE u.alias = ?
        """, (alias,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None
    
    async def get_user_by_telegram_id(self, telegram_id: int) -> Optional[Dict[str, Any]]:
        async with self.db.execute("""
            SELECT u.*, p.name as plan_name, p.max_compressions_monthly, p.max_video_conversions_monthly
            FROM users u
            LEFT JOIN plans p ON u.plan_id = p.id
            WHERE u.telegram_id = ? AND u.is_active = 1
        """, (telegram_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None
    
    async def get_user_by_telegram_id_or_username(self, telegram_id: int, username: str) -> Optional[Dict[str, Any]]:
        clean_username = username.lstrip("@")
        async with self.db.execute("""
            SELECT u.*, p.name as plan_name, p.max_compressions_monthly, p.max_video_conversions_monthly
            FROM users u
            LEFT JOIN plans p ON u.plan_id = p.id
            WHERE (u.telegram_id = ? OR LOWER(u.alias) = LOWER(?)) AND u.is_active = 1
        """, (telegram_id, clean_username)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None
    
    async def get_all_users(self) -> List[Dict[str, Any]]:
        users = []
        async with self.db.execute("""
            SELECT u.*, p.name as plan_name
            FROM users u
            LEFT JOIN plans p ON u.plan_id = p.id
            ORDER BY u.created_at DESC
        """) as cursor:
            async for row in cursor:
                users.append(dict(row))
        return users
    
    async def update_user_storage(self, user_id: int, size_bytes: int):
        await self.db.execute("""
            UPDATE users SET current_storage_mb = current_storage_mb + ?
            WHERE id = ?
        """, (size_bytes // (1024 * 1024), user_id))
        await self.db.commit()
    
    async def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        async with self.db.execute("""
            SELECT u.*, p.name as plan_name, p.max_compressions_monthly, p.max_video_conversions_monthly
            FROM users u
            LEFT JOIN plans p ON u.plan_id = p.id
            WHERE u.id = ?
        """, (user_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None
    
    async def remove_user_by_id(self, user_id: int) -> bool:
        await self.db.execute("DELETE FROM files WHERE user_id = ?", (user_id,))
        await self.db.execute("DELETE FROM jobs WHERE user_id = ?", (user_id,))
        await self.db.execute("DELETE FROM user_stats WHERE user_id = ?", (user_id,))
        await self.db.execute("DELETE FROM users WHERE id = ?", (user_id,))
        await self.db.commit()
        return True
    
    async def set_user_storage_limit(self, alias: str, limit_mb: int) -> bool:
        await self.db.execute("""
            UPDATE users SET storage_limit_mb = ? WHERE alias = ?
        """, (limit_mb, alias))
        await self.db.commit()
        return True
    
    async def set_user_storage_limit_by_id(self, user_id: int, limit_mb: int) -> bool:
        await self.db.execute("""
            UPDATE users SET storage_limit_mb = ? WHERE id = ?
        """, (limit_mb, user_id))
        await self.db.commit()
        return True
    
    async def assign_plan(self, alias: str, plan_name: str) -> bool:
        async with self.db.execute("SELECT id FROM plans WHERE name = ?", (plan_name,)) as cursor:
            plan = await cursor.fetchone()
        if not plan:
            return False
        await self.db.execute("""
            UPDATE users SET plan_id = ? WHERE alias = ?
        """, (plan[0], alias))
        await self.db.commit()
        return True
    
    async def assign_plan_by_id(self, user_id: int, plan_id: int) -> bool:
        await self.db.execute("""
            UPDATE users SET plan_id = ? WHERE id = ?
        """, (plan_id, user_id))
        await self.db.commit()
        return True
    
    async def get_default_plan(self) -> Optional[Dict[str, Any]]:
        async with self.db.execute("SELECT * FROM plans WHERE is_default = 1") as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None
    
    async def get_all_plans(self) -> List[Dict[str, Any]]:
        plans = []
        async with self.db.execute("SELECT * FROM plans") as cursor:
            async for row in cursor:
                plans.append(dict(row))
        return plans
    
    async def get_plan_by_id(self, plan_id: int) -> Optional[Dict[str, Any]]:
        async with self.db.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None
    
    async def add_plan(self, name: str, max_compressions: int, max_videos: int) -> bool:
        try:
            await self.db.execute("""
                INSERT INTO plans (name, max_compressions_monthly, max_video_conversions_monthly)
                VALUES (?, ?, ?)
            """, (name, max_compressions, max_videos))
            await self.db.commit()
            return True
        except aiosqlite.IntegrityError:
            return False
    
    async def update_plan(self, name: str, max_compressions: int, max_videos: int) -> bool:
        await self.db.execute("""
            UPDATE plans SET max_compressions_monthly = ?, max_video_conversions_monthly = ?
            WHERE name = ?
        """, (max_compressions, max_videos, name))
        await self.db.commit()
        return True
    
    async def delete_plan(self, name: str) -> bool:
        if name == "Unlimited":
            return False
        async with self.db.execute("SELECT id FROM plans WHERE name = ? AND is_default = 1", (name,)) as cursor:
            if await cursor.fetchone():
                return False
        await self.db.execute("DELETE FROM plans WHERE name = ?", (name,))
        await self.db.commit()
        return True
    
    async def update_plan_by_id(self, plan_id: int, max_compressions: int, max_videos: int) -> bool:
        await self.db.execute("""
            UPDATE plans SET max_compressions_monthly = ?, max_video_conversions_monthly = ?
            WHERE id = ?
        """, (max_compressions, max_videos, plan_id))
        await self.db.commit()
        return True
    
    async def delete_plan_by_id(self, plan_id: int) -> bool:
        await self.db.execute("DELETE FROM plans WHERE id = ?", (plan_id,))
        await self.db.commit()
        return True
    
    async def add_file(self, user_id: int, filename: str, filepath: str, size_bytes: int, is_video: bool = False) -> int:
        cursor = await self.db.execute("""
            INSERT INTO files (user_id, filename, filepath, size_bytes, is_video)
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, filename, filepath, size_bytes, is_video))
        await self.db.commit()
        return cursor.lastrowid
    
    async def get_user_files(self, user_id: int) -> List[Dict[str, Any]]:
        files = []
        async with self.db.execute("""
            SELECT * FROM files WHERE user_id = ? ORDER BY created_at DESC
        """, (user_id,)) as cursor:
            async for row in cursor:
                files.append(dict(row))
        return files
    
    async def get_file_by_name(self, user_id: int, filename: str) -> Optional[Dict[str, Any]]:
        async with self.db.execute("""
            SELECT * FROM files WHERE user_id = ? AND filename = ?
        """, (user_id, filename)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None
    
    async def get_file_by_id(self, file_id: int) -> Optional[Dict[str, Any]]:
        async with self.db.execute("SELECT * FROM files WHERE id = ?", (file_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None
    
    async def update_file_path(self, file_id: int, new_filepath: str, new_size: int):
        await self.db.execute(
            "UPDATE files SET filepath = ?, size_bytes = ? WHERE id = ?",
            (new_filepath, new_size, file_id)
        )
        await self.db.commit()
    
    async def delete_file(self, file_id: int) -> Optional[Dict[str, Any]]:
        async with self.db.execute("SELECT * FROM files WHERE id = ?", (file_id,)) as cursor:
            row = await cursor.fetchone()
        if row:
            await self.db.execute("DELETE FROM files WHERE id = ?", (file_id,))
            await self.db.commit()
            return dict(row)
        return None
    
    async def get_old_files(self, days: int = 3) -> List[Dict[str, Any]]:
        files = []
        async with self.db.execute("""
            SELECT f.*, u.telegram_id FROM files f
            JOIN users u ON f.user_id = u.id
            WHERE f.created_at < datetime('now', '-' || ? || ' days')
        """, (days,)) as cursor:
            async for row in cursor:
                files.append(dict(row))
        return files
    
    async def add_job(self, user_id: int, job_type: str, input_file: str, output_file: str = None) -> int:
        async with self.db.execute("SELECT COUNT(*) FROM jobs WHERE status = 'pending' AND job_type = ?", (job_type,)) as cursor:
            count = (await cursor.fetchone())[0]
        cursor = await self.db.execute("""
            INSERT INTO jobs (user_id, job_type, input_file, output_file, position, status)
            VALUES (?, ?, ?, ?, ?, 'pending')
        """, (user_id, job_type, input_file, output_file, count + 1))
        await self.db.commit()
        return cursor.lastrowid
    
    async def get_user_jobs(self, user_id: int) -> List[Dict[str, Any]]:
        jobs = []
        async with self.db.execute("""
            SELECT * FROM jobs WHERE user_id = ? ORDER BY created_at DESC LIMIT 10
        """, (user_id,)) as cursor:
            async for row in cursor:
                jobs.append(dict(row))
        return jobs
    
    async def get_pending_jobs(self, job_type: str) -> List[Dict[str, Any]]:
        jobs = []
        async with self.db.execute("""
            SELECT j.*, u.telegram_id FROM jobs j
            JOIN users u ON j.user_id = u.id
            WHERE j.status = 'pending' AND j.job_type = ?
            ORDER BY j.position
        """, (job_type,)) as cursor:
            async for row in cursor:
                jobs.append(dict(row))
        return jobs
    
    async def update_job_status(self, job_id: int, status: str, output_file: str = None):
        if status == "processing":
            await self.db.execute("""
                UPDATE jobs SET status = ?, started_at = CURRENT_TIMESTAMP WHERE id = ?
            """, (status, job_id))
        elif status == "completed":
            await self.db.execute("""
                UPDATE jobs SET status = ?, completed_at = CURRENT_TIMESTAMP, output_file = ? WHERE id = ?
            """, (status, output_file, job_id))
        else:
            await self.db.execute("""
                UPDATE jobs SET status = ? WHERE id = ?
            """, (status, job_id))
        await self.db.commit()
    
    async def delete_job(self, job_id: int) -> bool:
        await self.db.execute("DELETE FROM jobs WHERE id = ? AND status = 'pending'", (job_id,))
        await self.db.commit()
        return True
    
    async def get_user_stats(self, user_id: int, month_year: str = None) -> Dict[str, Any]:
        if not month_year:
            month_year = datetime.now().strftime("%Y-%m")
        async with self.db.execute("""
            SELECT * FROM user_stats WHERE user_id = ? AND month_year = ?
        """, (user_id, month_year)) as cursor:
            row = await cursor.fetchone()
            if row:
                return dict(row)
        return {
            "user_id": user_id,
            "month_year": month_year,
            "compressions_count": 0,
            "video_conversions_count": 0
        }
    
    async def increment_stat(self, user_id: int, stat_type: str, month_year: str = None):
        if not month_year:
            month_year = datetime.now().strftime("%Y-%m")
        if stat_type == "compression":
            await self.db.execute("""
                INSERT INTO user_stats (user_id, month_year, compressions_count)
                VALUES (?, ?, 1)
                ON CONFLICT(user_id, month_year) DO UPDATE SET
                compressions_count = compressions_count + 1
            """, (user_id, month_year))
        elif stat_type == "video":
            await self.db.execute("""
                INSERT INTO user_stats (user_id, month_year, video_conversions_count)
                VALUES (?, ?, 1)
                ON CONFLICT(user_id, month_year) DO UPDATE SET
                video_conversions_count = video_conversions_count + 1
            """, (user_id, month_year))
        await self.db.commit()
    
    async def reset_monthly_stats(self):
        month_year = datetime.now().strftime("%Y-%m")
        await self.db.execute("""
            DELETE FROM user_stats WHERE month_year != ?
        """, (month_year,))
        await self.db.commit()

db = Database()

async def get_db() -> Database:
    return db
