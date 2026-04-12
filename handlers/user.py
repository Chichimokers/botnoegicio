"""
Handlers para comandos de usuario
"""
import logging
from pathlib import Path
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

from config import ADMIN_ID
from database import db
from keyboards.inline import (
    get_main_menu_keyboard,
    get_back_main_keyboard,
    get_file_keyboard,
    get_quality_keyboard,
    get_jobs_keyboard
)
from services.queue_manager import QueueJob, queue_manager
from utils.helpers import format_bytes, format_mb, calculate_storage_bar, get_days_until_expiry

logger = logging.getLogger(__name__)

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

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
    
    if not db_user:
        is_admin = user.id == ADMIN_ID
        
        if is_admin:
            await db.add_admin(user.id, user.username or "admin")
            await db.add_user(user.id, user.username or "admin", user.username or "admin")
            db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
        else:
            from keyboards.inline import get_cancel_keyboard
            await update.message.reply_text(
                "👋 ¡Bienvenido!\n\n"
                "Este bot requiere registro.\n\n"
                "📝 El admin debe agregarte con:\n"
                "`/adduser tu_alias`\n\n"
                "Después escribe /start de nuevo.",
                parse_mode="Markdown"
            )
            return
    
    stats = await db.get_user_stats(db_user["id"])
    files = await db.get_user_files(db_user["id"])
    
    text = get_user_text(db_user, stats, files)
    await update.message.reply_text(text, reply_markup=get_main_menu_keyboard())

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
    
    if not db_user:
        await query.edit_message_text("⛔ No tienes acceso.")
        return
    
    data = query.data
    
    if data == "back_main":
        await show_main_menu(query, db_user)
    
    elif data == "action_files":
        await show_files(query, db_user)
    
    elif data == "action_usage":
        await show_usage(query, db_user)
    
    elif data == "action_compress":
        await show_compress_help(query, db_user)
    
    elif data == "action_convert":
        await show_convert_help(query, db_user)
    
    elif data == "action_jobs":
        await show_jobs(query, db_user)
    
    elif data == "action_help":
        await show_help(query)
    
    elif data == "action_upload":
        await show_upload_help(query)
    
    elif data == "action_admin":
        from handlers.admin import show_admin_menu
        await show_admin_menu(query, user.id)
    
    elif data.startswith("file_"):
        await handle_file_action(query, db_user, data)
    
    elif data.startswith("user_upload_"):
        file_id = int(data.replace("user_upload_", ""))
        await handle_user_upload(query, db_user, file_id)
    
    elif data.startswith("user_del_"):
        file_id = int(data.replace("user_del_", ""))
        await handle_user_delete(query, db_user, file_id)
    
    elif data.startswith("vid_"):
        await handle_video_quality(query, db_user, data)

async def show_main_menu(query, db_user):
    stats = await db.get_user_stats(db_user["id"])
    files = await db.get_user_files(db_user["id"])
    text = get_user_text(db_user, stats, files)
    is_admin = db_user.get("telegram_id") == ADMIN_ID or db_user.get("alias", "").lower() == "admin"
    await query.edit_message_text(text, reply_markup=get_main_menu_keyboard(is_admin))

async def show_files(query, db_user):
    files = await db.get_user_files(db_user["id"])
    
    if not files:
        text = "📁 No tienes archivos.\n\nEnvíame un archivo para subirlo."
        await query.edit_message_text(text, reply_markup=get_back_main_keyboard())
        return
    
    text = "📁 Tus archivos:\n\n"
    keyboard = []
    for i, f in enumerate(files[:10], 1):
        days = get_days_until_expiry(f["created_at"])
        icon = "🎬" if f["is_video"] else "📄"
        text += f"{i}. {icon} {f['filename']}\n"
        text += f"   {format_bytes(f['size_bytes'])} | ⏱ {days}d\n"
        
        keyboard.append([
            InlineKeyboardButton(f"{icon} {f['filename'][:20]}", callback_data=f"view_{f['id']}"),
            InlineKeyboardButton(f"🗑️", callback_data=f"del_{f['id']}")
        ])
    
    if len(files) > 10:
        text += f"\n... y {len(files) - 10} más"
    
    keyboard.append([InlineKeyboardButton("◀️ Menú", callback_data="back_main")])
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def handle_user_upload(query, db_user, file_id):
    from pyrogram.types import InlineKeyboardButton
    
    file_info = await db.get_file_by_id(file_id)
    if not file_info:
        await query.answer("Archivo no encontrado", show_alert=True)
        return
    
    if file_info["user_id"] != db_user["id"]:
        await query.answer("No tienes permisos", show_alert=True)
        return
    
    from services.file_service import FileService
    from keyboards.inline import get_back_main_keyboard
    file_service = FileService(query._client)
    
    await query.edit_message_text(f"📤 Subiendo {file_info['filename']}...")

# Progress tracking to avoid duplicate messages
_progress_cache = {}

async def safe_progress(pct, chat_id):
    import hashlib
    key = f"{chat_id}"
    bar = "█" * (pct // 5) + "░" * (20 - pct // 5)
    text = f"📤 Subiendo...\n[{bar}] {pct}%"
    text_hash = hashlib.md5(text.encode()).hexdigest()
    if _progress_cache.get(key) == text_hash:
        return
    _progress_cache[key] = text_hash
    try:
        await query.edit_message_text(text)
    except:
        pass

async def up_progress(pct):
    await safe_progress(pct, query.message.chat.id)
    
    success, msg = await file_service.send_file_to_chat(
        query.from_user.id,
        file_info["filepath"],
        file_info["filename"],
        up_progress
    )
    
    if success:
        await query.edit_message_text(f"✅ Archivo enviado!\n📁 {file_info['filename']}")
    else:
        await query.edit_message_text(f"❌ Error: {msg}")

async def handle_user_delete(query, db_user, file_id):
    from keyboards.inline import get_back_main_keyboard
    
    file_info = await db.get_file_by_id(file_id)
    if not file_info:
        await query.answer("Archivo no encontrado", show_alert=True)
        return
    
    if file_info["user_id"] != db_user["id"]:
        await query.answer("No tienes permisos", show_alert=True)
        return
    
    from services.file_service import FileService
    file_service = FileService(query._client)
    
    await file_service.delete_file(file_info["filepath"])
    await db.delete_file(file_id)
    
    await query.edit_message_text(f"✅ Archivo eliminado\n{file_info['filename']}")
    await show_files(query, db_user)

async def show_usage(query, db_user):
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
    
    await query.edit_message_text(text, reply_markup=get_back_main_keyboard())

async def show_compress_help(query, db_user):
    text = (
        "📦 Comprimir Archivo\n\n"
        "Para comprimir un archivo:\n"
        "1. Sube el archivo que quieres comprimir\n"
        "2. El archivo se comprimirá automáticamente\n\n"
        "Solo soporta formato ZIP."
    )
    await query.edit_message_text(text, reply_markup=get_back_main_keyboard())

async def show_convert_help(query, db_user):
    text = (
        "🎬 Convertir Video\n\n"
        "Para convertir un video:\n"
        "1. Sube el video que quieres convertir\n"
        "2. Selecciona la calidad:\n"
        "   • 480p - Video más pequeño\n"
        "   • 720p - Mejor calidad\n\n"
        "El video reemplazará al original."
    )
    await query.edit_message_text(text, reply_markup=get_back_main_keyboard())

async def show_jobs(query, db_user):
    jobs = await db.get_user_jobs(db_user["id"])
    
    if not jobs:
        text = "📋 No tienes trabajos en cola."
    else:
        text = "📋 Tus trabajos:\n\n"
        for job in jobs:
            icons = {"pending": "⏳", "processing": "🔄", "completed": "✅", "failed": "❌"}
            icon = icons.get(job["status"], "❓")
            job_type = "📦" if job["job_type"] == "compression" else "🎬"
            text += f"{icon} {job_type} {Path(job['input_file']).name}\n"
            text += f"   {job['status']}\n\n"
    
    await query.edit_message_text(text, reply_markup=get_jobs_keyboard())

async def show_help(query):
    text = (
        "❓ Ayuda\n\n"
        "📤 Envíame archivos para subirlos.\n"
        "📥 Usa los botones para gestionarlos.\n\n"
        "📋 Comandos disponibles:\n"
        "• /start - Menú principal\n"
        "• /files - Ver archivos\n"
        "• /usage - Ver uso"
    )
    await query.edit_message_text(text, reply_markup=get_back_main_keyboard())

async def show_upload_help(query):
    text = (
        "📤 Subir Archivo\n\n"
        "Simplemente envíame el archivo que quieras subir.\n\n"
        "Puedes enviar:\n"
        "• Documentos\n"
        "• Videos\n"
        "• Imágenes"
    )
    await query.edit_message_text(text, reply_markup=get_back_main_keyboard())

async def handle_file_action(query, db_user, data):
    parts = data.split("_", 2)
    action = parts[1]
    filename = parts[2] if len(parts) > 2 else ""
    
    if action == "download":
        file = await db.get_file_by_name(db_user["id"], filename)
        if file:
            filepath = Path(file["filepath"])
            if filepath.exists():
                try:
                    with open(filepath, "rb") as f:
                        if file["is_video"]:
                            await query.message.reply_video(video=f, filename=filename)
                        else:
                            await query.message.reply_document(document=f, filename=filename)
                except Exception as e:
                    await query.message.reply_text(f"❌ Error: {e}")
            else:
                await query.message.reply_text("❌ Archivo no encontrado.")
        await show_files(query, db_user)
    
    elif action == "delete":
        file = await db.get_file_by_name(db_user["id"], filename)
        if file:
            deleted = await db.delete_file(file["id"])
            if deleted:
                await db.update_user_storage(db_user["id"], -file["size_bytes"])
                filepath = Path(file["filepath"])
                if filepath.exists():
                    filepath.unlink()
                await query.message.reply_text(f"✅ Eliminado: {filename}")
        await show_files(query, db_user)
    
    elif action == "compress":
        file = await db.get_file_by_name(db_user["id"], filename)
        if not file:
            await query.message.reply_text("❌ Archivo no encontrado.")
            return
        
        stats = await db.get_user_stats(db_user["id"])
        if db_user["max_compressions_monthly"] > 0 and stats["compressions_count"] >= db_user["max_compressions_monthly"]:
            await query.message.reply_text("❌ Límite de compresiones alcanzado.")
            return
        
        job_id = await db.add_job(db_user["id"], "compression", file["filepath"])
        position = await queue_manager.add_compression_job(QueueJob(
            job_id=job_id, user_id=db_user["id"], telegram_id=db_user["telegram_id"],
            job_type="compression", input_file=file["filepath"], filename=filename
        ))
        
        await query.message.reply_text(
            f"⏳ Comprimiendo...\n"
            f"Posición: #{position}\n"
            f"Te notify cuando esté listo."
        )
    
    elif action == "convert":
        file = await db.get_file_by_name(db_user["id"], filename)
        if not file or not file["is_video"]:
            await query.message.reply_text("❌ Video no encontrado.")
            return
        
        text = f"🎬 Selecciona calidad para:\n{filename}"
        await query.edit_message_text(text, reply_markup=get_quality_keyboard(filename))

async def handle_video_quality(query, db_user, data):
    parts = data.split("_", 2)
    quality = parts[1]
    filename = parts[2] if len(parts) > 2 else ""
    
    file = await db.get_file_by_name(db_user["id"], filename)
    if not file:
        await query.message.reply_text("❌ Video no encontrado.")
        return
    
    stats = await db.get_user_stats(db_user["id"])
    if db_user["max_video_conversions_monthly"] > 0 and stats["video_conversions_count"] >= db_user["max_video_conversions_monthly"]:
        await query.message.reply_text("❌ Límite de conversiones alcanzado.")
        return
    
    job_id = await db.add_job(db_user["id"], "video", file["filepath"], quality)
    position = await queue_manager.add_video_job(QueueJob(
        job_id=job_id, user_id=db_user["id"], telegram_id=db_user["telegram_id"],
        job_type="video", input_file=file["filepath"], output_file=quality, filename=filename
    ))
    
    await query.message.reply_text(
        f"⏳ Convirtiendo a {quality}...\n"
        f"Posición: #{position}\n"
        f"Te notify cuando esté listo."
    )
    
    await show_files(query, db_user)

async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
    
    if not db_user:
        await update.message.reply_text("⛔ No tienes acceso.")
        return
    
    document = update.message.document
    if not document:
        return
    
    available_mb = db_user["storage_limit_mb"] - db_user["current_storage_mb"]
    if document.file_size > available_mb * 1024 * 1024:
        await update.message.reply_text(f"❌ Sin espacio. Disponible: {format_bytes(available_mb * 1024 * 1024)}")
        return
    
    from services.file_service import FileService
    file_service = FileService(context.bot)
    
    await update.message.reply_text("⏳ Guardando...")
    success, filepath, size = await file_service.save_file(document, user.id)
    
    if success:
        await db.add_file(db_user["id"], document.file_name, filepath, size, False)
        await db.update_user_storage(db_user["id"], size)
        await update.message.reply_text(
            f"✅ Guardado!\n📄 {document.file_name}\n{format_bytes(size)}",
            reply_markup=get_back_main_keyboard()
        )
    else:
        await update.message.reply_text(f"❌ Error: {filepath}")

async def handle_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
    
    if not db_user:
        await update.message.reply_text("⛔ No tienes acceso.")
        return
    
    video = update.message.video
    if not video:
        return
    
    available_mb = db_user["storage_limit_mb"] - db_user["current_storage_mb"]
    if video.file_size > available_mb * 1024 * 1024:
        await update.message.reply_text(f"❌ Sin espacio.")
        return
    
    from services.file_service import FileService
    file_service = FileService(context.bot)
    
    await update.message.reply_text("⏳ Guardando video...")
    success, filepath, size = await file_service.save_file(video, user.id)
    
    if success:
        filename = video.file_name or f"video_{video.file_id}.mp4"
        await db.add_file(db_user["id"], filename, filepath, size, True)
        await db.update_user_storage(db_user["id"], size)
        
        text = (
            f"✅ Video guardado!\n"
            f"🎬 {filename}\n"
            f"{format_bytes(size)}\n\n"
            f"¿Quieres convertirlo?"
        )
        await update.message.reply_text(
            text,
            reply_markup=get_quality_keyboard(filename)
        )
    else:
        await update.message.reply_text(f"❌ Error: {filepath}")

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
    
    if not db_user:
        await update.message.reply_text("⛔ No tienes acceso.")
        return
    
    photo = update.message.photo[-1]
    if not photo:
        return
    
    available_mb = db_user["storage_limit_mb"] - db_user["current_storage_mb"]
    if photo.file_size > available_mb * 1024 * 1024:
        await update.message.reply_text(f"❌ Sin espacio.")
        return
    
    from services.file_service import FileService
    file_service = FileService(context.bot)
    
    await update.message.reply_text("⏳ Guardando imagen...")
    success, filepath, size = await file_service.save_file(photo, user.id)
    
    if success:
        filename = f"photo_{photo.file_id}.jpg"
        await db.add_file(db_user["id"], filename, filepath, size, False)
        await db.update_user_storage(db_user["id"], size)
        await update.message.reply_text(
            f"✅ Guardado!\n🖼️ {filename}\n{format_bytes(size)}",
            reply_markup=get_back_main_keyboard()
        )
    else:
        await update.message.reply_text(f"❌ Error: {filepath}")

async def registrar_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    
    if not context.args:
        await update.message.reply_text(
            "📝 Registro\n\n"
            "Uso: /registrar tu_alias\n\n"
            "Ejemplo: /registrar juan"
        )
        return
    
    alias = context.args[0].lower()
    
    db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
    if db_user:
        await update.message.reply_text("❌ Ya estás registrado.")
        return
    
    pending_user = await db.get_user_by_alias(alias)
    if not pending_user:
        await update.message.reply_text(f"❌ El alias '{alias}' no existe. Pide al admin que te registre.")
        return
    
    if pending_user["telegram_id"] != 0:
        await update.message.reply_text("❌ Este alias ya está registrado.")
        return
    
    await db.db.execute("""
        UPDATE users SET telegram_id = ?, username = ?, is_active = 1
        WHERE id = ?
    """, (user.id, user.username, pending_user["id"]))
    await db.db.commit()
    
    await update.message.reply_text(
        f"✅ ¡Registrado como {alias}!\n\n"
        "Ahora escribe /start para comenzar.",
        reply_markup=get_main_menu_keyboard()
    )

files_command = start_command
usage_command = start_command
compress_command = start_command
convert_command = start_command
delete_command = start_command
download_command = start_command
myjobs_command = start_command
menu_files = start_command
menu_usage = start_command
menu_compress = start_command
menu_convert = start_command
menu_jobs = start_command
menu_help = start_command
menu_main_callback = callback_handler
