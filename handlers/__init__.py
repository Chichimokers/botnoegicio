"""
Handlers __init__.py
"""
from handlers.admin import (
    admin_command,
    admin_callback,
    adduser_command,
    removeuser_command,
    listusers_command,
    setstorage_command,
    assignplan_command,
    plans_command,
    addplan_command,
    editplan_command,
    deleteplan_command,
    userinfo_command
)

from handlers.user import (
    start_command,
    menu_files,
    menu_usage,
    menu_compress,
    menu_convert,
    menu_jobs,
    menu_help,
    menu_main_callback,
    files_command,
    usage_command,
    compress_command,
    convert_command,
    delete_command,
    download_command,
    myjobs_command
)

from handlers.files import (
    handle_document,
    handle_video,
    handle_photo
)

__all__ = [
    "admin_command",
    "admin_callback",
    "adduser_command",
    "removeuser_command",
    "listusers_command",
    "setstorage_command",
    "assignplan_command",
    "plans_command",
    "addplan_command",
    "editplan_command",
    "deleteplan_command",
    "userinfo_command",
    "start_command",
    "menu_files",
    "menu_usage",
    "menu_compress",
    "menu_convert",
    "menu_jobs",
    "menu_help",
    "menu_main_callback",
    "files_command",
    "usage_command",
    "compress_command",
    "convert_command",
    "delete_command",
    "download_command",
    "myjobs_command",
    "handle_document",
    "handle_video",
    "handle_photo"
]
