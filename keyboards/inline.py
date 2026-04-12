"""
Botones inline para menús del bot
"""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

def get_main_menu_keyboard(is_admin: bool = False) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("📁 Mis Archivos", callback_data="menu_files"),
            InlineKeyboardButton("📊 Mi Uso", callback_data="menu_usage"),
        ],
        [
            InlineKeyboardButton("📦 Comprimir", callback_data="menu_compress"),
            InlineKeyboardButton("🎬 Convertir Video", callback_data="menu_convert"),
        ],
        [
            InlineKeyboardButton("📋 Mis Trabajos", callback_data="menu_jobs"),
            InlineKeyboardButton("❓ Ayuda", callback_data="menu_help"),
        ],
    ]
    if is_admin:
        keyboard.insert(0, [
            InlineKeyboardButton("⚙️ Panel Admin", callback_data="menu_admin"),
        ])
    return InlineKeyboardMarkup(keyboard)

def get_admin_menu_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("👥 Usuarios", callback_data="admin_users"),
            InlineKeyboardButton("📋 Planes", callback_data="admin_plans"),
        ],
        [
            InlineKeyboardButton("📊 Estadísticas", callback_data="admin_stats"),
        ],
        [
            InlineKeyboardButton("◀️ Volver", callback_data="menu_main"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)

def get_user_management_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("➕ Agregar Usuario", callback_data="admin_adduser"),
            InlineKeyboardButton("➖ Eliminar Usuario", callback_data="admin_removeuser"),
        ],
        [
            InlineKeyboardButton("📋 Ver Usuarios", callback_data="admin_listusers"),
            InlineKeyboardButton("💾 Ajustar Storage", callback_data="admin_setstorage"),
        ],
        [
            InlineKeyboardButton("◀️ Volver", callback_data="admin_back"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)

def get_plan_management_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("📋 Ver Planes", callback_data="admin_viewplans"),
            InlineKeyboardButton("➕ Crear Plan", callback_data="admin_createplan"),
        ],
        [
            InlineKeyboardButton("✏️ Editar Plan", callback_data="admin_editplan"),
            InlineKeyboardButton("🗑️ Eliminar Plan", callback_data="admin_deleteplan"),
        ],
        [
            InlineKeyboardButton("🎯 Asignar Plan", callback_data="admin_assignplan"),
        ],
        [
            InlineKeyboardButton("◀️ Volver", callback_data="admin_back"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)

def get_video_quality_keyboard(filename: str) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("📺 480p (Mejor compresión)", callback_data=f"convert_480p_{filename}"),
            InlineKeyboardButton("📺 720p (Mejor calidad)", callback_data=f"convert_720p_{filename}"),
        ],
        [
            InlineKeyboardButton("◀️ Cancelar", callback_data="menu_files"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)

def get_file_actions_keyboard(filename: str, is_video: bool = False) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("📥 Descargar", callback_data=f"download_{filename}"),
            InlineKeyboardButton("🗑️ Eliminar", callback_data=f"delete_{filename}"),
        ],
    ]
    if not is_video:
        keyboard.append([
            InlineKeyboardButton("📦 Comprimir", callback_data=f"compress_{filename}"),
        ])
    else:
        keyboard.append([
            InlineKeyboardButton("🎬 Convertir", callback_data=f"quality_{filename}"),
        ])
    keyboard.append([
        InlineKeyboardButton("◀️ Volver", callback_data="menu_files"),
    ])
    return InlineKeyboardMarkup(keyboard)

def get_jobs_keyboard(job_id: int, status: str) -> InlineKeyboardMarkup:
    keyboard = []
    if status == "pending":
        keyboard.append([
            InlineKeyboardButton("❌ Cancelar", callback_data=f"canceljob_{job_id}"),
        ])
    keyboard.append([
        InlineKeyboardButton("◀️ Volver", callback_data="menu_jobs"),
    ])
    return InlineKeyboardMarkup(keyboard)

def get_confirm_keyboard(action: str, item: str) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("✅ Sí", callback_data=f"confirm_{action}_{item}"),
            InlineKeyboardButton("❌ No", callback_data=f"cancel_{action}_{item}"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)

def get_back_keyboard(callback_data: str = "menu_main") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("◀️ Volver", callback_data=callback_data)
    ]])

def get_plans_list_keyboard(plans: list, action_prefix: str = "assign_") -> InlineKeyboardMarkup:
    keyboard = []
    for plan in plans:
        keyboard.append([
            InlineKeyboardButton(
                f"{plan['name']} (Comp: {plan['max_compressions_monthly']}, Vid: {plan['max_video_conversions_monthly']})",
                callback_data=f"{action_prefix}{plan['name']}"
            )
        ])
    keyboard.append([InlineKeyboardButton("◀️ Cancelar", callback_data="admin_back")])
    return InlineKeyboardMarkup(keyboard)
