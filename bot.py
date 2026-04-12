"""
Bot de Telegram - Gestión de Archivos
Entry point principal del bot
"""
import logging
import sys
from telegram import __version__ as TG_VER
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
    ConversationHandler
)

from config import BOT_TOKEN, ADMIN_ID, ensure_directories
from database import db
from services.queue_manager import queue_manager
from scheduler.tasks import start_scheduler, cleanup_on_startup
from handlers.admin import (
    admin_command,
    admin_callback,
    handle_text_input,
    WAITING_ALIAS, WAITING_PLAN, WAITING_USER, WAITING_STORAGE,
    WAITING_COMPRESSIONS, WAITING_VIDEOS
)
from handlers.user import (
    start_command,
    callback_handler,
    handle_document,
    handle_video,
    handle_photo,
    registrar_command
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

async def post_init(application: Application):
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
    
    logger.info("Bot iniciado correctamente!")

async def post_shutdown(application: Application):
    logger.info("Deteniendo workers...")
    await queue_manager.stop()
    logger.info("Cerrando base de datos...")
    await db.close()
    logger.info("Bot detenido.")

def main():
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN no está configurado en .env")
        sys.exit(1)
    
    logger.info(f"Iniciando bot... python-telegram-bot {TG_VER}")
    ensure_directories()
    
    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )
    
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("admin", admin_command)],
        states={
            WAITING_ALIAS: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_input)],
            WAITING_COMPRESSIONS: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_input)],
            WAITING_VIDEOS: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_input)],
        },
        fallbacks=[]
    )
    
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("registrar", registrar_command))
    application.add_handler(conv_handler)
    
    application.add_handler(CallbackQueryHandler(callback_handler))
    application.add_handler(CallbackQueryHandler(admin_callback))
    
    application.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    application.add_handler(MessageHandler(filters.VIDEO, handle_video))
    application.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    
    logger.info("Handlers registrados. Ejecutando bot...")
    application.run_polling()

if __name__ == "__main__":
    main()
