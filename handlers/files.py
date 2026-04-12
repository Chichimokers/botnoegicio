"""
Handlers para gestión de archivos (upload)
"""
import logging
from pathlib import Path
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, MessageHandler, filters

from database import db
from services.file_service import FileService
from utils.helpers import format_bytes, is_video_file

logger = logging.getLogger(__name__)

async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
    
    if not db_user:
        await update.message.reply_text("⛔ No tienes acceso a este bot.")
        return
    
    document = update.message.document
    
    if not document:
        return
    
    db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
    available_mb = db_user["storage_limit_mb"] - db_user["current_storage_mb"]
    
    if document.file_size > available_mb * 1024 * 1024:
        await update.message.reply_text(
            f"❌ No tienes espacio suficiente.\n"
            f"Disponible: {format_bytes(available_mb * 1024 * 1024)}"
        )
        return
    
    file_service = FileService(context.bot)
    msg = await update.message.reply_text("📥 Descargando archivo...")
    
    async def dl_progress(pct):
        try:
            bar = "█" * (pct // 5) + "░" * (20 - pct // 5)
            await msg.edit_text(f"📥 Descargando...\n[{bar}] {pct}%")
        except:
            pass
    
    success, filepath, file_size = await file_service.save_file(document, user.id, dl_progress)
    
    if success:
        await db.add_file(db_user["id"], document.file_name, filepath, file_size, False)
        await db.update_user_storage(db_user["id"], file_size)
        
        await msg.edit_text(
            f"✅ Archivo guardado:\n"
            f"📄 {document.file_name}\n"
            f"📦 {format_bytes(file_size)}"
        )
    else:
        await msg.edit_text(f"❌ Error: {filepath}")

async def handle_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
    
    if not db_user:
        await update.message.reply_text("⛔ No tienes acceso a este bot.")
        return
    
    video = update.message.video
    
    if not video:
        return
    
    db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
    available_mb = db_user["storage_limit_mb"] - db_user["current_storage_mb"]
    
    if video.file_size > available_mb * 1024 * 1024:
        await update.message.reply_text(
            f"❌ No tienes espacio suficiente.\n"
            f"Disponible: {format_bytes(available_mb * 1024 * 1024)}"
        )
        return
    
    file_service = FileService(context.bot)
    msg = await update.message.reply_text("📥 Descargando video...")
    
    async def dl_progress(pct):
        try:
            bar = "█" * (pct // 5) + "░" * (20 - pct // 5)
            await msg.edit_text(f"📥 Descargando video...\n[{bar}] {pct}%")
        except:
            pass
    
    success, filepath, file_size = await file_service.save_file(video, user.id, dl_progress)
    
    if success:
        filename = video.file_name or f"video_{video.file_id}.mp4"
        await db.add_file(db_user["id"], filename, filepath, file_size, True)
        await db.update_user_storage(db_user["id"], file_size)
        
        await msg.edit_text(
            f"✅ Video guardado:\n"
            f"🎬 {filename}\n"
            f"📦 {format_bytes(file_size)}"
        )
    else:
        await msg.edit_text(f"❌ Error: {filepath}")

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
    
    if not db_user:
        await update.message.reply_text("⛔ No tienes acceso a este bot.")
        return
    
    photo = update.message.photo[-1]
    
    if not photo:
        return
    
    db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
    available_mb = db_user["storage_limit_mb"] - db_user["current_storage_mb"]
    
    if photo.file_size > available_mb * 1024 * 1024:
        await update.message.reply_text(
            f"❌ No tienes espacio suficiente.\n"
            f"Disponible: {format_bytes(available_mb * 1024 * 1024)}"
        )
        return
    
    file_service = FileService(context.bot)
    msg = await update.message.reply_text("📥 Descargando imagen...")
    
    async def dl_progress(pct):
        try:
            bar = "█" * (pct // 5) + "░" * (20 - pct // 5)
            await msg.edit_text(f"📥 Descargando imagen...\n[{bar}] {pct}%")
        except:
            pass
    
    success, filepath, file_size = await file_service.save_file(photo, user.id, dl_progress)
    
    if success:
        filename = f"photo_{photo.file_id}.jpg"
        await db.add_file(db_user["id"], filename, filepath, file_size, False)
        await db.update_user_storage(db_user["id"], file_size)
        
        await msg.edit_text(
            f"✅ Imagen guardada:\n"
            f"🖼️ {filename}\n"
            f"📦 {format_bytes(file_size)}"
        )
    else:
        await msg.edit_text(f"❌ Error: {filepath}")
