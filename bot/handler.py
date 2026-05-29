import logging
import asyncio
from datetime import datetime
from telegram import Update
from telegram.ext import CommandHandler, MessageHandler, filters, ContextTypes
from telegram.constants import ChatAction

# Import security and states
from bot.auth import authorized
from bot.states import AgentState
from config import get_config
from skills.system_control import get_system_stats

logger = logging.getLogger('jarvis.handler')

# Global references for handlers (injected via setup_handlers)
_state_manager = None
_brain = None
_intent_router = None
_memory = None
_task_queue = None

@authorized
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /start command."""
    welcome_text = (
        "🤖 **JARVIS Personal AI Agent v1.0**\n\n"
        "Status: System Online (Local Windows PC)\n\n"
        "Available Commands:\n"
        "• `/start` - Welcome & command list\n"
        "• `/status` - Agent state & hardware specs (CPU/RAM/GPU)\n"
        "• `/wake` - Force wake JARVIS\n"
        "• `/sleep` - Put JARVIS to sleep\n"
        "• `/history` - View last 10 commands run\n"
        "• `/cancel` - Stop the active running task\n"
        "• `/help` - Usage examples for key flows\n\n"
        "Say **'jarvis'** in chat to wake me up, and **'sleep'** to put me back to sleep."
    )
    await update.message.reply_text(welcome_text, parse_mode='Markdown')

@authorized
async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /status command."""
    current_state = "AWAKE 🟢" if _state_manager.is_awake() else "SLEEPING 😴"
    
    # Get system stats
    stats = get_system_stats()
    
    status_text = (
        f"👤 **JARVIS Agent Status**\n"
        f"• **Current State**: {current_state}\n"
        f"• **Queue Busy**: {'Yes ⏳' if _task_queue.is_running() else 'No ✅'}\n\n"
        f"{stats}"
    )
    await update.message.reply_text(status_text, parse_mode='Markdown')

@authorized
async def wake_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /wake command."""
    changed = await _state_manager.wake()
    if changed:
        await update.message.reply_text("🟢 JARVIS online. Standing by for commands, sir.")
    else:
        await update.message.reply_text("🟢 JARVIS is already awake and listening.")

@authorized
async def sleep_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /sleep command."""
    changed = await _state_manager.sleep()
    if changed:
        await update.message.reply_text("😴 JARVIS entering sleep mode. Say 'jarvis' to wake me.")
    else:
        await update.message.reply_text("😴 JARVIS is already in sleep mode.")

@authorized
async def history_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /history command."""
    history = _memory.get_history(10)
    if not history:
        await update.message.reply_text("📝 No command history recorded yet.")
        return
        
    lines = ["📝 **Last 10 Commands:**"]
    for idx, entry in enumerate(history, 1):
        ts = datetime.fromisoformat(entry['timestamp']).strftime('%H:%M:%S')
        lines.append(
            f"{idx}. `[{ts}]` Message: *\"{entry['message']}\"* -> Intent: `{entry['intent']}`\n"
            f"   Result: {entry['result']}"
        )
    await update.message.reply_text("\n\n".join(lines), parse_mode='Markdown')

@authorized
async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /cancel command."""
    if _task_queue.is_running():
        cancelled = await _task_queue.cancel()
        if cancelled:
            await update.message.reply_text("🛑 Active task cancelled successfully.")
        else:
            await update.message.reply_text("⚠️ Could not cancel active task.")
    else:
        await update.message.reply_text("✅ No active task is running.")

@authorized
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /help command."""
    help_text = (
        "💡 **JARVIS Interaction Examples**\n\n"
        "Here are the core tasks I can perform for you:\n\n"
        "1. 📁 **Google Drive & Telegram Transfer**\n"
        "   _\"download annual_report.pdf from my drive and send it to me\"_\n"
        "   _\"upload downloads/data.xlsx to drive\"_\n\n"
        "2. 🧭 **Web Browsing (Playwright)**\n"
        "   _\"open chrome and go to youtube.com\"_\n"
        "   _\"navigate to wikipedia.org and download python cheat sheet\"_\n\n"
        "3. 🖥️ **Desktop System Control**\n"
        "   _\"open notepad\"_ or _\"open vscode\"_\n"
        "   _\"close chrome\"_\n"
        "   _\"take a screenshot and send it\"_\n"
        "   _\"run command dir\"_\n\n"
        "4. 🗃️ **File Manager**\n"
        "   _\"what files are in my downloads folder\"_\n"
        "   _\"find files matching draft in downloads\"_\n"
    )
    await update.message.reply_text(help_text, parse_mode='Markdown')

@authorized
async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Main message handler processing natural language commands."""
    if not update.message or not update.message.text:
        return
        
    text = update.message.text.strip()
    text_lower = text.lower()
    config = get_config()

    # 1. Wake word detection
    if config.wake_word.lower() in text_lower:
        await _state_manager.wake()
        await update.message.reply_text("🟢 JARVIS online. How can I help, sir?")
        return

    # 2. Sleep word detection
    if config.sleep_word.lower() in text_lower:
        await _state_manager.sleep()
        await update.message.reply_text("😴 JARVIS going to sleep. Say 'jarvis' to wake me.")
        return

    # 3. Check State
    if not _state_manager.is_awake():
        # Silently ignore or send sleeping notification (as per user review option)
        # We reply with a prompt to wake.
        await update.message.reply_text("😴 JARVIS is currently sleeping. Say 'jarvis' to wake me up.")
        return

    # 4. Process command
    try:
        # Show thinking indicator
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, action=ChatAction.TYPING)
        
        # Call Local Ollama / Regex fallback to parse intent
        intent_result = await _brain.parse_intent(text)
        
        confidence = intent_result.get("confidence", 0.0)
        reply = intent_result.get("reply", "Understood.")

        # Low confidence check
        if confidence < 0.5:
            await update.message.reply_text(
                f"❓ Confidence is low ({confidence:.2f}). Could you clarify what you mean?\n"
                f"I understood: *\"{reply}\"*"
            )
            return

        # Confirm understanding
        await update.message.reply_text(f"🤖 *JARVIS:* {reply}", parse_mode='Markdown')

        # Define the async worker to be passed to the single-task queue
        async def execute_task():
            chat_id = update.effective_chat.id
            result_summary = await _intent_router.route(intent_result, context.bot, chat_id)
            await _memory.add_entry(text, intent_result.get("intent"), result_summary)

        # Submit task
        success = await _task_queue.submit(execute_task())
        if not success:
            await update.message.reply_text(
                "⏳ I am currently busy executing another task. "
                "Please wait for it to complete or use `/cancel` to stop it."
            )

    except Exception as e:
        logger.error(f"Error handling message: {e}", exc_info=True)
        await update.message.reply_text(f"❌ Error while handling request: {e}")

def setup_handlers(application, state_manager, brain, intent_router, memory, task_queue):
    """Registers all commands and messages to the telegram bot application."""
    global _state_manager, _brain, _intent_router, _memory, _task_queue
    
    _state_manager = state_manager
    _brain = brain
    _intent_router = intent_router
    _memory = memory
    _task_queue = task_queue

    # Register command handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("status", status_command))
    application.add_handler(CommandHandler("wake", wake_command))
    application.add_handler(CommandHandler("sleep", sleep_command))
    application.add_handler(CommandHandler("history", history_command))
    application.add_handler(CommandHandler("cancel", cancel_command))
    application.add_handler(CommandHandler("help", help_command))

    # Register message handler (handles text message filtering out commands)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    
    logger.info("Bot handlers registered successfully.")
