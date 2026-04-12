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
    get_file_actions_keyboard,
    get_video_quality_keyboard,
    get_jobs_keyboard,
    get_back_keyboard
)
from services.queue_manager import QueueJob, queue_manager
from services.file_service import FileService
from utils.helpers import (
    format_bytes,
    format_mb,
    calculate_storage_bar,
    format_datetime,
    get_days_until_expiry,
    is_video_file,
    validate_alias
)

logger = logging.getLogger(__name__)

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await db.get_user_by_telegram_id(user.id)
    
    if not db_user:
        is_admin = user.id == ADMIN_ID
        
        if is_admin:
            await db.add_admin(user.id, user.username or "admin")
            success = await db.add_user(user.id, user.username or "admin", "admin")
            
            if success:
                db_user = await db.get_user_by_telegram_id(user.id)
            else:
                db_user = await db.get_user_by_telegram_id(user.id)
        else:
            await update.message.reply_text(
                "⛔ No tienes acceso a este bot.\n\n"
                "Contacta con el administrador para registrarte."
            )
            return
    
    is_admin = user.id == ADMIN_ID
    
    welcome_text = (
        f"👋 ¡Hola {db_user['alias']}!\n\n"
        f"📦 Plan: {db_user['plan_name']}\n"
        f"💾 Almacenamiento: {format_mb(db_user['current_storage_mb'])} / {format_mb(db_user['storage_limit_mb'])}\n\n"
        "Selecciona una opción:"
    )
    
    await update.message.reply_text(
        welcome_text,
        reply_markup=get_main_menu_keyboard(is_admin=is_admin)
    )

async def menu_files(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    db_user = await db.get_user_by_telegram_id(user.id)
    
    if not db_user:
        await query.edit_message_text("⛔ Sin acceso.")
        return
    
    files = await db.get_user_files(db_user["id"])
    
    if not files:
        text = "📁 No tienes archivos.\n\nEnvíame un archivo para subirlo."
    else:
        text = "📁 Tus archivos:\n\n"
        for i, file in enumerate(files[:10], 1):
            days_left = get_days_until_expiry(file["created_at"])
            video_icon = "🎬" if file["is_video"] else "📄"
            text += f"{i}. {video_icon} {file['filename']}\n"
            text += f"   📦 {format_bytes(file['size_bytes'])} | ⏱ {days_left}d\n\n"
    
    keyboard = [[InlineKeyboardButton("◀️ Volver", callback_data="menu_main")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def menu_usage(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    db_user = await db.get_user_by_telegram_id(user.id)
    
    if not db_user:
        await query.edit_message_text("⛔ Sin acceso.")
        return
    
    stats = await db.get_user_stats(db_user["id"])
    files = await db.get_user_files(db_user["id"])
    
    storage_bar = calculate_storage_bar(db_user["current_storage_mb"], db_user["storage_limit_mb"])
    storage_percentage = (db_user["current_storage_mb"] / db_user["storage_limit_mb"]) * 100 if db_user["storage_limit_mb"] > 0 else 0
    
    compress_limit = "∞" if db_user["max_compressions_monthly"] == 0 else str(db_user["max_compressions_monthly"])
    video_limit = "∞" if db_user["max_video_conversions_monthly"] == 0 else str(db_user["max_video_conversions_monthly"])
    
    compress_used = stats["compressions_count"]
    video_used = stats["video_conversions_count"]
    
    text = (
        "📊 Tu Uso de Almacenamiento\n\n"
        f"┌────────────────────────────────┐\n"
        f"│ Plan: {db_user['plan_name']:<20} │\n"
        f"│ Storage: {format_mb(db_user['current_storage_mb'])} / {format_mb(db_user['storage_limit_mb']):<10} │\n"
        f"│ █{storage_bar} {storage_percentage:.1f}%│\n"
        f"├────────────────────────────────┤\n"
        f"│ Límites del Plan:              │\n"
        f"│ Compresiones: {compress_used} / {compress_limit:<12} │\n"
        f"│ Videos: {video_used} / {video_limit:<15} │\n"
        f"├────────────────────────────────┤\n"
        f"│ Archivos: {len(files):<18} │\n"
        f"│ Vencen en: 3 días              │\n"
        f"└────────────────────────────────┘"
    )
    
    keyboard = [[InlineKeyboardButton("◀️ Volver", callback_data="menu_main")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def menu_compress(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    db_user = await db.get_user_by_telegram_id(user.id)
    
    if not db_user:
        await query.edit_message_text("⛔ Sin acceso.")
        return
    
    text = (
        "📦 Comprimir Archivo\n\n"
        "Para comprimir un archivo:\n"
        "1. Envíame el archivo que quieres comprimir\n"
        "2. Usa /compress <nombre_del_archivo>\n\n"
        "El archivo se comprimirá en formato ZIP."
    )
    
    keyboard = [[InlineKeyboardButton("◀️ Volver", callback_data="menu_main")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def menu_convert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    text = (
        "🎬 Convertir Video\n\n"
        "Para convertir un video:\n"
        "1. Envíame el video que quieres convertir\n"
        "2. Usa /convert <nombre_del_video> <480p|720p>\n\n"
        "Calidades disponibles:\n"
        "• 480p - Mejor compresión (~30% del tamaño)\n"
        "• 720p - Mejor calidad (~50% del tamaño)"
    )
    
    keyboard = [[InlineKeyboardButton("◀️ Volver", callback_data="menu_main")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def menu_jobs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    db_user = await db.get_user_by_telegram_id(user.id)
    
    if not db_user:
        await query.edit_message_text("⛔ Sin acceso.")
        return
    
    jobs = await db.get_user_jobs(db_user["id"])
    
    if not jobs:
        text = "📋 No tienes trabajos en cola."
    else:
        text = "📋 Tus trabajos:\n\n"
        for job in jobs:
            status_icon = {"pending": "⏳", "processing": "🔄", "completed": "✅", "failed": "❌"}.get(job["status"], "❓")
            job_type = "📦 Comp" if job["job_type"] == "compression" else "🎬 Video"
            text += f"{status_icon} {job_type} - {job['input_file']}\n"
            text += f"   Estado: {job['status']}\n\n"
    
    keyboard = [[InlineKeyboardButton("◀️ Volver", callback_data="menu_main")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def menu_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    text = (
        "❓ Ayuda\n\n"
        "📋 Comandos disponibles:\n\n"
        "/start - Iniciar bot\n"
        "/files - Ver mis archivos\n"
        "/usage - Ver uso de almacenamiento\n"
        "/compress <archivo> - Comprimir archivo\n"
        "/convert <video> <480p|720p> - Convertir video\n"
        "/delete <archivo> - Eliminar archivo\n"
        "/download <archivo> - Descargar archivo\n"
        "/myjobs - Ver trabajos en cola\n\n"
        "📤 Para subir archivos, simplemente envíalos al chat."
    )
    
    keyboard = [[InlineKeyboardButton("◀️ Volver", callback_data="menu_main")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def menu_main_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user = query.from_user
    db_user = await db.get_user_by_telegram_id(user.id)
    
    if not db_user:
        await query.edit_message_text("⛔ No tienes acceso.")
        return
    
    text = (
        f"👋 ¡Hola {db_user['alias']}!\n\n"
        f"📦 Plan: {db_user['plan_name']}\n"
        f"💾 Almacenamiento: {format_mb(db_user['current_storage_mb'])} / {format_mb(db_user['storage_limit_mb'])}\n\n"
        "Selecciona una opción:"
    )
    
    await query.edit_message_text(text, reply_markup=get_main_menu_keyboard())

async def files_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await db.get_user_by_telegram_id(user.id)
    
    if not db_user:
        await update.message.reply_text("⛔ No tienes acceso.")
        return
    
    files = await db.get_user_files(db_user["id"])
    
    if not files:
        await update.message.reply_text("📁 No tienes archivos. Envíame archivos para subirlos.")
        return
    
    text = "📁 Tus archivos:\n\n"
    for i, file in enumerate(files[:15], 1):
        days_left = get_days_until_expiry(file["created_at"])
        video_icon = "🎬" if file["is_video"] else "📄"
        text += f"{i}. {video_icon} {file['filename']}\n"
        text += f"   {format_bytes(file['size_bytes'])} | ⏱ {days_left}d restantes\n\n"
    
    await update.message.reply_text(text)

async def usage_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await db.get_user_by_telegram_id(user.id)
    
    if not db_user:
        await update.message.reply_text("⛔ No tienes acceso.")
        return
    
    stats = await db.get_user_stats(db_user["id"])
    files = await db.get_user_files(db_user["id"])
    
    storage_bar = calculate_storage_bar(db_user["current_storage_mb"], db_user["storage_limit_mb"])
    storage_percentage = (db_user["current_storage_mb"] / db_user["storage_limit_mb"]) * 100 if db_user["storage_limit_mb"] > 0 else 0
    
    compress_limit = "∞" if db_user["max_compressions_monthly"] == 0 else str(db_user["max_compressions_monthly"])
    video_limit = "∞" if db_user["max_video_conversions_monthly"] == 0 else str(db_user["max_video_conversions_monthly"])
    
    compress_used = stats["compressions_count"]
    video_used = stats["video_conversions_count"]
    
    text = (
        f"📊 Tu Uso de Almacenamiento\n\n"
        f"Plan: {db_user['plan_name']}\n"
        f"Storage: {format_mb(db_user['current_storage_mb'])} / {format_mb(db_user['storage_limit_mb'])}\n"
        f"[{storage_bar}] {storage_percentage:.1f}%\n\n"
        f"Compresiones: {compress_used} / {compress_limit}\n"
        f"Videos: {video_used} / {video_limit}\n\n"
        f"Archivos: {len(files)}\n"
        f"Vencen en: 3 días"
    )
    
    await update.message.reply_text(text)

async def compress_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await db.get_user_by_telegram_id(user.id)
    
    if not db_user:
        await update.message.reply_text("⛔ No tienes acceso.")
        return
    
    if not context.args:
        await update.message.reply_text("📦 Uso: /compress <nombre_del_archivo>\n\nEjemplo: /compress documento.pdf")
        return
    
    filename = " ".join(context.args)
    file = await db.get_file_by_name(db_user["id"], filename)
    
    if not file:
        await update.message.reply_text(f"❌ No se encontró el archivo: {filename}")
        return
    
    stats = await db.get_user_stats(db_user["id"])
    if db_user["max_compressions_monthly"] > 0 and stats["compressions_count"] >= db_user["max_compressions_monthly"]:
        await update.message.reply_text("❌ Has alcanzado el límite de compresiones este mes.")
        return
    
    job_id = await db.add_job(db_user["id"], "compression", file["filepath"])
    position = await queue_manager.add_compression_job(QueueJob(
        job_id=job_id,
        user_id=db_user["id"],
        telegram_id=user.id,
        job_type="compression",
        input_file=file["filepath"],
        output_file=None,
        filename=filename
    ))
    
    await update.message.reply_text(
        f"⏳ Archivo agregado a la cola de compresión\n"
        f"Posición: #{position}\n\n"
        f"Te notify cuando esté listo."
    )

async def convert_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await db.get_user_by_telegram_id(user.id)
    
    if not db_user:
        await update.message.reply_text("⛔ No tienes acceso.")
        return
    
    if len(context.args) < 2:
        await update.message.reply_text(
            "🎬 Uso: /convert <nombre_video> <480p|720p>\n\n"
            "Ejemplo: /convert video.mp4 720p"
        )
        return
    
    filename = context.args[0]
    quality = context.args[1].lower()
    
    if quality not in ["480p", "720p"]:
        await update.message.reply_text("❌ Calidad no válida. Usa 480p o 720p.")
        return
    
    file = await db.get_file_by_name(db_user["id"], filename)
    
    if not file:
        await update.message.reply_text(f"❌ No se encontró el video: {filename}")
        return
    
    if not file["is_video"]:
        await update.message.reply_text("❌ Este archivo no es un video.")
        return
    
    stats = await db.get_user_stats(db_user["id"])
    if db_user["max_video_conversions_monthly"] > 0 and stats["video_conversions_count"] >= db_user["max_video_conversions_monthly"]:
        await update.message.reply_text("❌ Has alcanzado el límite de conversiones este mes.")
        return
    
    job_id = await db.add_job(db_user["id"], "video", file["filepath"], quality)
    position = await queue_manager.add_video_job(QueueJob(
        job_id=job_id,
        user_id=db_user["id"],
        telegram_id=user.id,
        job_type="video",
        input_file=file["filepath"],
        output_file=quality,
        filename=filename
    ))
    
    await update.message.reply_text(
        f"⏳ Video agregado a la cola de conversión ({quality})\n"
        f"Posición: #{position}\n\n"
        f"Te notify cuando esté listo."
    )

async def delete_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await db.get_user_by_telegram_id(user.id)
    
    if not db_user:
        await update.message.reply_text("⛔ No tienes acceso.")
        return
    
    if not context.args:
        await update.message.reply_text("🗑️ Uso: /delete <nombre_del_archivo>")
        return
    
    filename = " ".join(context.args)
    file = await db.get_file_by_name(db_user["id"], filename)
    
    if not file:
        await update.message.reply_text(f"❌ No se encontró: {filename}")
        return
    
    deleted_file = await db.delete_file(file["id"])
    if deleted_file:
        await db.update_user_storage(db_user["id"], -file["size_bytes"])
        
        from pathlib import Path
        filepath = Path(file["filepath"])
        if filepath.exists():
            filepath.unlink()
        
        await update.message.reply_text(f"✅ Archivo eliminado: {filename}")
    else:
        await update.message.reply_text("❌ Error al eliminar.")

async def download_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await db.get_user_by_telegram_id(user.id)
    
    if not db_user:
        await update.message.reply_text("⛔ No tienes acceso.")
        return
    
    if not context.args:
        await update.message.reply_text("📥 Uso: /download <nombre_del_archivo>")
        return
    
    filename = " ".join(context.args)
    file = await db.get_file_by_name(db_user["id"], filename)
    
    if not file:
        await update.message.reply_text(f"❌ No se encontró: {filename}")
        return
    
    from pathlib import Path
    filepath = Path(file["filepath"])
    
    if not filepath.exists():
        await update.message.reply_text("❌ El archivo ya no existe en el servidor.")
        return
    
    try:
        if file["is_video"]:
            with open(filepath, "rb") as f:
                await update.message.reply_video(
                    video=f,
                    filename=filename,
                    caption=f"📥 {filename}\n{format_bytes(file['size_bytes'])}"
                )
        else:
            with open(filepath, "rb") as f:
                await update.message.reply_document(
                    document=f,
                    filename=filename,
                    caption=f"📥 {filename}\n{format_bytes(file['size_bytes'])}"
                )
    except Exception as e:
        await update.message.reply_text(f"❌ Error al enviar: {str(e)}")

async def myjobs_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await db.get_user_by_telegram_id(user.id)
    
    if not db_user:
        await update.message.reply_text("⛔ No tienes acceso.")
        return
    
    jobs = await db.get_user_jobs(db_user["id"])
    
    if not jobs:
        await update.message.reply_text("📋 No tienes trabajos en cola.")
        return
    
    text = "📋 Tus trabajos:\n\n"
    for job in jobs:
        status_icon = {"pending": "⏳", "processing": "🔄", "completed": "✅", "failed": "❌"}.get(job["status"], "❓")
        job_type = "📦 Comp" if job["job_type"] == "compression" else "🎬 Video"
        text += f"{status_icon} {job_type} - {Path(job['input_file']).name}\n"
        text += f"   Estado: {job['status']} | Pos: #{job['position']}\n\n"
    
    await update.message.reply_text(text)
