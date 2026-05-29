import os
import json
import logging
from datetime import datetime

logger = logging.getLogger('jarvis.memory')

class Memory:
    """
    Manages JARVIS interaction history and persists it to a local JSON file.
    """
    def __init__(self, max_entries: int = 50, persist_path: str = './memory.json'):
        self.max_entries = max_entries
        self.persist_path = persist_path
        self.history = []
        self._load()

    def _load(self):
        """Loads interaction history from disk."""
        if os.path.exists(self.persist_path):
            try:
                with open(self.persist_path, 'r', encoding='utf-8') as f:
                    self.history = json.load(f)
                logger.info(f"Loaded {len(self.history)} memory entries from {self.persist_path}")
            except Exception as e:
                logger.error(f"Failed to load memory file: {e}")
                self.history = []
        else:
            self.history = []

    def _save(self):
        """Saves interaction history to disk."""
        try:
            with open(self.persist_path, 'w', encoding='utf-8') as f:
                json.dump(self.history, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save memory to file: {e}")

    async def add_entry(self, user_message: str, intent: str, result_summary: str):
        """Adds a new event to memory and prunes excess entries."""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "message": user_message,
            "intent": intent,
            "result": result_summary
        }
        self.history.append(entry)
        if len(self.history) > self.max_entries:
            self.history = self.history[-self.max_entries:]
        self._save()

    def get_history(self, n: int = 10) -> list:
        """Returns the last n memory entries (most recent first)."""
        return self.history[-n:][::-1]

    def clear(self):
        """Clears all command history."""
        self.history = []
        self._save()
        logger.info("Memory history cleared.")
