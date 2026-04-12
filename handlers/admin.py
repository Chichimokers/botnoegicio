"""
Handlers para comandos de admin con botones
"""
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler

from config import ADMIN_ID
from database import db
from keyboards.inline import (
    get_admin_menu_keyboard,
    get_user_management_keyboard,
    get_plan_management_keyboard,
    get_back_admin_keyboard,
    get_back_main_keyboard,
    get_confirm_keyboard
)
from utils.helpers import format_mb, format_bytes

logger = logging.getLogger(__name__)

(WAITING_ALIAS, WAITING_PLAN, WAITING_USER, WAITING_STORAGE, WAITING_COMPRESSIONS, WAITING_VIDEOS) = range(6)

async def show_admin_menu(query, admin_id: int = None):
    text = "⚙️ Panel de Administración\n\nSelecciona una opción:"
    await query.edit_message_text(text, reply_markup=get_admin_menu_keyboard())

async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    if user.id != ADMIN_ID:
        await query.edit_message_text("⛔ Solo el administrador.")
        return
    
    data = query.data
    
    if data == "back_admin" or data == "action_admin":
        await show_admin_menu(query)
    
    elif data == "admin_users":
        text = "👥 Gestión de Usuarios\n\nSelecciona una opción:"
        await query.edit_message_text(text, reply_markup=get_user_management_keyboard())
    
    elif data == "admin_plans":
        text = "📋 Gestión de Planes\n\nSelecciona una opción:"
        await query.edit_message_text(text, reply_markup=get_plan_management_keyboard())
    
    elif data == "admin_stats":
        await show_stats(query)
    
    elif data == "admin_listusers":
        await show_all_users(query)
    
    elif data == "admin_adduser":
        context.user_data["waiting_action"] = "adduser"
        await query.edit_message_text(
            "➕ Agregar Usuario\n\n"
            "Escribe el alias del nuevo usuario:",
            reply_markup=get_back_admin_keyboard()
        )
        return WAITING_ALIAS
    
    elif data == "admin_removeuser":
        users = await db.get_all_users()
        if not users:
            await query.edit_message_text("👥 No hay usuarios.", reply_markup=get_back_admin_keyboard())
            return
        
        keyboard = []
        for u in users:
            keyboard.append([InlineKeyboardButton(
                f"❌ {u['alias']}",
                callback_data=f"deluser_{u['id']}"
            )])
        keyboard.append([InlineKeyboardButton("◀️ Volver", callback_data="back_admin")])
        
        await query.edit_message_text(
            "➖ Eliminar Usuario\n\nSelecciona el usuario a eliminar:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    elif data.startswith("deluser_"):
        user_id = int(data.replace("deluser_", ""))
        user_to_delete = None
        for u in await db.get_all_users():
            if u["id"] == user_id:
                user_to_delete = u
                break
        
        if user_to_delete:
            context.user_data["delete_user_id"] = user_id
            keyboard = [[
                InlineKeyboardButton("✅ Sí, eliminar", callback_data="confirm_delete"),
                InlineKeyboardButton("❌ No", callback_data="back_admin")
            ]]
            await query.edit_message_text(
                f"⚠️ ¿Eliminar a '{user_to_delete['alias']}'?\n\n"
                f"Esto borrará todos sus archivos.",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
    
    elif data == "confirm_delete":
        user_id = context.user_data.get("delete_user_id")
        if user_id:
            await db.remove_user_by_id(user_id)
            context.user_data.pop("delete_user_id", None)
        await query.edit_message_text("✅ Usuario eliminado.", reply_markup=get_user_management_keyboard())
    
    elif data == "admin_setstorage":
        users = await db.get_all_users()
        if not users:
            await query.edit_message_text("👥 No hay usuarios.", reply_markup=get_back_admin_keyboard())
            return
        
        keyboard = []
        for u in users:
            keyboard.append([InlineKeyboardButton(
                f"💾 {u['alias']} ({format_mb(u['current_storage_mb'])}/{format_mb(u['storage_limit_mb'])})",
                callback_data=f"setstor_{u['id']}"
            )])
        keyboard.append([InlineKeyboardButton("◀️ Volver", callback_data="back_admin")])
        
        await query.edit_message_text(
            "💾 Ajustar Storage\n\nSelecciona el usuario:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    elif data.startswith("setstor_"):
        user_id = int(data.replace("setstor_", ""))
        context.user_data["storage_user_id"] = user_id
        
        keyboard = []
        for mb in [2048, 4096, 8192, 16384, 51200]:
            keyboard.append([InlineKeyboardButton(
                f"{format_mb(mb)}",
                callback_data=f"storval_{mb}"
            )])
        keyboard.append([InlineKeyboardButton("◀️ Cancelar", callback_data="back_admin")])
        
        await query.edit_message_text(
            "💾 Selecciona el nuevo límite:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    elif data.startswith("storval_"):
        new_limit = int(data.replace("storval_", ""))
        user_id = context.user_data.get("storage_user_id")
        
        if user_id:
            await db.set_user_storage_limit_by_id(user_id, new_limit)
            context.user_data.pop("storage_user_id", None)
        
        await query.edit_message_text(
            f"✅ Storage actualizado a {format_mb(new_limit)}",
            reply_markup=get_user_management_keyboard()
        )
    
    elif data == "admin_userinfo":
        users = await db.get_all_users()
        if not users:
            await query.edit_message_text("👥 No hay usuarios.", reply_markup=get_back_admin_keyboard())
            return
        
        keyboard = []
        for u in users:
            keyboard.append([InlineKeyboardButton(
                f"👤 {u['alias']}",
                callback_data=f"userinf_{u['id']}"
            )])
        keyboard.append([InlineKeyboardButton("◀️ Volver", callback_data="back_admin")])
        
        await query.edit_message_text(
            "👤 Info de Usuario\n\nSelecciona el usuario:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    elif data.startswith("userinf_"):
        user_id = int(data.replace("userinf_", ""))
        db_user = await db.get_user_by_id(user_id)
        
        if db_user:
            stats = await db.get_user_stats(db_user["id"])
            files = await db.get_user_files(db_user["id"])
            
            text = (
                f"👤 {db_user['alias']}\n\n"
                f"ID Telegram: {db_user['telegram_id']}\n"
                f"Plan: {db_user['plan_name']}\n"
                f"Storage: {format_mb(db_user['current_storage_mb'])} / {format_mb(db_user['storage_limit_mb'])}\n"
                f"Archivos: {len(files)}\n\n"
                f"📊 Este mes:\n"
                f"📦 Compresiones: {stats['compressions_count']}\n"
                f"🎬 Videos: {stats['video_conversions_count']}"
            )
        else:
            text = "❌ Usuario no encontrado."
        
        await query.edit_message_text(text, reply_markup=get_back_admin_keyboard())
    
    elif data == "admin_viewplans":
        await show_plans(query)
    
    elif data == "admin_createplan":
        context.user_data["waiting_action"] = "createplan"
        await query.edit_message_text(
            "➕ Crear Plan\n\n"
            "Escribe el nombre del nuevo plan:",
            reply_markup=get_back_admin_keyboard()
        )
        return WAITING_ALIAS
    
    elif data == "admin_editplan":
        plans = await db.get_all_plans()
        keyboard = []
        for p in plans:
            if p["name"] != "Unlimited":
                keyboard.append([InlineKeyboardButton(
                    f"✏️ {p['name']}",
                    callback_data=f"editplan_{p['id']}"
                )])
        keyboard.append([InlineKeyboardButton("◀️ Volver", callback_data="back_admin")])
        
        await query.edit_message_text(
            "✏️ Editar Plan\n\nSelecciona el plan:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    elif data.startswith("editplan_"):
        plan_id = int(data.replace("editplan_", ""))
        context.user_data["edit_plan_id"] = plan_id
        
        plans = await db.get_all_plans()
        plan = None
        for p in plans:
            if p["id"] == plan_id:
                plan = p
                break
        
        if plan:
            keyboard = []
            for mb in [3, 10, 30, 100, 0]:
                label = "∞" if mb == 0 else mb
                keyboard.append([InlineKeyboardButton(
                    f"📦 Compresiones: {label}",
                    callback_data=f"plcomp_{mb}"
                )])
            
            await query.edit_message_text(
                f"✏️ Plan: {plan['name']}\n\n"
                f"Configura compresiones mensuales:",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
    
    elif data.startswith("plcomp_"):
        comps = int(data.replace("plcomp_", ""))
        context.user_data["plan_comps"] = comps
        
        keyboard = []
        for mb in [1, 5, 15, 50, 0]:
            label = "∞" if mb == 0 else mb
            keyboard.append([InlineKeyboardButton(
                f"🎬 Videos: {label}",
                callback_data=f"plvid_{mb}"
            )])
        
        await query.edit_message_text(
            "Configura videos mensuales:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    elif data.startswith("plvid_"):
        videos = int(data.replace("plvid_", ""))
        plan_id = context.user_data.get("edit_plan_id")
        comps = context.user_data.get("plan_comps", 0)
        
        if plan_id:
            await db.update_plan_by_id(plan_id, comps, videos)
            context.user_data.pop("edit_plan_id", None)
            context.user_data.pop("plan_comps", None)
        
        await query.edit_message_text("✅ Plan actualizado.", reply_markup=get_plan_management_keyboard())
    
    elif data == "admin_deleteplan":
        plans = await db.get_all_plans()
        keyboard = []
        for p in plans:
            if p["name"] != "Unlimited" and not p["is_default"]:
                keyboard.append([InlineKeyboardButton(
                    f"🗑️ {p['name']}",
                    callback_data=f"delplan_{p['id']}"
                )])
        keyboard.append([InlineKeyboardButton("◀️ Volver", callback_data="back_admin")])
        
        await query.edit_message_text(
            "🗑️ Eliminar Plan\n\nSelecciona:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    elif data.startswith("delplan_"):
        plan_id = int(data.replace("delplan_", ""))
        await db.delete_plan_by_id(plan_id)
        await query.edit_message_text("✅ Plan eliminado.", reply_markup=get_plan_management_keyboard())
    
    elif data == "admin_assignplan":
        users = await db.get_all_users()
        if not users:
            await query.edit_message_text("👥 No hay usuarios.", reply_markup=get_back_admin_keyboard())
            return
        
        keyboard = []
        for u in users:
            keyboard.append([InlineKeyboardButton(
                f"👤 {u['alias']} ({u['plan_name']})",
                callback_data=f"seluser_{u['id']}"
            )])
        keyboard.append([InlineKeyboardButton("◀️ Cancelar", callback_data="back_admin")])
        
        await query.edit_message_text(
            "🎯 Asignar Plan\n\nSelecciona el usuario:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    elif data.startswith("seluser_"):
        user_id = int(data.replace("seluser_", ""))
        context.user_data["assign_user_id"] = user_id
        
        plans = await db.get_all_plans()
        keyboard = []
        for p in plans:
            keyboard.append([InlineKeyboardButton(
                f"📋 {p['name']}",
                callback_data=f"selplan_{p['id']}"
            )])
        keyboard.append([InlineKeyboardButton("◀️ Cancelar", callback_data="back_admin")])
        
        await query.edit_message_text(
            "🎯 Selecciona el plan:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    
    elif data.startswith("selplan_"):
        plan_id = int(data.replace("selplan_", ""))
        user_id = context.user_data.get("assign_user_id")
        
        if user_id:
            await db.assign_plan_by_id(user_id, plan_id)
            context.user_data.pop("assign_user_id", None)
        
        await query.edit_message_text("✅ Plan asignado.", reply_markup=get_plan_management_keyboard())
    
    return ConversationHandler.END

async def show_stats(query):
    users = await db.get_all_users()
    plans = await db.get_all_plans()
    
    total_users = len(users)
    total_storage = sum(u["current_storage_mb"] for u in users)
    
    text = (
        f"📊 Estadísticas Globales\n\n"
        f"👥 Usuarios: {total_users}\n"
        f"💾 Storage usado: {format_mb(total_storage)}\n"
        f"📋 Planes: {len(plans)}"
    )
    
    await query.edit_message_text(text, reply_markup=get_back_admin_keyboard())

async def show_all_users(query):
    users = await db.get_all_users()
    
    if not users:
        text = "👥 No hay usuarios."
    else:
        text = f"👥 Usuarios ({len(users)}):\n\n"
        for u in users:
            status = "✅" if u["is_active"] else "❌"
            text += f"{status} {u['alias']}\n"
            text += f"   📦 {u['plan_name']}\n"
            text += f"   💾 {format_mb(u['current_storage_mb'])} / {format_mb(u['storage_limit_mb'])}\n\n"
    
    await query.edit_message_text(text, reply_markup=get_back_admin_keyboard())

async def show_plans(query):
    plans = await db.get_all_plans()
    
    text = "📋 Planes:\n\n"
    for p in plans:
        default = " (default)" if p["is_default"] else ""
        comp = "∞" if p["max_compressions_monthly"] == 0 else p["max_compressions_monthly"]
        vid = "∞" if p["max_video_conversions_monthly"] == 0 else p["max_video_conversions_monthly"]
        text += f"• {p['name']}{default}\n"
        text += f"  📦 {comp}/mes | 🎬 {vid}/mes\n\n"
    
    await query.edit_message_text(text, reply_markup=get_back_admin_keyboard())

async def handle_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    action = context.user_data.get("waiting_action")
    
    user = update.effective_user
    if user.id != ADMIN_ID:
        return ConversationHandler.END
    
    if action == "adduser":
        if not text or len(text) < 2:
            await update.message.reply_text("❌ Alias inválido. Mínimo 2 caracteres.")
            return WAITING_ALIAS
        
        alias = text.lower().replace("@", "")
        success = await db.add_user(0, None, alias)
        
        if success:
            await update.message.reply_text(
                f"✅ Usuario '{alias}' agregado!\n\n"
                f"El usuario debe usar /registrar {alias}",
                reply_markup=get_admin_menu_keyboard()
            )
        else:
            await update.message.reply_text(f"❌ El alias '{alias}' ya existe.")
        
        context.user_data.pop("waiting_action", None)
    
    elif action == "createplan":
        if not text or len(text) < 2:
            await update.message.reply_text("❌ Nombre inválido.")
            return WAITING_ALIAS
        
        context.user_data["new_plan_name"] = text
        context.user_data["waiting_action"] = "plan_comps"
        
        await update.message.reply_text(
            f"📝 Plan: {text}\n\n"
            "Ingresa compresiones mensuales (0 = ilimitado):"
        )
        return WAITING_COMPRESSIONS
    
    elif action == "plan_comps":
        try:
            comps = int(text)
        except ValueError:
            await update.message.reply_text("❌ Número inválido.")
            return WAITING_COMPRESSIONS
        
        context.user_data["new_plan_comps"] = comps
        context.user_data["waiting_action"] = "plan_videos"
        
        await update.message.reply_text("Ingresa videos mensuales (0 = ilimitado):")
        return WAITING_VIDEOS
    
    elif action == "plan_videos":
        try:
            videos = int(text)
        except ValueError:
            await update.message.reply_text("❌ Número inválido.")
            return WAITING_VIDEOS
        
        name = context.user_data.get("new_plan_name", "Plan")
        comps = context.user_data.get("new_plan_comps", 0)
        
        await db.add_plan(name, comps, videos)
        
        context.user_data.pop("waiting_action", None)
        context.user_data.pop("new_plan_name", None)
        context.user_data.pop("new_plan_comps", None)
        
        await update.message.reply_text(
            f"✅ Plan '{name}' creado!",
            reply_markup=get_admin_menu_keyboard()
        )
    
    return ConversationHandler.END

async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    text = "⚙️ Panel de Administración\n\nSelecciona una opción:"
    await update.message.reply_text(text, reply_markup=get_admin_menu_keyboard())

async def adduser_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != ADMIN_ID:
        return
    await update.message.reply_text(
        "➕ Usa los botones del Panel Admin para agregar usuarios.",
        reply_markup=get_admin_menu_keyboard()
    )

adduser_command = admin_command
removeuser_command = admin_command
listusers_command = admin_command
setstorage_command = admin_command
assignplan_command = admin_command
plans_command = admin_command
addplan_command = admin_command
editplan_command = admin_command
deleteplan_command = admin_command
userinfo_command = admin_command
