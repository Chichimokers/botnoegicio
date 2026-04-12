"""
Bot de Telegram - Gestión de Archivos con Pyrogram
Entry point principal del bot
"""
import logging
import asyncio
from pyrogram import Client, filters

# Filtros personalizados para comandos
def command_filter(commands):
    return filters.text & filters.command(commands)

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
    in_memory=True,
    workdir="."
)

# Handler de debug para TODOS los mensajes
@app.on_message()
async def debug_all_messages(client, message):
    print(f"📥 MENSAJE: from={message.from_user.id} @{message.from_user.username} text={message.text}")
    
    if message.text and message.text.startswith("/"):
        if message.text == "/start":
            await start_command(client, message)
        elif message.text == "/admin":
            await admin_command(client, message)
        elif message.text == "/registrar":
            await registrar_command(client, message)
        else:
            print(f"⚠️ Comando desconocido: {message.text}")
    elif message.text:
        await message.reply("🤖 Bot operativo. Usa /start para comenzar.")

async def post_start():
    pass  # Ya no necesario, se ejecuta en main()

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
                parse_mode="Markdown"
            )
            return None
    return db_user

@app.on_message(filters.command("start"))
async def start_command(client, message):
    try:
        print(f"📩 Comando /start de: {message.from_user.id} (@{message.from_user.username})")
        db_user = await check_user(client, message)
        if not db_user:
            return
        
        stats = await db.get_user_stats(db_user["id"])
        files = await db.get_user_files(db_user["id"])
        
        text = get_user_text(db_user, stats, files)
        is_admin = db_user.get("telegram_id") == ADMIN_ID or db_user.get("alias", "").lower() == "admin"
        
        await message.reply(text, reply_markup=get_main_menu_keyboard(is_admin))
        print(f"✅ Respuesta enviada a @{message.from_user.username}")
    except Exception as e:
        print(f"❌ Error en start_command: {e}")
        import traceback
        traceback.print_exc()

@app.on_message(filters.command("admin"))
async def admin_command(client, message):
    try:
        if message.from_user.id != ADMIN_ID:
            await message.reply("⛔ Solo el administrador.")
            return
        
        text = "⚙️ Panel de Administración\n\nSelecciona una opción:"
        await message.reply(text, reply_markup=get_admin_menu_keyboard())
    except Exception as e:
        print(f"❌ Error en admin_command: {e}")
        import traceback
        traceback.print_exc()

@app.on_message()
async def any_message(client, message):
    print(f"📨 Mensaje recibido: {message.text or message.media or message.from_user.id}")

@app.on_message(filters.command("registrar"))
async def registrar_command(client, message):
    db_user = await check_user(client, message)
    if not db_user:
        return
    await message.reply("✅ Ya estás registrado!")

# Handlers de medios - solo para when message has specific types
@app.on_message(filters.document | filters.video | filters.photo)
async def handle_media(client, message):
    try:
        if message.document:
            await handle_document(client, message)
        elif message.video:
            await handle_video(client, message)
        elif message.photo:
            await handle_photo(client, message)
    except Exception as e:
        print(f"❌ Error en handle_media: {e}")
        import traceback
        traceback.print_exc()

async def handle_document(client, message):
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

async def handle_video(client, message):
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

async def handle_photo(client, message):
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
    await callback.answer()
    
    user = callback.from_user
    data = callback.data
    
    db_user = await db.get_user_by_telegram_id_or_username(user.id, user.username or "")
    
    if not db_user:
        await callback.message.edit("⛔ No tienes acceso.")
        return
    
    if user.id != ADMIN_ID and (data.startswith("admin_") or data == "action_admin"):
        await callback.message.edit("⛔ Solo el administrador.")
        return
    
    if data == "back_main":
        await show_main_menu(client, callback, db_user)
    elif data == "action_files":
        await show_files(client, callback, db_user)
    elif data == "action_usage":
        await show_usage(client, callback, db_user)
    elif data == "action_compress":
        await show_compress_help(client, callback, db_user)
    elif data == "action_convert":
        await show_convert_help(client, callback, db_user)
    elif data == "action_jobs":
        await show_jobs(client, callback, db_user)
    elif data == "action_help":
        await show_help(client, callback)
    elif data == "action_upload":
        await show_upload_help(client, callback)
    elif data == "action_admin":
        await callback.message.edit("⚙️ Panel de Administración\n\nSelecciona una opción:", reply_markup=get_admin_menu_keyboard())
    elif data.startswith("file_"):
        await handle_file_action(client, callback, db_user, data)
    elif data.startswith("vid_"):
        await handle_video_quality(client, callback, db_user, data)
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
    else:
        await callback.answer("Función en desarrollo", show_alert=True)

async def show_main_menu(client, callback, db_user):
    stats = await db.get_user_stats(db_user["id"])
    files = await db.get_user_files(db_user["id"])
    text = get_user_text(db_user, stats, files)
    is_admin = db_user.get("telegram_id") == ADMIN_ID or db_user.get("alias", "").lower() == "admin"
    await callback.message.edit(text, reply_markup=get_main_menu_keyboard(is_admin))

async def show_files(client, callback, db_user):
    files = await db.get_user_files(db_user["id"])
    
    if not files:
        text = "📁 No tienes archivos.\n\nEnvíame un archivo para subirlo."
        await callback.message.edit(text, reply_markup=get_back_main_keyboard())
        return
    
    text = "📁 Tus archivos:\n\n"
    for i, f in enumerate(files[:10], 1):
        days = get_days_until_expiry(f["created_at"])
        icon = "🎬" if f["is_video"] else "📄"
        text += f"{i}. {icon} {f['filename']}\n"
        text += f"   {format_bytes(f['size_bytes'])} | ⏱ {days}d\n\n"
    
    if len(files) > 10:
        text += f"... y {len(files) - 10} más"
    
    await callback.message.edit(text, reply_markup=get_back_main_keyboard())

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
    
    await callback.message.edit(text, reply_markup=get_back_main_keyboard())

async def show_compress_help(client, callback, db_user):
    text = (
        "📦 Comprimir Archivo\n\n"
        "Para comprimir un archivo:\n"
        "1. Sube el archivo que quieres comprimir\n"
        "2. El archivo se comprimirá automáticamente\n\n"
        "Solo soporta formato ZIP."
    )
    await callback.message.edit(text, reply_markup=get_back_main_keyboard())

async def show_convert_help(client, callback, db_user):
    text = (
        "🎬 Convertir Video\n\n"
        "Selecciona la calidad de conversión:\n"
        "• 480p - Video más pequeño\n"
        "• 720p - Mejor calidad\n\n"
        "Envíame un video para convertirlo."
    )
    await callback.message.edit(text, reply_markup=get_back_main_keyboard())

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
    await callback.message.edit(text, reply_markup=get_back_main_keyboard())

async def show_upload_help(client, callback):
    text = "📤 Subir Archivo\n\nEnvíame el archivo que quieres subir."
    await callback.message.edit(text, reply_markup=get_back_main_keyboard())

async def show_stats(client, callback):
    users = await db.get_all_users()
    text = f"📊 Estadísticas\n\n👥 Usuarios: {len(users)}"
    await callback.message.edit(text, reply_markup=get_back_admin_keyboard())

async def show_all_users(client, callback):
    users = await db.get_all_users()
    
    if not users:
        await callback.message.edit("👥 No hay usuarios.", reply_markup=get_back_admin_keyboard())
        return
    
    text = "👥 Todos los usuarios:\n\n"
    for u in users[:10]:
        status = "✅" if u["is_active"] else "❌"
        text += f"{status} @{u['alias']} - {u.get('plan_name', 'Sin plan')}\n"
    
    await callback.message.edit(text, reply_markup=get_back_admin_keyboard())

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
        await callback.message.edit(f"¿Eliminar {filename}?", reply_markup=get_confirm_keyboard("delete", filename))
    elif action == "filecompress":
        await callback.message.reply("⏳ Comprimiendo archivo...")
    elif action == "fileconvert":
        await callback.message.edit("Selecciona calidad:", reply_markup=get_quality_keyboard(filename))

async def handle_video_quality(client, callback, db_user, data):
    parts = data.split("_", 2)
    if len(parts) >= 3:
        quality = parts[1]
        filename = parts[2]
        await callback.message.edit(f"⏳ Convirtiendo a {quality}...")
        await callback.answer("Conversión iniciada", show_alert=True)
    else:
        await callback.answer("Datos inválidos", show_alert=True)

def main():
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN no está configurado en .env")
        return
    
    logger.info("Iniciando bot con Pyrogram...")
    ensure_directories()
    
    import asyncio
    
    async def init_and_run():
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
        
        print("✅ Bot iniciado correctamente!")
        print("📡 Esperando mensajes...")
        
        await app.start()
        
        me = await app.get_me()
        print(f"🤖 Bot conectado: @{me.username}")
        
        await asyncio.Event().wait()
    
    try:
        asyncio.run(init_and_run())
    except KeyboardInterrupt:
        print("Bot detenido por usuario")
    except Exception as e:
        logger.error(f"Error fatal: {e}")
        print(f"Error fatal: {e}")

if __name__ == "__main__":
    main()