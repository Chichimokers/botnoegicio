"""
Botones inline para menús del bot
"""
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

def get_main_menu_keyboard(is_admin: bool = False) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("📁 Mis Archivos", callback_data="action_files"),
            InlineKeyboardButton("📊 Mi Uso", callback_data="action_usage"),
        ],
        [
            InlineKeyboardButton("📦 Comprimir", callback_data="action_compress"),
            InlineKeyboardButton("🎬 Convertir Video", callback_data="action_convert"),
        ],
        [
            InlineKeyboardButton("📋 Mis Trabajos", callback_data="action_jobs"),
            InlineKeyboardButton("❓ Ayuda", callback_data="action_help"),
        ],
        [
            InlineKeyboardButton("📤 Subir Archivo", callback_data="action_upload"),
        ],
    ]
    if is_admin:
        keyboard.insert(0, [
            InlineKeyboardButton("⚙️ Panel Admin", callback_data="action_admin"),
        ])
    return InlineKeyboardMarkup(keyboard)

def get_admin_menu_keyboard() -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("👥 Gestión Usuarios", callback_data="admin_users"),
            InlineKeyboardButton("📋 Gestión Planes", callback_data="admin_plans"),
        ],
        [
            InlineKeyboardButton("📊 Estadísticas", callback_data="admin_stats"),
        ],
        [
            InlineKeyboardButton("◀️ Volver al Menú", callback_data="back_main"),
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
            InlineKeyboardButton("📋 Ver Todos", callback_data="admin_listusers"),
            InlineKeyboardButton("💾 Ajustar Storage", callback_data="admin_setstorage"),
        ],
        [
            InlineKeyboardButton("👤 Info Usuario", callback_data="admin_userinfo"),
        ],
        [
            InlineKeyboardButton("◀️ Volver", callback_data="back_admin"),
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
            InlineKeyboardButton("◀️ Volver", callback_data="back_admin"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)

def get_back_main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("◀️ Menú Principal", callback_data="back_main")
    ]])

def get_back_admin_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("◀️ Panel Admin", callback_data="back_admin")
    ]])

def get_cancel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("❌ Cancelar", callback_data="back_main")
    ]])

def get_plans_list_keyboard(action: str = "assign") -> InlineKeyboardMarkup:
    keyboard = [
        [InlineKeyboardButton("🥉 Free (3 comp, 1 video)", callback_data=f"plan_free")],
        [InlineKeyboardButton("🥈 Basic (10 comp, 5 videos)", callback_data=f"plan_basic")],
        [InlineKeyboardButton("🥇 Pro (30 comp, 15 videos)", callback_data=f"plan_pro")],
        [InlineKeyboardButton("🏆 Premium (100 comp, 50 videos)", callback_data=f"plan_premium")],
        [InlineKeyboardButton("♾️ Unlimited", callback_data=f"plan_unlimited")],
        [InlineKeyboardButton("◀️ Cancelar", callback_data="back_admin")],
    ]
    return InlineKeyboardMarkup(keyboard)

def get_quality_keyboard(filename: str) -> InlineKeyboardMarkup:
    keyboard = [
        [InlineKeyboardButton("📺 480p (Más pequeño)", callback_data=f"vid_480p_{filename}")],
        [InlineKeyboardButton("📺 720p (Mejor calidad)", callback_data=f"vid_720p_{filename}")],
        [InlineKeyboardButton("◀️ Cancelar", callback_data="action_files")],
    ]
    return InlineKeyboardMarkup(keyboard)

def get_file_keyboard(filename: str, is_video: bool = False) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("📥 Descargar", callback_data=f"file_download_{filename}"),
            InlineKeyboardButton("🗑️ Eliminar", callback_data=f"file_delete_{filename}"),
        ],
    ]
    if is_video:
        keyboard.append([
            InlineKeyboardButton("🎬 Convertir", callback_data=f"file_convert_{filename}"),
        ])
    else:
        keyboard.append([
            InlineKeyboardButton("📦 Comprimir", callback_data=f"file_compress_{filename}"),
        ])
    keyboard.append([
        InlineKeyboardButton("◀️ Volver", callback_data="action_files"),
    ])
    return InlineKeyboardMarkup(keyboard)

def get_confirm_keyboard(action: str, data: str) -> InlineKeyboardMarkup:
    keyboard = [
        [
            InlineKeyboardButton("✅ Sí", callback_data=f"confirm_{action}_{data}"),
            InlineKeyboardButton("❌ No", callback_data=f"cancel_{action}_{data}"),
        ],
    ]
    return InlineKeyboardMarkup(keyboard)

def get_jobs_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("◀️ Volver al Menú", callback_data="back_main")
    ]])

def get_input_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("📤 Enviar Archivo", callback_data="action_upload"),
    ]])
