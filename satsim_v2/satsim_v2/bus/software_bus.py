"""cFS-inspired Software Bus - all inter-service communication flows through here."""

import logging
from typing import Callable, Optional
from collections import deque

logger = logging.getLogger(__name__)


class SoftwareBus:
    """Singleton software bus for publish/subscribe messaging."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized_bus = False
        return cls._instance

    def __init__(self):
        if self._initialized_bus:
            return
        self._subscribers: dict = {}  # message_type -> [(callback, app_id)]
        self._message_log: deque = deque(maxlen=10000)
        self._pending_queue: deque = deque()
        self._message_count: int = 0
        self._messages_this_second: int = 0
        self._initialized_bus = True

    def publish(self, message) -> None:
        """Publish a message to all subscribers of its type."""
        msg_type = type(message).__name__
        self._message_log.append(message)
        self._message_count += 1
        self._messages_this_second += 1
        self._pending_queue.append(message)

    def subscribe(self, message_type: str, callback: Callable, app_id: str) -> None:
        """Subscribe to a message type."""
        if message_type not in self._subscribers:
            self._subscribers[message_type] = []
        self._subscribers[message_type].append((callback, app_id))

    def unsubscribe(self, app_id: str, message_type: Optional[str] = None) -> None:
        """Unsubscribe an app from a message type, or all types if None."""
        if message_type:
            if message_type in self._subscribers:
                self._subscribers[message_type] = [
                    (cb, aid) for cb, aid in self._subscribers[message_type]
                    if aid != app_id
                ]
        else:
            for mt in self._subscribers:
                self._subscribers[mt] = [
                    (cb, aid) for cb, aid in self._subscribers[mt]
                    if aid != app_id
                ]

    def process_queue(self) -> None:
        """Process all pending messages in the queue."""
        while self._pending_queue:
            message = self._pending_queue.popleft()
            msg_type = type(message).__name__
            if msg_type in self._subscribers:
                for callback, app_id in self._subscribers[msg_type]:
                    try:
                        callback(message)
                    except Exception as e:
                        logger.error(f"Error dispatching {msg_type} to {app_id}: {e}")

    def get_message_log(self, n: int = 100, message_type: Optional[str] = None) -> list:
        """Return last n messages, optionally filtered by type."""
        messages = list(self._message_log)
        if message_type:
            messages = [m for m in messages if type(m).__name__ == message_type]
        return messages[-n:]

    @property
    def messages_per_second(self) -> int:
        count = self._messages_this_second
        self._messages_this_second = 0
        return count

    @property
    def total_message_count(self) -> int:
        return self._message_count

    def reset(self) -> None:
        """Reset bus state."""
        self._subscribers.clear()
        self._message_log.clear()
        self._pending_queue.clear()
        self._message_count = 0
        self._messages_this_second = 0

    @classmethod
    def reset_singleton(cls) -> None:
        """Reset the singleton instance (for testing)."""
        if cls._instance is not None:
            cls._instance._initialized_bus = False
        cls._instance = None
