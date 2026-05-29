import asyncio
from enum import Enum
import logging

logger = logging.getLogger('jarvis.states')

class AgentState(Enum):
    SLEEPING = "sleeping"
    AWAKE = "awake"

class StateManager:
    """Thread-safe agent state manager using asyncio.Lock."""
    
    def __init__(self):
        self._state = AgentState.SLEEPING  # Start sleeping
        self._lock = asyncio.Lock()
    
    async def wake(self) -> bool:
        """Set state to AWAKE. Returns True if state changed, False if already awake."""
        async with self._lock:
            if self._state == AgentState.AWAKE:
                return False
            self._state = AgentState.AWAKE
            logger.info("Agent state changed to AWAKE")
            return True
    
    async def sleep(self) -> bool:
        """Set state to SLEEPING. Returns True if state changed, False if already sleeping."""
        async with self._lock:
            if self._state == AgentState.SLEEPING:
                return False
            self._state = AgentState.SLEEPING
            logger.info("Agent state changed to SLEEPING")
            return True
    
    def is_awake(self) -> bool:
        """Check if agent is currently awake. Non-async for convenience."""
        return self._state == AgentState.AWAKE
    
    @property
    def state(self) -> AgentState:
        return self._state
