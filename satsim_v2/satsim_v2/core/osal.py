"""Simulated OS Abstraction Layer (OSAL) providing OS services to FSW apps."""

import threading
from typing import Callable, Optional, Any
from collections import deque


class SimQueue:
    """Simulated message queue."""

    def __init__(self, name: str, depth: int = 64):
        self.name = name
        self.depth = depth
        self._queue: deque = deque(maxlen=depth)

    def put(self, item: Any) -> bool:
        if len(self._queue) >= self.depth:
            return False
        self._queue.append(item)
        return True

    def get(self, timeout_s: float = 0.0) -> Optional[Any]:
        if self._queue:
            return self._queue.popleft()
        return None

    def peek(self) -> Optional[Any]:
        if self._queue:
            return self._queue[0]
        return None

    @property
    def count(self) -> int:
        return len(self._queue)

    @property
    def is_empty(self) -> bool:
        return len(self._queue) == 0


class SimSemaphore:
    """Simulated semaphore (non-blocking in sim context)."""

    def __init__(self, value: int = 1):
        self._sem = threading.Semaphore(value)
        self._value = value

    def take(self) -> bool:
        return self._sem.acquire(blocking=False)

    def give(self) -> None:
        self._sem.release()


class SimOSAL:
    """Simulated OS Abstraction Layer."""

    def __init__(self, clock):
        self._clock = clock
        self._tasks: dict = {}
        self._queues: dict = {}
        self._semaphores: dict = {}

    def create_task(self, name: str, callback: Callable, priority: int = 0, period_s: float = 1.0) -> None:
        self._tasks[name] = {
            'callback': callback,
            'priority': priority,
            'period_s': period_s,
        }
        self._clock.register_periodic(callback, period_s, name)

    def create_message_queue(self, name: str, depth: int = 64) -> SimQueue:
        queue = SimQueue(name, depth)
        self._queues[name] = queue
        return queue

    def get_time(self):
        return self._clock.now()

    def get_met_s(self) -> float:
        return self._clock.met_s

    def semaphore_create(self, name: str, value: int = 1) -> SimSemaphore:
        sem = SimSemaphore(value)
        self._semaphores[name] = sem
        return sem

    def semaphore_take(self, name: str) -> bool:
        if name in self._semaphores:
            return self._semaphores[name].take()
        return False

    def semaphore_give(self, name: str) -> None:
        if name in self._semaphores:
            self._semaphores[name].give()

    def delete_task(self, name: str) -> None:
        if name in self._tasks:
            self._clock.unregister_app(name)
            del self._tasks[name]

    def reset(self) -> None:
        self._tasks.clear()
        self._queues.clear()
        self._semaphores.clear()
