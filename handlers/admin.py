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
    get_back_admin_keyboard,
    get_back_main_keyboard,
    get_confirm_keyboard
)
from utils.helpers import format_mb, format_bytes, validate_alias

logger = logging.getLogger(__name__)

async def show_admin_menu(query, admin_id):
    text = "⚙️ Panel de Administración\n\nSelecciona una opción:"
    await query.edit_message_text(text, reply_markup=get_admin_menu_keyboard())

async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    await db.add_admin(user.id, user.username or user.first_name)
    
    text = "⚙️ Panel de Administración\n\nSelecciona una opción:"
    await update.message.reply_text(text, reply_markup=get_admin_menu_keyboard())

async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    if user.id != ADMIN_ID:
        await query.edit_message_text("⛔ Solo el administrador.")
        return
    
    data = query.data
    
    if data == "back_admin" or data == "action_admin":
        await show_admin_menu(query, user.id)
    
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
        await query.edit_message_text(
            "➕ Agregar Usuario\n\n"
            "Escribe el comando:\n"
            "`/adduser alias`\n\n"
            "Ejemplo: /adduser juan",
            parse_mode="Markdown",
            reply_markup=get_back_admin_keyboard()
        )
    
    elif data == "admin_removeuser":
        await query.edit_message_text(
            "➖ Eliminar Usuario\n\n"
            "Escribe el comando:\n"
            "`/removeuser alias`",
            parse_mode="Markdown",
            reply_markup=get_back_admin_keyboard()
        )
    
    elif data == "admin_setstorage":
        await query.edit_message_text(
            "💾 Ajustar Storage\n\n"
            "Escribe el comando:\n"
            "`/setstorage alias MB`\n\n"
            "Ejemplo: /setstorage juan 8192",
            parse_mode="Markdown",
            reply_markup=get_back_admin_keyboard()
        )
    
    elif data == "admin_userinfo":
        await query.edit_message_text(
            "👤 Info de Usuario\n\n"
            "Escribe el comando:\n"
            "`/userinfo alias`",
            parse_mode="Markdown",
            reply_markup=get_back_admin_keyboard()
        )
    
    elif data == "admin_viewplans":
        await show_plans(query)
    
    elif data == "admin_createplan":
        await query.edit_message_text(
            "➕ Crear Plan\n\n"
            "Escribe el comando:\n"
            "`/addplan nombre compresiones videos`\n\n"
            "Ejemplo: /addplan VIP 200 100",
            parse_mode="Markdown",
            reply_markup=get_back_admin_keyboard()
        )
    
    elif data == "admin_editplan":
        await query.edit_message_text(
            "✏️ Editar Plan\n\n"
            "Escribe el comando:\n"
            "`/editplan nombre compresiones videos`",
            parse_mode="Markdown",
            reply_markup=get_back_admin_keyboard()
        )
    
    elif data == "admin_deleteplan":
        await query.edit_message_text(
            "🗑️ Eliminar Plan\n\n"
            "Escribe el comando:\n"
            "`/deleteplan nombre`",
            parse_mode="Markdown",
            reply_markup=get_back_admin_keyboard()
        )
    
    elif data == "admin_assignplan":
        await query.edit_message_text(
            "🎯 Asignar Plan\n\n"
            "Selecciona el plan:",
            reply_markup=get_plans_list_keyboard()
        )
    
    elif data.startswith("plan_"):
        plan_name = data.replace("plan_", "").capitalize()
        await query.edit_message_text(
            f"🎯 Plan: {plan_name}\n\n"
            "Escribe:\n"
            "`/assignplan alias " + plan_name + "`\n\n"
            "Ejemplo: /assignplan juan " + plan_name,
            parse_mode="Markdown",
            reply_markup=get_back_admin_keyboard()
        )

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

async def adduser_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if not context.args:
        await update.message.reply_text(
            "➕ Agregar Usuario\n\n"
            "Uso: /adduser alias\n\n"
            "Ejemplo: /adduser juan\n\n"
            "El usuario luego escribe /start para registrarse."
        )
        return
    
    alias = context.args[0].lower()
    if not validate_alias(alias):
        await update.message.reply_text("❌ Alias inválido. Solo letras, números y _ (2-30 chars)")
        return
    
    success = await db.add_user(0, None, alias)
    
    if success:
        await update.message.reply_text(
            f"✅ Usuario '{alias}' agregado!\n"
            f"Plan: Free\n"
            f"Storage: 4GB\n\n"
            f"El usuario debe escribir /start para registrarse.",
            reply_markup=get_back_main_keyboard()
        )
    else:
        await update.message.reply_text(f"❌ El usuario '{alias}' ya existe.")

async def removeuser_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if not context.args:
        await update.message.reply_text("➖ Uso: /removeuser alias")
        return
    
    alias = context.args[0].lower()
    success = await db.remove_user(alias)
    
    if success:
        await update.message.reply_text(f"✅ Usuario '{alias}' eliminado.", reply_markup=get_back_main_keyboard())
    else:
        await update.message.reply_text(f"❌ No encontrado: {alias}")

async def listusers_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    users = await db.get_all_users()
    
    if not users:
        await update.message.reply_text("👥 No hay usuarios.")
        return
    
    text = f"👥 Usuarios ({len(users)}):\n\n"
    for u in users:
        status = "✅" if u["is_active"] else "❌"
        text += f"{status} {u['alias']} - {u['plan_name']}\n"
    
    await update.message.reply_text(text, reply_markup=get_back_main_keyboard())

async def setstorage_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if len(context.args) < 2:
        await update.message.reply_text("💾 Uso: /setstorage alias MB")
        return
    
    alias = context.args[0].lower()
    try:
        limit_mb = int(context.args[1])
    except ValueError:
        await update.message.reply_text("❌ MB inválido")
        return
    
    await db.set_user_storage_limit(alias, limit_mb)
    await update.message.reply_text(
        f"✅ Storage de '{alias}' = {format_mb(limit_mb)}",
        reply_markup=get_back_main_keyboard()
    )

async def assignplan_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if len(context.args) < 2:
        await update.message.reply_text("🎯 Uso: /assignplan alias plan")
        return
    
    alias = context.args[0].lower()
    plan_name = context.args[1]
    
    success = await db.assign_plan(alias, plan_name)
    
    if success:
        await update.message.reply_text(f"✅ Plan '{plan_name}' asignado a '{alias}'", reply_markup=get_back_main_keyboard())
    else:
        await update.message.reply_text(f"❌ Plan '{plan_name}' no encontrado")

async def plans_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    plans = await db.get_all_plans()
    text = "📋 Planes:\n\n"
    for p in plans:
        default = " (default)" if p["is_default"] else ""
        comp = "∞" if p["max_compressions_monthly"] == 0 else p["max_compressions_monthly"]
        vid = "∞" if p["max_video_conversions_monthly"] == 0 else p["max_video_conversions_monthly"]
        text += f"• {p['name']}{default}\n  📦 {comp} | 🎬 {vid}\n\n"
    
    await update.message.reply_text(text, reply_markup=get_back_main_keyboard())

async def addplan_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if len(context.args) < 3:
        await update.message.reply_text("➕ Uso: /addplan nombre compresiones videos")
        return
    
    name = context.args[0]
    try:
        comp = int(context.args[1])
        vid = int(context.args[2])
    except ValueError:
        await update.message.reply_text("❌ Números inválidos")
        return
    
    success = await db.add_plan(name, comp, vid)
    
    if success:
        await update.message.reply_text(f"✅ Plan '{name}' creado", reply_markup=get_back_main_keyboard())
    else:
        await update.message.reply_text(f"❌ El plan '{name}' ya existe")

async def editplan_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if len(context.args) < 3:
        await update.message.reply_text("✏️ Uso: /editplan nombre compresiones videos")
        return
    
    name = context.args[0]
    try:
        comp = int(context.args[1])
        vid = int(context.args[2])
    except ValueError:
        await update.message.reply_text("❌ Números inválidos")
        return
    
    success = await db.update_plan(name, comp, vid)
    
    if success:
        await update.message.reply_text(f"✅ Plan '{name}' actualizado", reply_markup=get_back_main_keyboard())
    else:
        await update.message.reply_text(f"❌ Plan '{name}' no encontrado")

async def deleteplan_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if not context.args:
        await update.message.reply_text("🗑️ Uso: /deleteplan nombre")
        return
    
    name = context.args[0]
    success = await db.delete_plan(name)
    
    if success:
        await update.message.reply_text(f"✅ Plan '{name}' eliminado", reply_markup=get_back_main_keyboard())
    else:
        await update.message.reply_text(f"❌ No se puede eliminar '{name}'")

async def userinfo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != ADMIN_ID:
        await update.message.reply_text("⛔ Solo el administrador.")
        return
    
    if not context.args:
        await update.message.reply_text("📊 Uso: /userinfo alias")
        return
    
    alias = context.args[0].lower()
    db_user = await db.get_user_by_alias(alias)
    
    if not db_user:
        await update.message.reply_text(f"❌ No encontrado: {alias}")
        return
    
    stats = await db.get_user_stats(db_user["id"])
    files = await db.get_user_files(db_user["id"])
    
    text = (
        f"📊 {db_user['alias']}\n\n"
        f"ID: {db_user['telegram_id']}\n"
        f"Plan: {db_user['plan_name']}\n"
        f"Storage: {format_mb(db_user['current_storage_mb'])} / {format_mb(db_user['storage_limit_mb'])}\n"
        f"Archivos: {len(files)}\n\n"
        f"Este mes:\n"
        f"📦 Comp: {stats['compressions_count']}\n"
        f"🎬 Vid: {stats['video_conversions_count']}"
    )
    
    await update.message.reply_text(text, reply_markup=get_back_main_keyboard())
