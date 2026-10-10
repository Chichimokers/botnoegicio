"""
Bot de Telegram - Gestión de Archivos con Pyrogram
Entry point principal del bot
Basado en documentación oficial de Pyrogram
"""
import logging
import asyncio
from pathlib import Path
from pyrogram import Client, filters
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from config import BOT_TOKEN, ADMIN_ID, ensure_directories, API_ID, API_HASH
from database import db
from services.queue_manager import queue_manager
from scheduler.tasks import start_scheduler, cleanup_on_startup
from utils.helpers import format_bytes, format_mb, calculate_storage_bar, get_days_until_expiry
from keyboards.inline import (
    get_main_menu_keyboard,
    get_admin_menu_keyboard,
    get_user_management_keyboard,
    get_plan_management_keyboard,
    get_back_main_keyboard,
    get_back_admin_keyboard,
    get_confirm_keyboard,
    get_quality_keyboard,
    get_jobs_keyboard
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

app = Client(
    "botnegocio",
    bot_token=BOT_TOKEN,
    api_id=API_ID,
    api_hash=API_HASH,
    in_memory=False
)

def get_user_text(db_user: dict, stats: dict, files: list) -> str:
    storage_bar = calculate_storage_bar(db_user["current_storage_mb"], db_user["storage_limit_mb"])
    storage_pct = (db_user["current_storage_mb"] / db_user["storage_limit_mb"]) * 100 if db_user["storage_limit_mb"] > 0 else 0
    
    compress_used = stats["compressions_count"]
    compress_limit = "∞" if db_user["max_compressions_monthly"] == 0 else db_user["max_compressions_monthly"]
    video_used = stats["video_conversions_count"]
    video_limit = "∞" if db_user["max_video_conversions_monthly"] == 0 else db_user["max_video_conversions_monthly"]
    
    return (
        f"👋 ¡Hola {db_user['alias']}!\n\n"
        f"📦 Plan: {db_user['plan_name']}\n"
        f"💾 Storage: {format_mb(db_user['current_storage_mb'])} / {format_mb(db_user['storage_limit_mb'])}\n"
        f"[{storage_bar}] {storage_pct:.1f}%\n\n"
        f"📊 Este mes:\n"
        f"   📦 Compresiones: {compress_used} / {compress_limit}\n"
        f"   🎬 Videos: {video_used} / {video_limit}\n\n"
        f"📁 Archivos: {len(files)} | Vencen en 3 días"
    )

async def check_user(client, message):
    user = message.from_user
    db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
    
    if not db_user:
        is_admin = user.id == ADMIN_ID
        if is_admin:
            await db.add_admin(user.id, user.username or "admin")
            await db.add_user(user.id, user.username or "admin", user.username or "admin")
            db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
        else:
            await message.reply(
                "👋 ¡Bienvenido!\n\n"
                "Este bot requiere registro.\n\n"
                "📝 El admin debe agregarte con:\n"
                "`/adduser tu_alias`\n\n"
                "Después escribe /start de nuevo.",
                parse_mode="MarkdownV2"
            )
            return None
    return db_user

@app.on_message(filters.command("start"))
async def start_command(client, message):
    print(f"📩 /start de: {message.from_user.id} (@{message.from_user.username})")
    
    db_user = await check_user(client, message)
    if not db_user:
        return
    
    stats = await db.get_user_stats(db_user["id"])
    files = await db.get_user_files(db_user["id"])
    
    text = get_user_text(db_user, stats, files)
    is_admin = db_user.get("telegram_id") == ADMIN_ID or db_user.get("alias", "").lower() == "admin"
    
    await message.reply(text, reply_markup=get_main_menu_keyboard(is_admin))
    print(f"✅ /start procesado")

@app.on_message(filters.command("admin"))
async def admin_command(client, message):
    print(f"📩 /admin de: {message.from_user.id}")
    
    if message.from_user.id != ADMIN_ID:
        await message.reply("⛔ Solo el administrador.")
        return
    
    text = "⚙️ Panel de Administración\n\nSelecciona una opción:"
    await message.reply(text, reply_markup=get_admin_menu_keyboard())

@app.on_message(filters.command("registrar"))
async def registrar_command(client, message):
    db_user = await check_user(client, message)
    if not db_user:
        return
    await message.reply("✅ Ya estás registrado!")

@app.on_message(filters.document)
async def handle_document(client, message):
    print(f"📄 Documento de: {message.from_user.id}")
    
    db_user = await check_user(client, message)
    if not db_user:
        return
    
    await message.reply("⏳ Guardando archivo...")
    
    from services.file_service import FileService
    file_service = FileService(client)
    
    success, filepath, size = await file_service.save_file(message.document, message.from_user.id)
    
    if success:
        await db.add_file(db_user["id"], message.document.file_name, filepath, size, False)
        await db.update_user_storage(db_user["id"], size)
        await message.reply(f"✅ Archivo guardado!\n📄 {message.document.file_name}\n{format_bytes(size)}")
    else:
        await message.reply(f"❌ Error: {filepath}")

@app.on_message(filters.video)
async def handle_video(client, message):
    print(f"🎬 Video de: {message.from_user.id}")
    
    db_user = await check_user(client, message)
    if not db_user:
        return
    
    await message.reply("⏳ Guardando video...")
    
    from services.file_service import FileService
    file_service = FileService(client)
    
    video = message.video
    filename = video.file_name or f"video_{video.file_id}.mp4"
    
    success, filepath, size = await file_service.save_file(video, message.from_user.id)
    
    if success:
        await db.add_file(db_user["id"], filename, filepath, size, True)
        await db.update_user_storage(db_user["id"], size)
        await message.reply(
            f"✅ Video guardado!\n🎬 {filename}\n{format_bytes(size)}\n\n¿Quieres convertirlo?",
            reply_markup=get_quality_keyboard(filename)
        )
    else:
        await message.reply(f"❌ Error: {filepath}")

@app.on_message(filters.photo)
async def handle_photo(client, message):
    print(f"📷 Foto de: {message.from_user.id}")
    
    db_user = await check_user(client, message)
    if not db_user:
        return
    
    await message.reply("⏳ Guardando imagen...")
    
    from services.file_service import FileService
    file_service = FileService(client)
    
    photo = message.photo[-1]
    filename = f"photo_{photo.file_id}.jpg"
    
    success, filepath, size = await file_service.save_file(photo, message.from_user.id)
    
    if success:
        await db.add_file(db_user["id"], filename, filepath, size, False)
        await db.update_user_storage(db_user["id"], size)
        await message.reply(f"✅ Imagen guardada!\n🖼️ {filename}\n{format_bytes(size)}")
    else:
        await message.reply(f"❌ Error: {filepath}")

@app.on_callback_query()
async def callback_handler(client, callback):
    print(f"🔘 Callback: {callback.data} de {callback.from_user.id}")
    await callback.answer()
    
    user = callback.from_user
    data = callback.data
    
    db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
    print(f"DEBUG: db_user = {db_user}")
    
    if not db_user:
        await safe_edit_message(callback, "⛔ No tienes acceso.")
        return
    
    print(f"DEBUG: checking data='{data}', ADMIN_ID={ADMIN_ID}, user.id={user.id}")
    
    if user.id != ADMIN_ID and (data.startswith("admin_") or data == "action_admin"):
        await safe_edit_message(callback, "⛔ Solo el administrador.")
        return
    
    print(f"DEBUG: passing to handlers, data starts with: {data[:20]}...")
    
    if data == "back_main":
        await show_main_menu(client, callback, db_user)
    elif data == "action_files":
        await show_files(client, callback, db_user)
    elif data == "action_usage":
        await show_usage(client, callback, db_user)
    elif data == "action_compress":
        print(f"DEBUG: action_compress called")
        await show_files_for_compress(client, callback, db_user)
    elif data == "action_convert":
        print(f"DEBUG: action_convert called")
        await show_files_for_convert(client, callback, db_user)
    elif data == "action_jobs":
        await show_jobs(client, callback, db_user)
    elif data == "action_help":
        await show_help(client, callback)
    elif data == "action_upload":
        await show_upload_help(client, callback)
    elif data.startswith("upload_") and "_del" not in data:
        await handle_upload_to_chat(client, callback, db_user, data)
    elif data.startswith("user_upload_"):
        file_id = int(data.replace("user_upload_", ""))
        await handle_user_file_upload(client, callback, db_user, file_id)
    elif data.startswith("user_del_"):
        file_id = int(data.replace("user_del_", ""))
        await handle_user_file_delete(client, callback, db_user, file_id)
    elif data.startswith("view_"):
        file_id = int(data.replace("view_", ""))
        await handle_file_view(client, callback, db_user, file_id)
    elif data.startswith("del_"):
        file_id = int(data.replace("del_", ""))
        await handle_file_confirm_delete(client, callback, db_user, file_id)
    elif data.startswith("confirm_del_"):
        file_id = int(data.replace("confirm_del_", ""))
        await handle_file_do_delete(client, callback, db_user, file_id)
    elif data == "action_admin":
        await callback.message.edit("⚙️ Panel de Administración\n\nSelecciona una opción:", reply_markup=get_admin_menu_keyboard())
    elif data.startswith("compress_"):
        await handle_compress_file(client, callback, db_user, data)
    elif data.startswith("convert_"):
        await handle_convert_file(client, callback, db_user, data)
    elif data.startswith("vid_"):
        await handle_video_quality(client, callback, db_user, data)
    elif data.startswith("file_"):
        await handle_file_action(client, callback, db_user, data)
    elif data == "back_admin":
        await callback.message.edit("⚙️ Panel de Administración\n\nSelecciona una opción:", reply_markup=get_admin_menu_keyboard())
    elif data == "admin_users":
        await callback.message.edit("👥 Gestión de Usuarios\n\nSelecciona una opción:", reply_markup=get_user_management_keyboard())
    elif data == "admin_plans":
        await callback.message.edit("📋 Gestión de Planes\n\nSelecciona una opción:", reply_markup=get_plan_management_keyboard())
    elif data == "admin_stats":
        await show_stats(client, callback)
    elif data == "admin_listusers":
        await show_all_users(client, callback)
    elif data == "admin_adduser":
        await admin_adduser(client, callback)
    elif data == "admin_removeuser":
        await admin_removeuser(client, callback)
    elif data == "admin_setstorage":
        await admin_setstorage(client, callback)
    elif data == "admin_userinfo":
        await admin_userinfo(client, callback)
    elif data == "admin_viewplans":
        await admin_viewplans(client, callback)
    elif data == "admin_createplan":
        await admin_createplan(client, callback)
    elif data == "admin_editplan":
        await admin_editplan(client, callback)
    elif data == "admin_deleteplan":
        await admin_deleteplan(client, callback)
    elif data == "admin_assignplan":
        await admin_assignplan(client, callback)
    elif data.startswith("deluser_"):
        user_id = int(data.replace("deluser_", ""))
        await handle_delete_user(client, callback, user_id)
    elif data.startswith("setstorage_"):
        user_id = int(data.replace("setstorage_", ""))
        await handle_set_storage(client, callback, user_id)
    elif data.startswith("storage_") and "_" in data.replace("storage_", ""):
        await handle_storage_confirm(client, callback, data)
    elif data.startswith("userinfo_"):
        user_id = int(data.replace("userinfo_", ""))
        await handle_user_info(client, callback, user_id)
    elif data.startswith("editplan_"):
        plan_id = int(data.replace("editplan_", ""))
        await handle_edit_plan(client, callback, plan_id)
    elif data.startswith("delplan_"):
        plan_id = int(data.replace("delplan_", ""))
        await handle_delete_plan(client, callback, plan_id)
    elif data.startswith("assignplan_user_"):
        user_id = int(data.replace("assignplan_user_", ""))
        await handle_assign_plan_show_plans(client, callback, user_id)
    elif data.startswith("assignplan_"):
        parts = data.replace("assignplan_", "").split("_")
        if len(parts) >= 2:
            user_id = int(parts[0])
            plan_id = int(parts[1])
            await handle_assign_plan_confirm(client, callback, user_id, plan_id)
    elif data == "create_new_user":
        await handle_create_new_user(client, callback)
    elif data == "create_new_plan":
        await handle_create_new_plan(client, callback)
    else:
        await callback.answer("Función en desarrollo", show_alert=True)

async def show_main_menu(client, callback, db_user):
    stats = await db.get_user_stats(db_user["id"])
    files = await db.get_user_files(db_user["id"])
    text = get_user_text(db_user, stats, files)
    is_admin = db_user.get("telegram_id") == ADMIN_ID or db_user.get("alias", "").lower() == "admin"
    await safe_edit_message(callback, text, reply_markup=get_main_menu_keyboard(is_admin))

async def show_files(client, callback, db_user):
    files = await db.get_user_files(db_user["id"])
    
    if not files:
        text = "📁 No tienes archivos.\n\nEnvíame un archivo para subirlo."
        await safe_edit_message(callback, text, reply_markup=get_back_main_keyboard())
        return
    
    text = "📁 Tus archivos:\n\n"
    keyboard = []
    for i, f in enumerate(files[:10], 1):
        days = get_days_until_expiry(f["created_at"])
        icon = "🎬" if f["is_video"] else "📄"
        text += f"{i}. {icon} {f['filename']}\n"
        text += f"   {format_bytes(f['size_bytes'])} | ⏱ {days}d\n"
        
        keyboard.append([
            InlineKeyboardButton(f"📤", callback_data=f"user_upload_{f['id']}"),
            InlineKeyboardButton(f"🗑️", callback_data=f"user_del_{f['id']}")
        ])
    
    if len(files) > 10:
        text += f"\n... y {len(files) - 10} más"
    
    keyboard.append([InlineKeyboardButton("◀️ Menú", callback_data="back_main")])
    await safe_edit_message(callback, text, reply_markup=InlineKeyboardMarkup(keyboard))

async def show_usage(client, callback, db_user):
    stats = await db.get_user_stats(db_user["id"])
    
    storage_bar = calculate_storage_bar(db_user["current_storage_mb"], db_user["storage_limit_mb"])
    storage_pct = (db_user["current_storage_mb"] / db_user["storage_limit_mb"]) * 100 if db_user["storage_limit_mb"] > 0 else 0
    
    compress_limit = "∞" if db_user["max_compressions_monthly"] == 0 else db_user["max_compressions_monthly"]
    video_limit = "∞" if db_user["max_video_conversions_monthly"] == 0 else db_user["max_video_conversions_monthly"]
    
    text = (
        f"📊 Tu Uso\n\n"
        f"┌─────────────────────────────┐\n"
        f"│ Plan: {db_user['plan_name']:<20} │\n"
        f"├─────────────────────────────┤\n"
        f"│ Storage:                     │\n"
        f"│ {format_mb(db_user['current_storage_mb'])} / {format_mb(db_user['storage_limit_mb']):<12} │\n"
        f"│ [{storage_bar}] {storage_pct:.0f}%│\n"
        f"├─────────────────────────────┤\n"
        f"│ Límites del mes:            │\n"
        f"│ 📦 Comp: {stats['compressions_count']} / {compress_limit:<10} │\n"
        f"│ 🎬 Video: {stats['video_conversions_count']} / {video_limit:<9} │\n"
        f"└─────────────────────────────┘"
    )
    
    await safe_edit_message(callback, text, reply_markup=get_back_main_keyboard())

async def show_compress_help(client, callback, db_user):
    text = (
        "📦 Comprimir Archivo\n\n"
        "Para comprimir un archivo:\n"
        "1. Sube el archivo que quieres comprimir\n"
        "2. El archivo se comprimirá automáticamente\n\n"
        "Solo soporta formato ZIP."
    )
    await safe_edit_message(callback, text, reply_markup=get_back_main_keyboard())

async def show_convert_help(client, callback, db_user):
    text = (
        "🎬 Convertir Video\n\n"
        "Selecciona la calidad de conversión:\n"
        "• 480p - Video más pequeño\n"
        "• 720p - Mejor calidad\n\n"
        "Envíame un video para convertirlo."
    )
    await safe_edit_message(callback, text, reply_markup=get_back_main_keyboard())

async def show_jobs(client, callback, db_user):
    jobs = await db.get_user_jobs(db_user["id"])
    
    if not jobs:
        text = "📋 No tienes trabajos.\n\nLos trabajos aparecerán aquí."
    else:
        text = "📋 Tus trabajos:\n\n"
        for job in jobs[:5]:
            icon = "📦" if job["job_type"] == "compression" else "🎬"
            status = "⏳" if job["status"] == "pending" else "✅" if job["status"] == "completed" else "❌"
            text += f"{icon} {job['job_type']} {status}\n"
            text += f"   📁 {job.get('input_file', 'N/A')}\n\n"
    
    await callback.message.edit(text, reply_markup=get_jobs_keyboard())

async def show_help(client, callback):
    text = (
        "❓ Ayuda\n\n"
        "📦 Comprimir: Envía un archivo y se comprimirá\n"
        "🎬 Video: Envía un video para convertir\n"
        "📁 Archivos: Ver y descargar tus archivos\n"
        "📊 Uso: Ver tu consumo del mes"
    )
    await safe_edit_message(callback, text, reply_markup=get_back_main_keyboard())

async def show_upload_help(client, callback):
    text = "📤 Subir Archivo\n\nEnvíame el archivo que quieres subir."
    await safe_edit_message(callback, text, reply_markup=get_back_main_keyboard())

async def show_stats(client, callback):
    users = await db.get_all_users()
    text = f"📊 Estadísticas\n\n👥 Usuarios: {len(users)}"
    await safe_edit_message(callback, text, reply_markup=get_back_admin_keyboard())

async def show_all_users(client, callback):
    users = await db.get_all_users()
    
    if not users:
        await callback.message.edit("👥 No hay usuarios.", reply_markup=get_back_admin_keyboard())
        return
    
    text = "👥 Todos los usuarios:\n\n"
    for u in users[:10]:
        status = "✅" if u["is_active"] else "❌"
        text += f"{status} @{u['alias']} - {u.get('plan_name', 'Sin plan')}\n"
    
    await safe_edit_message(callback, text, reply_markup=get_back_admin_keyboard())

async def handle_file_action(client, callback, db_user, data):
    parts = data.split("_", 1)
    action = parts[0]
    filename = parts[1] if len(parts) > 1 else ""
    
    if action == "filedownload":
        file_info = await db.get_file_by_name(db_user["id"], filename)
        if file_info:
            await callback.message.reply_document(file_info["filepath"])
        else:
            await callback.answer("Archivo no encontrado", show_alert=True)
    elif action == "filedelete":
        await safe_edit_message(callback, f"¿Eliminar {filename}?", reply_markup=get_confirm_keyboard("delete", filename))
    elif action == "filecompress":
        await callback.answer("⏳ Comprimiendo...", show_alert=False)
    elif action == "fileconvert":
        await safe_edit_message(callback, "Selecciona calidad:", reply_markup=get_quality_keyboard(filename))

async def handle_video_quality(client, callback, db_user, data):
    parts = data.split("_", 2)
    if len(parts) >= 3:
        quality = parts[1]
        file_id = int(parts[2])
        
        file_info = await db.get_file_by_id(file_id)
        if not file_info:
            await safe_edit_message(callback, "❌ Archivo no encontrado")
            return
        
        filename = file_info["filename"]
        original_path = file_info["filepath"]
        user_id = db_user["id"]
        
        await callback.answer("⏳ Iniciando...", show_alert=False)
        await safe_edit_message(callback, f"⏳ Convirtiendo {filename} a {quality}...\n\nPuedes seguir usando el bot mientras tanto.")
        
        asyncio.create_task(run_conversion_background(client, callback, file_id, original_path, quality, user_id))
    else:
        await callback.answer("Datos inválidos", show_alert=True)

last_edit_time = {}
last_message_text = {}

async def safe_edit_message(callback, text, reply_markup=None, min_interval=1):
    import asyncio
    import time
    import hashlib
    
    text_hash = hashlib.md5(text.encode()).hexdigest()
    chat_id = callback.message.chat.id
    
    if chat_id in last_message_text and last_message_text[chat_id] == text_hash:
        return
    
    now = time.time()
    last = last_edit_time.get(chat_id, 0)
    wait_time = min_interval - (now - last)
    if wait_time > 0:
        await asyncio.sleep(wait_time)
    
    max_retries = 3
    retry_count = 0
    last_edit_time[chat_id] = time.time()
    
    while retry_count < max_retries:
        try:
            if reply_markup:
                await callback.message.edit(text, reply_markup=reply_markup)
            else:
                await callback.message.edit(text)
            last_message_text[chat_id] = text_hash
            return
        except Exception as e:
            error_str = str(e)
            if "FloodWait" in error_str:
                print(f"FLOOD WAIT DETECTED, waiting {60 * (retry_count + 1)}s... (retry {retry_count + 1}/{max_retries})")
                await asyncio.sleep(60 * (retry_count + 1))
                retry_count += 1
                last_edit_time[chat_id] = 0
            elif "MESSAGE_NOT_MODIFIED" in error_str:
                return
            else:
                print(f"Error editing message: {error_str}")
                return
    
    print(f"Failed to edit message after {max_retries} retries")

async def progress_with_limit(callback, pct, min_interval=10):
    bar = "█" * (pct // 5) + "░" * (20 - pct // 5)
    text = f"⏳ Progreso: {pct}%\n[{bar}]"
    await safe_edit_message(callback, text, min_interval=min_interval)

async def run_conversion_background(client, callback, file_id, original_path, quality, user_id):
    import asyncio
    await asyncio.sleep(1)
    try:
        file_info = await db.get_file_by_id(file_id)
        if not file_info:
            await safe_edit_message(callback, "❌ Archivo no encontrado")
            return
        
        filename = file_info["filename"]
        
        from services.file_service import FileService
        file_service = FileService(client)
        
        last_progress = [-1]
        
        async def progress(percent):
            try:
                if percent == last_progress[0]:
                    return
                last_progress[0] = percent
                bar = "█" * (percent // 5) + "░" * (20 - percent // 5)
                await safe_edit_message(callback, f"🎬 Convirtiendo {filename} a {quality}...\n[{bar}] {percent}%", min_interval=1)
            except Exception as e:
                pass
        
        print(f"DEBUG: starting conversion for {filename}")
        await callback.answer("⏳ Convirtiendo...", show_alert=False)
        await safe_edit_message(callback, f"⏳ Convirtiendo {filename} a {quality}...\n\nPuedes seguir usando el bot mientras tanto.")
        success, new_filepath, new_size = await file_service.convert_video(
            original_path, quality, user_id, progress
        )
        print(f"DEBUG: conversion done, success={success}")
        
        if success:
            await db.update_file_path(file_id, new_filepath, new_size)
            
            new_filename = Path(new_filepath).name
            keyboard = [
                [InlineKeyboardButton("📤 Subir al chat", callback_data=f"upload_{file_id}")],
                [InlineKeyboardButton("📤 Subir y eliminar original", callback_data=f"upload_{file_id}_del")],
                [InlineKeyboardButton("◀️ Volver", callback_data="back_main")]
            ]
            await safe_edit_message(
                callback,
                f"✅ Video convertido a {quality}!\n📁 {new_filename}\n{format_bytes(new_size)}",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
        else:
            await safe_edit_message(callback, f"❌ Error: {new_filepath}")
    except Exception as e:
        await safe_edit_message(callback, f"❌ Error: {str(e)}")

async def show_files_for_compress(client, callback, db_user):
    files = await db.get_user_files(db_user["id"])
    compressible = [f for f in files if not f["is_video"]]
    
    if not compressible:
        text = "📦 No hay archivos para comprimir.\n\nSube un archivo primero."
        await safe_edit_message(callback, text, reply_markup=get_back_main_keyboard())
        return
    
    text = "📦 Selecciona un archivo para comprimir:\n\n"
    keyboard = []
    for f in compressible[:10]:
        keyboard.append([InlineKeyboardButton(f"📄 {f['filename']}", callback_data=f"compress_{f['id']}")])
    keyboard.append([InlineKeyboardButton("◀️ Volver", callback_data="back_main")])
    
    await safe_edit_message(callback, text, reply_markup=InlineKeyboardMarkup(keyboard))

async def show_files_for_convert(client, callback, db_user):
    print(f"DEBUG: show_files_for_convert called for user_id={db_user['id']}")
    try:
        files = await db.get_user_files(db_user["id"])
        print(f"DEBUG: Total files: {len(files)}")
        
        if not files:
            text = "📁 No hay archivos.\n\nSube uno primero."
            await safe_edit_message(callback, text, reply_markup=get_back_main_keyboard())
            return
        
        text = "📁 Selecciona un archivo para convertir:\n\n"
        keyboard = []
        for f in files[:10]:
            icon = "🎬" if f["is_video"] else "📄"
            keyboard.append([
                InlineKeyboardButton(f"{icon} {f['filename']}", callback_data=f"convert_{f['id']}"),
                InlineKeyboardButton("📤", callback_data=f"upload_{f['id']}")
            ])
        keyboard.append([InlineKeyboardButton("◀️ Volver", callback_data="back_main")])
        
        await safe_edit_message(callback, text, reply_markup=InlineKeyboardMarkup(keyboard))
        print(f"DEBUG: Sent video list with {len(keyboard)-1} videos")
    except Exception as e:
        print(f"ERROR in show_files_for_convert: {e}")
        import traceback
        traceback.print_exc()
        await safe_edit_message(callback, f"❌ Error: {str(e)}")

async def handle_compress_file(client, callback, db_user, data):
    file_id = data.replace("compress_", "")
    
    file_info = await db.get_file_by_id(int(file_id))
    if not file_info:
        await callback.answer("Archivo no encontrado", show_alert=True)
        return
    
    await callback.answer("⏳ Comprimiendo...", show_alert=False)
    await safe_edit_message(callback, f"⏳ Comprimiendo {file_info['filename']}...")
    
    from services.file_service import FileService
    file_service = FileService(client)
    
    success, new_filepath, new_size = await file_service.compress_file(file_info["filepath"], db_user["id"])
    
    if success:
        await db.update_file_path(file_info["id"], new_filepath, new_size)
        
        keyboard = [
            [InlineKeyboardButton("📤 Subir al chat", callback_data=f"upload_{file_info['id']}")],
            [InlineKeyboardButton("◀️ Volver", callback_data="back_main")]
        ]
        await safe_edit_message(
            callback,
            f"✅ Archivo comprimido!\n📁 {file_info['filename']}.zip\n{format_bytes(new_size)}",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    else:
        await safe_edit_message(callback, f"❌ Error: {new_filepath}")

async def handle_upload_to_chat(client, callback, db_user, data):
    delete_after = "_del" in data
    file_id = int(data.replace("upload_", "").replace("_del", ""))
    
    file_info = await db.get_file_by_id(file_id)
    if not file_info:
        await callback.answer("Archivo no encontrado", show_alert=True)
        return
    
    from services.file_service import FileService
    file_service = FileService(client)
    
    last_up_progress = [-1]
    
    async def up_progress(pct):
        if pct == last_up_progress[0]:
            return
        last_up_progress[0] = pct
        bar = "█" * (pct // 5) + "░" * (20 - pct // 5)
        await safe_edit_message(callback, f"📤 Subiendo...\n[{bar}] {pct}%")
    
    await callback.answer("⏳ Procesando...", show_alert=False)
    await safe_edit_message(callback, f"📤 Subiendo {file_info['filename']}...")
    
    success, msg = await file_service.send_file_to_chat(
        callback.from_user.id,
        file_info["filepath"],
        file_info["filename"],
        up_progress
    )
    
    if success:
        if delete_after:
            filepath_to_delete = file_info["filepath"]
            await file_service.delete_file(filepath_to_delete)
            await db.delete_file(file_id)
            await safe_edit_message(callback, f"✅ Archivo enviado y eliminado!\n📁 {file_info['filename']}")
        else:
            await safe_edit_message(callback, f"✅ Archivo enviado!\n📁 {file_info['filename']}")
        await callback.answer("📤 Archivo enviado al chat", show_alert=True)
    else:
        await safe_edit_message(callback, f"❌ Error al enviar: {msg}")

async def handle_user_file_upload(client, callback, db_user, file_id):
    file_info = await db.get_file_by_id(file_id)
    if not file_info:
        await callback.answer("Archivo no encontrado", show_alert=True)
        return
    
    from services.file_service import FileService
    file_service = FileService(client)
    
    last_up_progress = [-1]
    
    async def up_progress(pct):
        if pct == last_up_progress[0]:
            return
        last_up_progress[0] = pct
        bar = "█" * (pct // 5) + "░" * (20 - pct // 5)
        await safe_edit_message(callback, f"📤 Subiendo...\n[{bar}] {pct}%")
    
    await callback.answer("⏳ Procesando...", show_alert=False)
    await safe_edit_message(callback, f"📤 Subiendo {file_info['filename']}...")
    
    success, msg = await file_service.send_file_to_chat(
        callback.from_user.id,
        file_info["filepath"],
        file_info["filename"],
        up_progress
    )
    
    if success:
        await safe_edit_message(callback, f"✅ Archivo enviado!\n📁 {file_info['filename']}")
        await callback.answer("📤 Enviado", show_alert=True)
    else:
        await safe_edit_message(callback, f"❌ Error: {msg}")

async def handle_user_file_delete(client, callback, db_user, file_id):
    file_info = await db.get_file_by_id(file_id)
    if not file_info:
        await callback.answer("Archivo no encontrado", show_alert=True)
        return
    
    await callback.answer("⏳ Eliminando...", show_alert=False)
    
    from services.file_service import FileService
    file_service = FileService(client)
    
    await file_service.delete_file(file_info["filepath"])
    await db.delete_file(file_id)
    
    await safe_edit_message(callback, f"✅ Archivo eliminado\n{file_info['filename']}")
    
    files = await db.get_user_files(db_user["id"])
    keyboard = []
    for f in files[:10]:
        icon = "🎬" if f["is_video"] else "📄"
        keyboard.append([
            InlineKeyboardButton(f"{icon} {f['filename'][:20]}", callback_data=f"view_{f['id']}"),
            InlineKeyboardButton(f"🗑️", callback_data=f"del_{f['id']}")
        ])
    keyboard.append([InlineKeyboardButton("◀️ Atrás", callback_data="back_main")])
    
    text = "📁 Tus archivos:\n(pulsa refresh si no aparece)"
    await safe_edit_message(callback, text, reply_markup=InlineKeyboardMarkup(keyboard))

async def handle_file_view(client, callback, db_user, file_id):
    file_info = await db.get_file_by_id(file_id)
    if not file_info:
        await callback.answer("Archivo no encontrado", show_alert=True)
        return
    
    icon = "🎬" if file_info["is_video"] else "📄"
    keyboard = [
        [InlineKeyboardButton("📤 Subir a Telegram", callback_data=f"upload_{file_info['id']}")],
        [InlineKeyboardButton("🗑️ Eliminar", callback_data=f"del_{file_info['id']}")],
        [InlineKeyboardButton("◀️ Volver", callback_data="action_files")]
    ]
    
    await callback.answer("Cargando...", show_alert=False)
    await safe_edit_message(
        callback,
        f"{icon} {file_info['filename']}\n\n"
        f"Tamaño: {format_bytes(file_info['size_bytes'])}\n"
        f"Subido: {file_info['created_at']}",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def handle_file_confirm_delete(client, callback, db_user, file_id):
    file_info = await db.get_file_by_id(file_id)
    if not file_info:
        await callback.answer("Archivo no encontrado", show_alert=True)
        return
    
    keyboard = [
        [InlineKeyboardButton("✅ Sí, eliminar", callback_data=f"confirm_del_{file_info['id']}")],
        [InlineKeyboardButton("❌ Cancelar", callback_data="action_files")]
    ]
    
    await safe_edit_message(
        callback,
        f"🗑️ ¿Eliminar {file_info['filename']}?\n\nEsta acción no se puede deshacer.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def handle_file_do_delete(client, callback, db_user, file_id):
    file_info = await db.get_file_by_id(file_id)
    if not file_info:
        await callback.answer("Archivo no encontrado", show_alert=True)
        return
    
    await callback.answer("⏳ Eliminando...", show_alert=False)
    
    from services.file_service import FileService
import utils.transport
import utils.session
    file_service = FileService(client)
    
    filepath = file_info["filepath"]
    filename = file_info["filename"]
    
    await file_service.delete_file(filepath)
    await db.delete_file(file_id)
    
    await safe_edit_message(callback, f"✅ Archivo eliminado\n{filename}")
    
    await show_files(client, callback, db_user)

async def handle_convert_file(client, callback, db_user, data):
    file_id = data.replace("convert_", "")
    
    file_info = await db.get_file_by_id(int(file_id))
    if not file_info:
        await callback.answer("Archivo no encontrado", show_alert=True)
        return
    
    keyboard = [
        [InlineKeyboardButton("📺 480p", callback_data=f"vid_480p_{file_info['id']}")],
        [InlineKeyboardButton("📺 720p", callback_data=f"vid_720p_{file_info['id']}")],
        [InlineKeyboardButton("◀️ Volver", callback_data="action_convert")]
    ]
    await callback.message.edit(
        f"🎬 Selecciona la calidad para {file_info['filename']}:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def admin_adduser(client, callback):
    users = await db.get_all_users()
    
    existing_aliases = [u["alias"] for u in users]
    
    keyboard = [
        [InlineKeyboardButton("➕ Crear Nuevo Usuario", callback_data="create_new_user")],
        [InlineKeyboardButton("◀️ Volver", callback_data="back_admin")]
    ]
    await callback.message.edit(
        "➕ Agregar Usuario\n\n"
        "Para agregar un nuevo usuario, necesito su alias de Telegram.\n\n"
        "Actualmente tienes " + str(len(users)) + " usuarios registrados.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def admin_removeuser(client, callback):
    users = await db.get_all_users()
    
    if not users:
        await callback.message.edit("👥 No hay usuarios.", reply_markup=get_back_admin_keyboard())
        return
    
    text = "➖ Selecciona un usuario para eliminar:\n\n"
    keyboard = []
    for u in users:
        status = "✅" if u["is_active"] else "❌"
        keyboard.append([InlineKeyboardButton(f"{status} @{u['alias']}", callback_data=f"deluser_{u['id']}")])
    keyboard.append([InlineKeyboardButton("◀️ Volver", callback_data="back_admin")])
    
    await safe_edit_message(callback, text, reply_markup=InlineKeyboardMarkup(keyboard))

async def admin_setstorage(client, callback):
    users = await db.get_all_users()
    
    if not users:
        await callback.message.edit("👾 No hay usuarios.", reply_markup=get_back_admin_keyboard())
        return
    
    text = "💾 Selecciona un usuario para ajustar storage:\n\n"
    keyboard = []
    for u in users[:10]:
        storage = u.get("storage_limit_mb", 4096)
        keyboard.append([InlineKeyboardButton(f"💾 @{u['alias']} ({storage}MB)", callback_data=f"setstorage_{u['id']}")])
    keyboard.append([InlineKeyboardButton("◀️ Volver", callback_data="back_admin")])
    
    await safe_edit_message(callback, text, reply_markup=InlineKeyboardMarkup(keyboard))

async def admin_userinfo(client, callback):
    users = await db.get_all_users()
    
    if not users:
        await callback.message.edit("👥 No hay usuarios.", reply_markup=get_back_admin_keyboard())
        return
    
    text = "👤 Selecciona un usuario para ver info:\n\n"
    keyboard = []
    for u in users[:10]:
        plan = u.get("plan_name", "Sin plan")
        keyboard.append([InlineKeyboardButton(f"👤 @{u['alias']} ({plan})", callback_data=f"userinfo_{u['id']}")])
    keyboard.append([InlineKeyboardButton("◀️ Volver", callback_data="back_admin")])
    
    await safe_edit_message(callback, text, reply_markup=InlineKeyboardMarkup(keyboard))

async def admin_viewplans(client, callback):
    plans = await db.get_all_plans()
    
    text = "📋 Planes disponibles:\n\n"
    for p in plans:
        comp = p["max_compressions_monthly"]
        vid = p["max_video_conversions_monthly"]
        comp_str = "∞" if comp == 0 else str(comp)
        vid_str = "∞" if vid == 0 else str(vid)
        default = " (Default)" if p["is_default"] else ""
        text += f"• {p['name']}{default}\n   📦 {comp_str} comp | 🎬 {vid_str} vid\n\n"
    
    await safe_edit_message(callback, text, reply_markup=get_back_admin_keyboard())

async def admin_createplan(client, callback):
    keyboard = [
        [InlineKeyboardButton("➕ Crear Nuevo Plan", callback_data="create_new_plan")],
        [InlineKeyboardButton("◀️ Volver", callback_data="back_admin")]
    ]
    await callback.message.edit(
        "➕ Crear Plan\n\n"
        "Crea un nuevo plan con límites de compresión y conversión.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def admin_editplan(client, callback):
    plans = await db.get_all_plans()
    
    text = "✏️ Selecciona un plan para editar:\n\n"
    keyboard = []
    for p in plans:
        keyboard.append([InlineKeyboardButton(p["name"], callback_data=f"editplan_{p['id']}")])
    keyboard.append([InlineKeyboardButton("◀️ Volver", callback_data="back_admin")])
    
    await safe_edit_message(callback, text, reply_markup=InlineKeyboardMarkup(keyboard))

async def admin_deleteplan(client, callback):
    plans = await db.get_all_plans()
    
    text = "🗑️ Selecciona un plan para eliminar:\n\n"
    keyboard = []
    for p in plans:
        keyboard.append([InlineKeyboardButton(p["name"], callback_data=f"delplan_{p['id']}")])
    keyboard.append([InlineKeyboardButton("◀️ Volver", callback_data="back_admin")])
    
    await safe_edit_message(callback, text, reply_markup=InlineKeyboardMarkup(keyboard))

async def admin_assignplan(client, callback):
    users = await db.get_all_users()
    plans = await db.get_all_plans()
    
    if not users:
        await callback.message.edit("👥 No hay usuarios.", reply_markup=get_back_admin_keyboard())
        return
    
    if not plans:
        await callback.message.edit("📋 No hay planes.", reply_markup=get_back_admin_keyboard())
        return
    
    text = "🎯 Selecciona un usuario para asignar plan:\n\n"
    keyboard = []
    for u in users[:10]:
        plan = u.get("plan_name", "Sin plan")
        keyboard.append([InlineKeyboardButton(f"👤 @{u['alias']} ({plan})", callback_data=f"assignplan_user_{u['id']}")])
    keyboard.append([InlineKeyboardButton("◀️ Volver", callback_data="back_admin")])
    
    await safe_edit_message(callback, text, reply_markup=InlineKeyboardMarkup(keyboard))

async def handle_delete_user(client, callback, user_id):
    user = await db.get_user_by_id(user_id)
    if not user:
        await callback.answer("Usuario no encontrado", show_alert=True)
        return
    
    keyboard = [
        [InlineKeyboardButton(f"✅ Confirmar eliminar @{user['alias']}", callback_data=f"confirm_deluser_{user_id}")],
        [InlineKeyboardButton("❌ Cancelar", callback_data="admin_users")]
    ]
    await callback.message.edit(
        f"¿Eliminar usuario @{user['alias']}?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def handle_set_storage(client, callback, user_id):
    user = await db.get_user_by_id(user_id)
    if not user:
        await callback.answer("Usuario no encontrado", show_alert=True)
        return
    
    current = user.get("storage_limit_mb", 4096)
    keyboard = [
        [InlineKeyboardButton("2048 MB (2GB)", callback_data=f"storage_{user_id}_2048")],
        [InlineKeyboardButton("4096 MB (4GB)", callback_data=f"storage_{user_id}_4096")],
        [InlineKeyboardButton("8192 MB (8GB)", callback_data=f"storage_{user_id}_8192")],
        [InlineKeyboardButton("16384 MB (16GB)", callback_data=f"storage_{user_id}_16384")],
        [InlineKeyboardButton("◀️ Volver", callback_data="admin_setstorage")]
    ]
    await safe_edit_message(
        callback,
        f"💾 Storage actual: {current} MB\n\nSelecciona el nuevo límite:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def handle_storage_confirm(client, callback, data):
    parts = data.replace("storage_", "").split("_")
    if len(parts) != 2:
        await callback.answer("Datos inválidos", show_alert=True)
        return
    
    user_id = int(parts[0])
    new_limit = int(parts[1])
    
    user = await db.get_user_by_id(user_id)
    if not user:
        await callback.answer("Usuario no encontrado", show_alert=True)
        return
    
    await db.set_user_storage_limit_by_id(user_id, new_limit)
    await safe_edit_message(callback, f"✅ Storage actualizado a {new_limit} MB para @{user['alias']}")
    await admin_setstorage(client, callback)

async def handle_user_info(client, callback, user_id):
    user = await db.get_user_by_id(user_id)
    if not user:
        await callback.answer("Usuario no encontrado", show_alert=True)
        return
    
    stats = await db.get_user_stats(user_id)
    files = await db.get_user_files(user_id)
    
    text = (
        f"👤 Info de @{user['alias']}\n\n"
        f"📦 Plan: {user.get('plan_name', 'Sin plan')}\n"
        f"💾 Storage: {user.get('current_storage_mb', 0)} / {user.get('storage_limit_mb', 4096)} MB\n"
        f"📁 Archivos: {len(files)}\n"
        f"📊 Este mes:\n"
        f"   📦 Comp: {stats.get('compressions_count', 0)}\n"
        f"   🎬 Videos: {stats.get('video_conversions_count', 0)}\n"
        f"⏰ Estado: {'✅ Activo' if user.get('is_active') else '❌ Inactivo'}"
    )
    await safe_edit_message(callback, text, reply_markup=get_back_admin_keyboard())

async def handle_edit_plan(client, callback, plan_id):
    plan = await db.get_plan_by_id(plan_id)
    if not plan:
        await callback.answer("Plan no encontrado", show_alert=True)
        return
    
    keyboard = [
        [InlineKeyboardButton("10 comp / 5 videos", callback_data=f"editplan_{plan_id}_10_5")],
        [InlineKeyboardButton("30 comp / 15 videos", callback_data=f"editplan_{plan_id}_30_15")],
        [InlineKeyboardButton("100 comp / 50 videos", callback_data=f"editplan_{plan_id}_100_50")],
        [InlineKeyboardButton("∞ Ilimitado", callback_data=f"editplan_{plan_id}_0_0")],
        [InlineKeyboardButton("◀️ Volver", callback_data="admin_plans")]
    ]
    await callback.message.edit(
        f"✏️ Editar plan: {plan['name']}\n\nSelecciona nuevos límites:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def handle_delete_plan(client, callback, plan_id):
    plan = await db.get_plan_by_id(plan_id)
    if not plan:
        await callback.answer("Plan no encontrado", show_alert=True)
        return
    
    keyboard = [
        [InlineKeyboardButton(f"✅ Confirmar eliminar {plan['name']}", callback_data=f"confirm_delplan_{plan_id}")],
        [InlineKeyboardButton("❌ Cancelar", callback_data="admin_plans")]
    ]
    await callback.message.edit(
        f"¿Eliminar plan {plan['name']}?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def handle_assign_plan_show_plans(client, callback, user_id):
    user = await db.get_user_by_id(user_id)
    if not user:
        await callback.answer("Usuario no encontrado", show_alert=True)
        return
    
    plans = await db.get_all_plans()
    
    keyboard = []
    for p in plans:
        keyboard.append([InlineKeyboardButton(p["name"], callback_data=f"assignplan_{user_id}_{p['id']}")])
    keyboard.append([InlineKeyboardButton("◀️ Volver", callback_data="admin_assignplan")])
    
    await callback.message.edit(
        f"🎯 Asignar plan a @{user['alias']}\n\nSelecciona un plan:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def handle_assign_plan_confirm(client, callback, user_id, plan_id):
    user = await db.get_user_by_id(user_id)
    plan = await db.get_plan_by_id(plan_id)
    
    if not user or not plan:
        await callback.answer("Usuario o plan no encontrado", show_alert=True)
        return
    
    success = await db.assign_plan_by_id(user_id, plan_id)
    
    if success:
        await callback.message.edit(
            f"✅ Plan '{plan['name']}' asignado a @{user['alias']}",
            reply_markup=get_back_admin_keyboard()
        )
    else:
        await callback.message.edit("❌ Error al asignar plan", reply_markup=get_back_admin_keyboard())

async def handle_create_new_user(client, callback):
    await callback.message.edit(
        "➕ Crear Nuevo Usuario\n\n"
        "Para crear un nuevo usuario, necesito su ID de Telegram o alias.\n\n"
        "El usuario debe primero usar /start en el bot para poder ser registrado.",
        reply_markup=get_back_admin_keyboard()
    )

async def handle_create_new_plan(client, callback):
    await callback.message.edit(
        "➕ Crear Nuevo Plan\n\n"
        "Próximamente: Creación interactiva de planes.",
        reply_markup=get_back_admin_keyboard()
    )

async def init_services():
    """Inicializa servicios antes de iniciar el bot"""
    logger.info("Inicializando base de datos...")
    await db.connect()
    await db.init_db()
    
    if ADMIN_ID:
        await db.add_admin(ADMIN_ID, "admin")
        existing = await db.get_user_by_telegram_id(ADMIN_ID)
        if not existing:
            await db.add_user(ADMIN_ID, "admin", "admin")
        logger.info(f"Admin configurado: {ADMIN_ID}")
    
    logger.info("Iniciando workers de cola...")
    await queue_manager.start()
    
    logger.info("Iniciando scheduler...")
    start_scheduler()
    
    cleanup_on_startup()
    
    logger.info("Servicios inicializados!")

def main():
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN no está configurado en .env")
        print("Error: BOT_TOKEN no está configurado en .env")
        return
    
    logger.info("Iniciando bot con Pyrogram...")
    ensure_directories()
    
    async def run_bot():
        async with app:
            await init_services()
            
            me = await app.get_me()
            print(f"✅ Bot iniciado: @{me.username} (ID: {me.id})")
            print("📡 Esperando mensajes...")
            
            await asyncio.Event().wait()
    
    app.run(run_bot())

if __name__ == "__main__":
    main()




