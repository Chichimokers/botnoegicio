"""
Handlers para comandos de admin
"""
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from config import ADMIN_ID
from database import db
from keyboards.inline import (
    get_admin_menu_keyboard,
    get_user_management_keyboard,
    get_plan_management_keyboard,
    get_plans_list_keyboard,
    get_back_keyboard,
    get_confirm_keyboard
)
from utils.helpers import format_mb, format_bytes, validate_alias

logger = logging.getLogger(__name__)

async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador puede usar este comando.")
        return
    
    await db.add_admin(user.id, user.username or user.first_name)
    
    text = (
        "⚙️ Panel de Administración\n\n"
        "Selecciona una opción:"
    )
    
    await update.message.reply_text(text, reply_markup=get_admin_menu_keyboard())

async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    if user.id != ADMIN_ID:
        await query.edit_message_text("⛔ Solo el administrador.")
        return
    
    data = query.data
    
    if data == "menu_admin":
        text = "⚙️ Panel de Administración\n\nSelecciona una opción:"
        await query.edit_message_text(text, reply_markup=get_admin_menu_keyboard())
    
    elif data == "admin_users":
        text = "👥 Gestión de Usuarios\n\nSelecciona una opción:"
        await query.edit_message_text(text, reply_markup=get_user_management_keyboard())
    
    elif data == "admin_plans":
        text = "📋 Gestión de Planes\n\nSelecciona una opción:"
        await query.edit_message_text(text, reply_markup=get_plan_management_keyboard())
    
    elif data == "admin_back":
        text = "⚙️ Panel de Administración\n\nSelecciona una opción:"
        await query.edit_message_text(text, reply_markup=get_admin_menu_keyboard())
    
    elif data == "admin_listusers":
        await list_users_callback(query)
    
    elif data == "admin_adduser":
        await query.edit_message_text(
            "➕ Agregar Usuario\n\n"
            "Usa el comando:\n"
            "/adduser <alias>\n\n"
            "Ejemplo: /adduser juanito",
            reply_markup=get_back_keyboard("admin_users")
        )
    
    elif data == "admin_removeuser":
        await query.edit_message_text(
            "➖ Eliminar Usuario\n\n"
            "Usa el comando:\n"
            "/removeuser <alias>\n\n"
            "Ejemplo: /removeuser juanito",
            reply_markup=get_back_keyboard("admin_users")
        )
    
    elif data == "admin_setstorage":
        await query.edit_message_text(
            "💾 Ajustar Storage\n\n"
            "Usa el comando:\n"
            "/setstorage <alias> <MB>\n\n"
            "Ejemplo: /setstorage juanito 8192",
            reply_markup=get_back_keyboard("admin_users")
        )
    
    elif data == "admin_viewplans":
        await view_plans_callback(query)
    
    elif data == "admin_createplan":
        await query.edit_message_text(
            "➕ Crear Plan\n\n"
            "Usa el comando:\n"
            "/addplan <nombre> <compresiones> <videos>\n\n"
            "Ejemplo: /addplan VIP 200 100",
            reply_markup=get_back_keyboard("admin_plans")
        )
    
    elif data == "admin_editplan":
        await query.edit_message_text(
            "✏️ Editar Plan\n\n"
            "Usa el comando:\n"
            "/editplan <nombre> <compresiones> <videos>\n\n"
            "Ejemplo: /editplan Basic 15 10",
            reply_markup=get_back_keyboard("admin_plans")
        )
    
    elif data == "admin_deleteplan":
        await query.edit_message_text(
            "🗑️ Eliminar Plan\n\n"
            "Usa el comando:\n"
            "/deleteplan <nombre>\n\n"
            "Nota: No puedes eliminar el plan Unlimited",
            reply_markup=get_back_keyboard("admin_plans")
        )
    
    elif data == "admin_assignplan":
        plans = await db.get_all_plans()
        await query.edit_message_text(
            "🎯 Asignar Plan\n\n"
            "Selecciona el plan a asignar:",
            reply_markup=get_plans_list_keyboard(plans, "assign_")
        )
    
    elif data.startswith("assign_"):
        plan_name = data.replace("assign_", "")
        context.user_data["pending_plan_assign"] = plan_name
        await query.edit_message_text(
            f"🎯 Plan: {plan_name}\n\n"
            "Ahora usa:\n"
            "/assignplan <alias> <plan>\n\n"
            "Ejemplo: /assignplan juanito " + plan_name,
            reply_markup=get_back_keyboard("admin_plans")
        )

async def list_users_callback(query):
    users = await db.get_all_users()
    
    if not users:
        text = "👥 No hay usuarios registrados."
    else:
        text = "👥 Usuarios registrados:\n\n"
        for user in users:
            status = "✅" if user["is_active"] else "❌"
            text += f"{status} {user['alias']}\n"
            text += f"   Plan: {user['plan_name']}\n"
            text += f"   Storage: {format_mb(user['current_storage_mb'])} / {format_mb(user['storage_limit_mb'])}\n\n"
    
    keyboard = [[InlineKeyboardButton("◀️ Volver", callback_data="admin_users")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def view_plans_callback(query):
    plans = await db.get_all_plans()
    
    text = "📋 Planes disponibles:\n\n"
    for plan in plans:
        default = " (default)" if plan["is_default"] else ""
        comp = "∞" if plan["max_compressions_monthly"] == 0 else plan["max_compressions_monthly"]
        vid = "∞" if plan["max_video_conversions_monthly"] == 0 else plan["max_video_conversions_monthly"]
        text += f"• {plan['name']}{default}\n"
        text += f"  Compresiones: {comp}/mes | Videos: {vid}/mes\n\n"
    
    keyboard = [[InlineKeyboardButton("◀️ Volver", callback_data="admin_plans")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def adduser_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if not context.args:
        await update.message.reply_text(
            "➕ Agregar Usuario\n\n"
            "Uso: /adduser <alias>\n\n"
            "Ejemplo: /adduser juanito"
        )
        return
    
    alias = context.args[0].lower()
    
    if not validate_alias(alias):
        await update.message.reply_text("❌ Alias inválido. Solo letras, números y guiones bajos (2-30 caracteres).")
        return
    
    telegram_id = user.id
    username = None
    
    if len(context.args) > 1:
        try:
            telegram_id = int(context.args[1])
        except ValueError:
            pass
    
    success = await db.add_user(telegram_id, username, alias)
    
    if success:
        await update.message.reply_text(f"✅ Usuario '{alias}' agregado correctamente.\n\n"
                                        f"ID: {telegram_id}\n"
                                        f"Plan: Free (default)\n"
                                        f"Storage: 4GB")
    else:
        await update.message.reply_text(f"❌ El alias '{alias}' ya existe o el usuario ya está registrado.")

async def removeuser_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if not context.args:
        await update.message.reply_text("➖ Eliminar Usuario\n\nUso: /removeuser <alias>")
        return
    
    alias = context.args[0].lower()
    success = await db.remove_user(alias)
    
    if success:
        await update.message.reply_text(f"✅ Usuario '{alias}' eliminado.")
    else:
        await update.message.reply_text(f"❌ No se encontró el usuario: {alias}")

async def listusers_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    users = await db.get_all_users()
    
    if not users:
        await update.message.reply_text("👥 No hay usuarios registrados.")
        return
    
    text = "👥 Usuarios registrados:\n\n"
    for u in users:
        status = "✅" if u["is_active"] else "❌"
        text += f"{status} {u['alias']}\n"
        text += f"   Plan: {u['plan_name']}\n"
        text += f"   Storage: {format_mb(u['current_storage_mb'])} / {format_mb(u['storage_limit_mb'])}\n\n"
    
    await update.message.reply_text(text)

async def setstorage_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if len(context.args) < 2:
        await update.message.reply_text("💾 Ajustar Storage\n\nUso: /setstorage <alias> <MB>")
        return
    
    alias = context.args[0].lower()
    
    try:
        limit_mb = int(context.args[1])
    except ValueError:
        await update.message.reply_text("❌ Límite inválido. Usa un número.")
        return
    
    if limit_mb < 1 or limit_mb > 102400:
        await update.message.reply_text("❌ Límite fuera de rango (1-102400 MB).")
        return
    
    db_user = await db.get_user_by_alias(alias)
    if not db_user:
        await update.message.reply_text(f"❌ No se encontró: {alias}")
        return
    
    await db.set_user_storage_limit(alias, limit_mb)
    await update.message.reply_text(f"✅ Storage de '{alias}' actualizado a {format_mb(limit_mb)}")

async def assignplan_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if len(context.args) < 2:
        await update.message.reply_text("🎯 Asignar Plan\n\nUso: /assignplan <alias> <plan>")
        return
    
    alias = context.args[0].lower()
    plan_name = context.args[1]
    
    success = await db.assign_plan(alias, plan_name)
    
    if success:
        await update.message.reply_text(f"✅ Plan '{plan_name}' asignado a '{alias}'.")
    else:
        await update.message.reply_text(f"❌ Plan '{plan_name}' no encontrado.")

async def plans_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    plans = await db.get_all_plans()
    
    text = "📋 Planes disponibles:\n\n"
    for plan in plans:
        default = " (default)" if plan["is_default"] else ""
        comp = "∞" if plan["max_compressions_monthly"] == 0 else plan["max_compressions_monthly"]
        vid = "∞" if plan["max_video_conversions_monthly"] == 0 else plan["max_video_conversions_monthly"]
        text += f"• {plan['name']}{default}\n"
        text += f"  Compresiones: {comp}/mes | Videos: {vid}/mes\n\n"
    
    await update.message.reply_text(text)

async def addplan_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if len(context.args) < 3:
        await update.message.reply_text(
            "➕ Crear Plan\n\n"
            "Uso: /addplan <nombre> <compresiones> <videos>\n\n"
            "Ejemplo: /addplan VIP 200 100\n\n"
            "Usa 0 para límite ilimitado."
        )
        return
    
    name = context.args[0]
    
    try:
        compressions = int(context.args[1])
        videos = int(context.args[2])
    except ValueError:
        await update.message.reply_text("❌ Número inválido.")
        return
    
    success = await db.add_plan(name, compressions, videos)
    
    if success:
        await update.message.reply_text(f"✅ Plan '{name}' creado.")
    else:
        await update.message.reply_text(f"❌ El plan '{name}' ya existe.")

async def editplan_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if len(context.args) < 3:
        await update.message.reply_text(
            "✏️ Editar Plan\n\n"
            "Uso: /editplan <nombre> <compresiones> <videos>"
        )
        return
    
    name = context.args[0]
    
    try:
        compressions = int(context.args[1])
        videos = int(context.args[2])
    except ValueError:
        await update.message.reply_text("❌ Número inválido.")
        return
    
    success = await db.update_plan(name, compressions, videos)
    
    if success:
        await update.message.reply_text(f"✅ Plan '{name}' actualizado.")
    else:
        await update.message.reply_text(f"❌ Plan '{name}' no encontrado.")

async def deleteplan_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if not context.args:
        await update.message.reply_text("🗑️ Eliminar Plan\n\nUso: /deleteplan <nombre>")
        return
    
    name = context.args[0]
    
    if name == "Unlimited":
        await update.message.reply_text("❌ No puedes eliminar el plan Unlimited.")
        return
    
    success = await db.delete_plan(name)
    
    if success:
        await update.message.reply_text(f"✅ Plan '{name}' eliminado.")
    else:
        await update.message.reply_text(f"❌ No se puede eliminar '{name}' (no existe o es default).")

async def userinfo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if not context.args:
        await update.message.reply_text("📊 Info de Usuario\n\nUso: /userinfo <alias>")
        return
    
    alias = context.args[0].lower()
    db_user = await db.get_user_by_alias(alias)
    
    if not db_user:
        await update.message.reply_text(f"❌ No se encontró: {alias}")
        return
    
    stats = await db.get_user_stats(db_user["id"])
    files = await db.get_user_files(db_user["id"])
    
    text = (
        f"📊 Usuario: {db_user['alias']}\n\n"
        f"Telegram ID: {db_user['telegram_id']}\n"
        f"Plan: {db_user['plan_name']}\n"
        f"Storage: {format_mb(db_user['current_storage_mb'])} / {format_mb(db_user['storage_limit_mb'])}\n"
        f"Estado: {'Activo' if db_user['is_active'] else 'Inactivo'}\n\n"
        f"Este mes:\n"
        f"  Compresiones: {stats['compressions_count']} / {db_user['max_compressions_monthly']}\n"
        f"  Videos: {stats['video_conversions_count']} / {db_user['max_video_conversions_monthly']}\n\n"
        f"Archivos: {len(files)}"
    )
    
    await update.message.reply_text(text)
