import logging
import functools
from telegram import Update
from telegram.ext import ContextTypes

logger = logging.getLogger('jarvis.auth')

# Import get_config from config module
from config import get_config

def authorized(func):
    """Decorator that checks if the user is authorized (matches CHAT_ID from config).
    If unauthorized: silently ignores the message, logs the attempt with timestamp + user info.
    If authorized: calls the wrapped handler function.
    Works with async handler functions.
    """
    @functools.wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        config = get_config()
        if not update.effective_chat:
            return
        user_id = update.effective_chat.id
        if user_id != config.chat_id:
            # Log unauthorized attempt
            user = update.effective_user
            username = user.username if user else 'unknown'
            text = update.message.text if update.message else 'N/A'
            logger.warning(f"Unauthorized access attempt | user_id={user_id} | username={username} | message={text}")
            return  # Silently ignore
        return await func(update, context)
    return wrapper

def is_authorized(update: Update) -> bool:
    """Check if the update is from the authorized user."""
    config = get_config()
    if not update.effective_chat:
        return False
    return update.effective_chat.id == config.chat_id
