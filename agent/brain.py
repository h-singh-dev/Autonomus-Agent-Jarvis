import json
import re
import logging
from ollama import AsyncClient
import httpx

logger = logging.getLogger('jarvis.brain')

class Brain:
    """
    Local AI Brain for parsing user queries into structured intents.
    Uses Ollama with LLaMA 3 8B, falling back to Regex keyword matching if offline.
    """
    
    def __init__(self, model: str = "llama3", host: str = "http://localhost:11434"):
        self.model = model
        self.host = host
        self.system_prompt = (
            "You are JARVIS, a personal AI assistant. Parse the user's message and output "
            "ONLY a valid JSON object matching the schema below. Do not output any thinking, "
            "codeblocks, explanation, or conversational text. Output raw JSON ONLY.\n\n"
            "JSON Schema:\n"
            "{\n"
            '  "intent": "open_browser|download_drive_file|send_file_to_telegram|open_app|close_app|list_files|find_file|take_screenshot|run_command|system_stats|upload_to_drive|unknown",\n'
            '  "params": {"filename": null, "app_name": null, "url": null, "search_query": null, "command": null, "path": null},\n'
            '  "confidence": 0.0 to 1.0,\n'
            '  "reply": "A brief one-sentence reply confirming what you understood and what you are about to do"\n'
            "}\n\n"
            "Examples:\n"
            '1. User: "download report.pdf from my drive and send it to me"\n'
            '   JSON: {"intent": "download_drive_file", "params": {"filename": "report.pdf", "app_name": null, "url": null, "search_query": null, "command": null, "path": null}, "confidence": 0.98, "reply": "I will download report.pdf from Google Drive for you."}\n'
            '2. User: "open chrome and go to youtube.com"\n'
            '   JSON: {"intent": "open_browser", "params": {"filename": null, "app_name": null, "url": "https://youtube.com", "search_query": null, "command": null, "path": null}, "confidence": 0.95, "reply": "Opening Chrome and navigating to youtube.com."}\n'
            '3. User: "take a screenshot and send it"\n'
            '   JSON: {"intent": "take_screenshot", "params": {"filename": null, "app_name": null, "url": null, "search_query": null, "command": null, "path": null}, "confidence": 1.0, "reply": "Taking a screenshot now."}\n'
            '4. User: "open notepad"\n'
            '   JSON: {"intent": "open_app", "params": {"filename": null, "app_name": "notepad", "url": null, "search_query": null, "command": null, "path": null}, "confidence": 0.95, "reply": "Opening notepad.exe."}\n'
            '5. User: "what files are in my downloads folder"\n'
            '   JSON: {"intent": "list_files", "params": {"filename": null, "app_name": null, "url": null, "search_query": null, "command": null, "path": "./downloads"}, "confidence": 0.90, "reply": "Listing files in your downloads folder."}\n'
        )

    async def is_ollama_available(self) -> bool:
        """Check if Ollama service is running and accessible."""
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                response = await client.get(f"{self.host}/api/tags")
                return response.status_code == 200
        except Exception:
            return False

    async def parse_intent(self, user_message: str) -> dict:
        """
        Parses intent from user message. Falls back to Regex if Ollama is unavailable.
        """
        if not await self.is_ollama_available():
            logger.warning("Ollama is not running or unreachable. Falling back to regex parser.")
            return self._regex_fallback(user_message)
        
        try:
            client = AsyncClient(host=self.host)
            response = await client.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_message}
                ],
                options={"temperature": 0.0}
            )
            content = response.message.content.strip()
            
            # Clean JSON if LLM put code blocks around it
            if content.startswith("```"):
                content = re.sub(r"^```(?:json)?\n", "", content)
                content = re.sub(r"\n```$", "", content)
            content = content.strip()

            result = json.loads(content)
            
            # Basic validation
            required_keys = ["intent", "params", "confidence", "reply"]
            if all(k in result for k in required_keys):
                return result
            else:
                logger.error(f"Ollama response missing keys: {result}")
                return self._regex_fallback(user_message)

        except Exception as e:
            logger.error(f"Error calling Ollama or parsing response: {e}")
            return self._regex_fallback(user_message)

    def _regex_fallback(self, msg: str) -> dict:
        """Regex-based keyword matching when LLM is unavailable."""
        msg_lower = msg.lower().strip()
        
        intent = "unknown"
        params = {"filename": None, "app_name": None, "url": None, "search_query": None, "command": None, "path": None}
        confidence = 0.70
        reply = "Let me try to process that."

        # take_screenshot
        if "screenshot" in msg_lower:
            intent = "take_screenshot"
            reply = "Taking a screenshot and sending it to you."
            
        # open_app / close_app
        elif match := re.search(r"\b(open|start|launch)\s+([a-zA-Z0-9\s]+)", msg_lower):
            app = match.group(2).strip()
            if "browser" in app or "chrome" in app:
                intent = "open_browser"
                params["url"] = "https://google.com"
                reply = "Opening browser to Google."
            else:
                intent = "open_app"
                params["app_name"] = app
                reply = f"Opening {app}."
        elif match := re.search(r"\b(close|kill|terminate|stop)\s+([a-zA-Z0-9\s]+)", msg_lower):
            app = match.group(2).strip()
            intent = "close_app"
            params["app_name"] = app
            reply = f"Closing {app}."
            
        # download_drive_file
        elif "drive" in msg_lower and ("download" in msg_lower or "get" in msg_lower):
            intent = "download_drive_file"
            # Try to extract filename
            filename_match = re.search(r"(?:download|get)\s+([\w\-\.]+)(?:\s+from\s+drive)?", msg_lower)
            filename = filename_match.group(1) if filename_match else "file"
            params["filename"] = filename
            reply = f"Looking for and downloading '{filename}' from Google Drive."
            
        # upload_to_drive
        elif "drive" in msg_lower and ("upload" in msg_lower or "put" in msg_lower or "send" in msg_lower):
            intent = "upload_to_drive"
            filename_match = re.search(r"(?:upload|put|send)\s+([\w\-\.]+)(?:\s+to\s+drive)?", msg_lower)
            filename = filename_match.group(1) if filename_match else "file"
            params["filename"] = filename
            reply = f"Uploading '{filename}' to Google Drive."

        # list_files
        elif "list files" in msg_lower or "what files" in msg_lower or "show files" in msg_lower:
            intent = "list_files"
            params["path"] = "./downloads"
            reply = "Listing files in the downloads folder."

        # find_file
        elif "find" in msg_lower or "search" in msg_lower:
            intent = "find_file"
            match = re.search(r"(?:find|search\s+for)\s+([\w\-\.]+)", msg_lower)
            filename = match.group(1) if match else "file"
            params["filename"] = filename
            reply = f"Searching for files matching '{filename}'."

        # open_browser
        elif "browser" in msg_lower or "go to" in msg_lower or "navigate" in msg_lower or "url" in msg_lower:
            intent = "open_browser"
            # Extract URL if present
            url_match = re.search(r"(?:go\s+to|navigate\s+to|url)\s+([a-zA-Z0-9\-\.\/]+)", msg_lower)
            url = url_match.group(1) if url_match else "https://google.com"
            if not url.startswith("http"):
                url = "https://" + url
            params["url"] = url
            reply = f"Opening browser and navigating to {url}."

        # send_file_to_telegram
        elif "send" in msg_lower and ("telegram" in msg_lower or "me" in msg_lower) and "file" in msg_lower:
            intent = "send_file_to_telegram"
            file_match = re.search(r"send\s+([\w\-\.]+)", msg_lower)
            filename = file_match.group(1) if file_match else "file"
            params["filename"] = filename
            reply = f"Sending {filename} to Telegram."

        # system_stats
        elif "stats" in msg_lower or "cpu" in msg_lower or "gpu" in msg_lower or "ram" in msg_lower or "memory" in msg_lower:
            intent = "system_stats"
            reply = "Retrieving system performance statistics."

        # run_command
        elif "run command" in msg_lower or "execute" in msg_lower or "shell" in msg_lower:
            intent = "run_command"
            cmd_match = re.search(r"(?:run\s+command|execute|shell)\s+(.+)", msg_lower)
            cmd = cmd_match.group(1) if cmd_match else "echo 'Hello'"
            params["command"] = cmd
            reply = f"Executing shell command: {cmd}"

        else:
            intent = "unknown"
            confidence = 0.30
            reply = "I'm not sure how to handle that request. Could you rephrase it?"

        return {
            "intent": intent,
            "params": params,
            "confidence": confidence,
            "reply": reply
        }
