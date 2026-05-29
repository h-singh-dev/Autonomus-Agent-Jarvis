import os
import logging
from telegram import Bot
from config import get_config

logger = logging.getLogger('jarvis.telegram_transfer')

class TelegramTransfer:
    """
    Handles sending messages, images, videos, and documents back to the user via Telegram Bot API.
    Auto-detects file type. Integrates Google Drive upload if file exceeds 50MB Telegram limit.
    """
    
    def __init__(self, bot, chat_id: int):
        self.bot = bot
        self.chat_id = chat_id

    async def send_message(self, text: str) -> None:
        """Sends text to Telegram, splitting it if it exceeds 4096 character limit."""
        if not text:
            return
        
        # Max limit is 4096 characters for Telegram messages
        max_length = 4096
        for i in range(0, len(text), max_length):
            chunk = text[i:i + max_length]
            try:
                await self.bot.send_message(chat_id=self.chat_id, text=chunk)
            except Exception as e:
                logger.error(f"Failed to send telegram message chunk: {e}")

    async def send_photo(self, filepath: str, caption: str = None) -> str:
        """Sends an image file via Telegram."""
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"File not found: {filepath}")
        
        try:
            with open(filepath, 'rb') as f:
                await self.bot.send_photo(chat_id=self.chat_id, photo=f, caption=caption)
            return "Photo sent successfully."
        except Exception as e:
            logger.error(f"Failed to send photo: {e}")
            raise e

    async def send_file(self, filepath: str, caption: str = None) -> str:
        """
        Sends any file to Telegram. Auto-detects type (image, video, document).
        If file > 50MB (Telegram bot limit), uploads to Google Drive and sends link instead.
        """
        if not os.path.exists(filepath):
            return f"Error: Local file '{filepath}' does not exist."

        file_size_mb = os.path.getsize(filepath) / (1024 * 1024)
        filename = os.path.basename(filepath)

        # Telegram bot limit is 50MB for sending files
        if file_size_mb >= 50.0:
            await self.send_message(
                f"⚠️ File '{filename}' is {file_size_mb:.1f}MB, which exceeds Telegram's 50MB limit.\n"
                f"Uploading to Google Drive instead..."
            )
            try:
                # Lazy load GoogleDrive to avoid circular dependency
                from skills.google_drive import GoogleDrive
                drive = GoogleDrive()
                share_link = await drive.upload_file(filepath)
                await self.send_message(
                    f"✅ File uploaded to Google Drive successfully!\n"
                    f"🔗 Share link: {share_link}"
                )
                return f"File too large. Uploaded to Google Drive: {share_link}"
            except Exception as e:
                err_msg = f"Failed to upload large file to Google Drive: {e}"
                logger.error(err_msg)
                await self.send_message(f"❌ Error: {err_msg}")
                return err_msg

        ext = os.path.splitext(filename)[1].lower()
        image_exts = ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff', '.webp']
        video_exts = ['.mp4', '.avi', '.mov', '.mkv', '.webm', '.flv', '.wmv']

        try:
            if ext in image_exts:
                with open(filepath, 'rb') as f:
                    await self.bot.send_photo(chat_id=self.chat_id, photo=f, caption=caption)
                logger.info(f"Image {filename} sent.")
                return f"Sent image '{filename}' successfully."
            elif ext in video_exts:
                with open(filepath, 'rb') as f:
                    await self.bot.send_video(chat_id=self.chat_id, video=f, caption=caption)
                logger.info(f"Video {filename} sent.")
                return f"Sent video '{filename}' successfully."
            else:
                with open(filepath, 'rb') as f:
                    await self.bot.send_document(chat_id=self.chat_id, document=f, caption=caption)
                logger.info(f"Document {filename} sent.")
                return f"Sent document '{filename}' successfully."
        except Exception as e:
            logger.error(f"Error sending file via Telegram: {e}")
            raise e
