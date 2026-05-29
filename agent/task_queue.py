import asyncio
import logging

logger = logging.getLogger('jarvis.task_queue')

class TaskQueue:
    """
    Manages background execution of skills. Only allows one active task at a time.
    Provides methods to submit, check, and cancel running tasks.
    """
    
    def __init__(self):
        self._current_task: asyncio.Task | None = None
        self._lock = asyncio.Lock()

    async def submit(self, coro) -> bool:
        """
        Submits a coroutine for execution if no other task is running.
        Returns True if successfully submitted, False otherwise.
        """
        async with self._lock:
            if self.is_running():
                logger.warning("Submission rejected: another task is currently running.")
                return False
            
            # Create task and assign callback
            self._current_task = asyncio.create_task(coro)
            self._current_task.add_done_callback(self._task_done_callback)
            logger.info("New task submitted and running.")
            return True

    async def cancel(self) -> bool:
        """
        Cancels the currently running task if any exists.
        Returns True if a task was active and cancelled, False if no task was running.
        """
        async with self._lock:
            if not self.is_running():
                return False
            
            logger.info("Cancelling current active task.")
            self._current_task.cancel()
            try:
                # Wait for task completion or cancellation to be processed
                await self._current_task
            except asyncio.CancelledError:
                pass
            except Exception as e:
                logger.error(f"Error while cancelling task: {e}")
            finally:
                self._current_task = None
            return True

    def is_running(self) -> bool:
        """Checks if a task is currently active."""
        return self._current_task is not None and not self._current_task.done()

    def _task_done_callback(self, task):
        """Cleanup handler called when task finishes."""
        if self._current_task == task:
            self._current_task = None
            logger.info("Active task completed.")
