import os
import logging
from skills.telegram_transfer import TelegramTransfer

logger = logging.getLogger('jarvis.intent_router')

class IntentRouter:
    """
    Routes parsed intent JSON dictionaries to their corresponding skill handlers.
    Sends output text or files back to the user via TelegramTransfer.
    """
    
    def __init__(self):
        # Skills will be lazily loaded to avoid import loops or excessive startup times
        self._file_manager = None
        self._system_control = None
        self._google_drive = None
        self._browser = None

    @property
    def file_manager(self):
        if self._file_manager is None:
            from skills.file_manager import FileManager
            self._file_manager = FileManager()
        return self._file_manager

    @property
    def system_control(self):
        if self._system_control is None:
            from skills.system_control import SystemControl
            self._system_control = SystemControl()
        return self._system_control

    @property
    def google_drive(self):
        if self._google_drive is None:
            from skills.google_drive import GoogleDrive
            self._google_drive = GoogleDrive()
        return self._google_drive

    @property
    def browser(self):
        if self._browser is None:
            from skills.browser import BrowserManager
            self._browser = BrowserManager()
        return self._browser

    async def route(self, intent_result: dict, bot, chat_id: int) -> str:
        """
        Routes the parsed command representation to the appropriate skill execution,
        returning a string summarizing the outcome for history/logging.
        """
        transfer = TelegramTransfer(bot, chat_id)
        intent = intent_result.get("intent", "unknown")
        params = intent_result.get("params", {}) or {}
        
        # Safe param access
        filename = params.get("filename")
        app_name = params.get("app_name")
        url = params.get("url")
        command = params.get("command")
        path = params.get("path")

        logger.info(f"Routing intent: '{intent}' with params: {params}")
        
        try:
            if intent == "open_app":
                if not app_name:
                    await transfer.send_message("❌ Error: Application name not specified.")
                    return "Failed: Missing app name"
                res = await self.system_control.open_app(app_name)
                await transfer.send_message(res)
                return res

            elif intent == "close_app":
                if not app_name:
                    await transfer.send_message("❌ Error: Application name not specified.")
                    return "Failed: Missing app name"
                res = await self.system_control.close_app(app_name)
                await transfer.send_message(res)
                return res

            elif intent == "take_screenshot":
                filepath = self.system_control.take_screenshot()
                res = await transfer.send_file(filepath, caption="🖥️ Desktop Screenshot")
                return f"Screenshot sent: {filepath}"

            elif intent == "system_stats":
                stats = self.system_control.get_system_stats()
                await transfer.send_message(stats)
                return "System stats reported"

            elif intent == "run_command":
                if not command:
                    await transfer.send_message("❌ Error: No shell command provided to run.")
                    return "Failed: Missing command"
                res = await self.system_control.run_command(command)
                await transfer.send_message(res)
                return "Command executed"

            elif intent == "list_files":
                target_path = path or "./downloads"
                res = self.file_manager.list_files(target_path)
                await transfer.send_message(res)
                return "List files executed"

            elif intent == "find_file":
                if not filename:
                    await transfer.send_message("❌ Error: Filename not specified for search.")
                    return "Failed: Missing filename"
                res = self.file_manager.find_file(filename)
                await transfer.send_message(res)
                return "Find file executed"

            elif intent == "download_drive_file":
                if not filename:
                    await transfer.send_message("❌ Error: Google Drive filename not specified.")
                    return "Failed: Missing filename"
                await transfer.send_message(f"🔍 Searching Google Drive for '{filename}'...")
                local_path = await self.google_drive.download_by_name(filename)
                await transfer.send_message(f"📥 Download complete. Sending file to you...")
                res = await transfer.send_file(local_path)
                return f"Downloaded and sent Google Drive file: {filename}"

            elif intent == "upload_to_drive":
                if not filename:
                    await transfer.send_message("❌ Error: Local file name to upload not specified.")
                    return "Failed: Missing filename"
                
                # Check if file exists locally
                target_file = filename
                if not os.path.exists(target_file):
                    # Check downloads folder
                    check_path = os.path.join("./downloads", filename)
                    if os.path.exists(check_path):
                        target_file = check_path
                    else:
                        # Attempt a search
                        matches = []
                        for root, _, files in os.walk('.'):
                            if filename.lower() in [f.lower() for f in files]:
                                for f in files:
                                    if f.lower() == filename.lower():
                                        matches.append(os.path.join(root, f))
                        if len(matches) == 1:
                            target_file = matches[0]
                        elif len(matches) > 1:
                            await transfer.send_message(
                                f"⚠️ Multiple files match '{filename}'. Please specify full path.\n"
                                f"Matches found:\n" + "\n".join([f"• {m}" for m in matches])
                            )
                            return "Failed: Multiple matching files"
                        else:
                            await transfer.send_message(f"❌ Error: Could not locate local file '{filename}' for upload.")
                            return "Failed: Local file not found"

                await transfer.send_message(f"📤 Uploading '{os.path.basename(target_file)}' to Google Drive...")
                share_link = await self.google_drive.upload_file(target_file)
                await transfer.send_message(f"✅ Upload successful!\n🔗 Share Link: {share_link}")
                return f"Uploaded local file to Drive: {target_file}"

            elif intent == "open_browser":
                target_url = url or "https://google.com"
                res = await self.browser.navigate(target_url)
                await transfer.send_message(res)
                return res

            elif intent == "send_file_to_telegram":
                if not filename:
                    await transfer.send_message("❌ Error: File to send not specified.")
                    return "Failed: Missing filename"
                
                # Find matching file locally
                target_file = filename
                if not os.path.exists(target_file):
                    # Look in downloads
                    check_path = os.path.join("./downloads", filename)
                    if os.path.exists(check_path):
                        target_file = check_path
                    else:
                        # Attempt a search
                        matches = []
                        for root, _, files in os.walk('.'):
                            if filename.lower() in [f.lower() for f in files]:
                                for f in files:
                                    if f.lower() == filename.lower():
                                        matches.append(os.path.join(root, f))
                        if len(matches) == 1:
                            target_file = matches[0]
                        elif len(matches) > 1:
                            await transfer.send_message(
                                f"⚠️ Multiple files match '{filename}'. Please specify full path.\n"
                                f"Matches found:\n" + "\n".join([f"• {m}" for m in matches])
                            )
                            return "Failed: Multiple matching files"
                        else:
                            await transfer.send_message(f"❌ Error: Local file '{filename}' not found.")
                            return "Failed: Local file not found"

                await transfer.send_message(f"📤 Sending '{os.path.basename(target_file)}'...")
                res = await transfer.send_file(target_file)
                return res

            elif intent == "unknown":
                await transfer.send_message(
                    "🤔 I didn't recognize that intent. Try phrasing it differently or check `/help`."
                )
                return "Failed: Unknown intent"

            else:
                await transfer.send_message(f"⚠️ Intent '{intent}' is not implemented yet.")
                return f"Failed: Unimplemented intent '{intent}'"

        except Exception as e:
            logger.error(f"Error executing skill for intent '{intent}': {e}", exc_info=True)
            await transfer.send_message(f"❌ Error during execution: {e}")
            return f"Error: {e}"

    async def close_browser(self):
        """Cleanup handler to shut down browser on exit."""
        if self._browser:
            await self._browser.close()
