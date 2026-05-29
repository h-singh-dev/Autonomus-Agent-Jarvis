import os
import sys
import logging
import asyncio
from logging.handlers import RotatingFileHandler
from telegram.ext import ApplicationBuilder

# Import configuration
from config import get_config

# Import internal bot/agent modules
from bot.states import StateManager
from bot.handler import setup_handlers
from agent.brain import Brain
from agent.intent_router import IntentRouter
from agent.memory import Memory
from agent.task_queue import TaskQueue
from skills.system_control import get_system_stats

# Setup directory for logs
os.makedirs("./logs", exist_ok=True)

# Configure logging with RotatingFileHandler
log_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
log_file = "./logs/jarvis.log"
rotating_handler = RotatingFileHandler(log_file, maxBytes=5 * 1024 * 1024, backupCount=3, encoding='utf-8')
rotating_handler.setFormatter(log_formatter)
rotating_handler.setLevel(logging.INFO)

console_handler = logging.StreamHandler()
console_handler.setFormatter(log_formatter)
console_handler.setLevel(logging.INFO)

logging.basicConfig(
    level=logging.INFO,
    handlers=[rotating_handler, console_handler]
)
logger = logging.getLogger('jarvis.main')

# Silence verbose polling logs from httpx and telegram
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("telegram").setLevel(logging.WARNING)


async def post_init(application) -> None:
    """Pre-init logic before the bot starts polling."""
    config = get_config()
    try:
        # Check if Google Credentials exist
        creds_exists = os.path.exists(config.google_creds_path)
        creds_status = "Available ✅" if creds_exists else "Missing ❌"
        
        # Test connection to Ollama
        brain = application.bot_data["brain"]
        ollama_running = await brain.is_ollama_available()
        ollama_status = f"Running ({config.ollama_model}) 🟢" if ollama_running else "Offline (using regex fallback) ⚠️"

        banner = (
            "🤖 **JARVIS Boot Sequence Initiated**\n\n"
            f"• **State**: SLEEPING (waiting for 'jarvis') 😴\n"
            f"• **Ollama Status**: {ollama_status}\n"
            f"• **Google Drive OAuth**: {creds_status}\n"
            f"• **Platform**: Windows 11\n\n"
            "JARVIS is ready to receive commands."
        )
        await application.bot.send_message(chat_id=config.chat_id, text=banner, parse_mode='Markdown')
        logger.info("Sent startup banner to Telegram user.")
    except Exception as e:
        logger.error(f"Error in post_init sequence: {e}")


async def post_shutdown(application) -> None:
    """Graceful shutdown logic when the bot stops polling."""
    config = get_config()
    logger.info("Initiating graceful shutdown sequence...")
    
    # 1. Notify user
    try:
        await application.bot.send_message(
            chat_id=config.chat_id, 
            text="🛑 **JARVIS going offline.** System turning off."
        )
        logger.info("Shutdown message sent to user.")
    except Exception as e:
        logger.warning(f"Could not send offline notification: {e}")

    # 2. Cleanup browser resources
    try:
        intent_router = application.bot_data["intent_router"]
        if intent_router:
            logger.info("Cleaning up browser resources...")
            await intent_router.close_browser()
            logger.info("Browser resources cleaned up.")
    except Exception as e:
        logger.error(f"Error cleaning up browser during shutdown: {e}")


def print_cli_banner(config):
    """Prints a beautiful CLI banner on startup."""
    print("=" * 60)
    print("       JARVIS LOCAL AUTONOMOUS AGENT IS STARTING UP       ")
    print("=" * 60)
    print(f"  * Config Path  : ./config.yaml")
    print(f"  * Log File     : ./logs/jarvis.log (Rotating 5MB)")
    print(f"  * Wake Word    : '{config.wake_word}'")
    print(f"  * Sleep Word   : '{config.sleep_word}'")
    print(f"  * Ollama Host  : {config.ollama_host}")
    print(f"  * Ollama Model : {config.ollama_model}")
    print(f"  * Chat Owner ID: {config.chat_id}")
    print("=" * 60)
    print("Press Ctrl+C to stop the process and exit gracefully.")
    print("=" * 60)


def main():
    """Application main entry point."""
    # 1. Load config
    config = get_config()
    print_cli_banner(config)

    # 2. Instantiate components
    state_manager = StateManager()
    brain = Brain(model=config.ollama_model, host=config.ollama_host)
    intent_router = IntentRouter()
    memory = Memory(max_entries=config.max_history)
    task_queue = TaskQueue()

    # 3. Create python-telegram-bot application using builder pattern
    # Disable concurrent updates so ConversationHandler (if added) behaves correctly
    application = (
        ApplicationBuilder()
        .token(config.bot_token)
        .concurrent_updates(False)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    # Store component references in bot_data for accessible lifecycle scopes
    application.bot_data["brain"] = brain
    application.bot_data["intent_router"] = intent_router

    # 4. Set up command and message handlers
    setup_handlers(
        application=application,
        state_manager=state_manager,
        brain=brain,
        intent_router=intent_router,
        memory=memory,
        task_queue=task_queue
    )

    # 5. Start long polling
    logger.info("Starting Telegram long polling...")
    application.run_polling(
        drop_pending_updates=True,
        poll_interval=1.0,
        bootstrap_retries=-1
    )


if __name__ == '__main__':
    try:
        # Create and set event loop for Python 3.12+ compatibility
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
        main()
    except KeyboardInterrupt:
        logger.info("Process interrupted. Exiting.")
        sys.exit(0)
