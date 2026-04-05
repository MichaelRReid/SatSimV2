"""Event services for the software bus."""

import logging
from enum import Enum
from typing import Optional

logger = logging.getLogger(__name__)


class EventSeverity(Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class EventMessage:
    """An event message for the event services system."""

    def __init__(self, app_id: str, event_id: int, severity: EventSeverity,
                 message: str, met_s: float = 0.0):
        self.app_id = app_id
        self.event_id = event_id
        self.severity = severity
        self.message = message
        self.met_s = met_s

    def __repr__(self):
        return f"Event({self.severity.value}:{self.app_id}:{self.event_id} - {self.message})"


class EventServices:
    """Centralized event logging and filtering service."""

    def __init__(self):
        self._events: list = []
        self._filters: dict = {}  # app_id -> min severity
        self._max_events = 10000

    def send_event(self, app_id: str, event_id: int, severity: EventSeverity,
                   message: str, met_s: float = 0.0) -> None:
        """Record an event."""
        event = EventMessage(app_id, event_id, severity, message, met_s)
        # Check filter
        if app_id in self._filters:
            min_sev = self._filters[app_id]
            sev_order = [EventSeverity.DEBUG, EventSeverity.INFO, EventSeverity.WARNING,
                         EventSeverity.ERROR, EventSeverity.CRITICAL]
            if sev_order.index(severity) < sev_order.index(min_sev):
                return
        self._events.append(event)
        if len(self._events) > self._max_events:
            self._events = self._events[-self._max_events:]
        logger.log(getattr(logging, severity.value, logging.INFO),
                   f"[{app_id}] {message}")

    def set_filter(self, app_id: str, min_severity: EventSeverity) -> None:
        self._filters[app_id] = min_severity

    def get_events(self, n: int = 100, app_id: Optional[str] = None,
                   severity: Optional[EventSeverity] = None) -> list:
        events = self._events
        if app_id:
            events = [e for e in events if e.app_id == app_id]
        if severity:
            events = [e for e in events if e.severity == severity]
        return events[-n:]

    def clear(self) -> None:
        self._events.clear()
