"""Base application class - all FSW apps inherit from this."""

from abc import ABC, abstractmethod
from enum import Enum
from typing import Optional


class OperationalState(Enum):
    NOMINAL = "NOMINAL"
    DEGRADED = "DEGRADED"
    FAULT = "FAULT"
    SAFE_MODE = "SAFE_MODE"
    OFF = "OFF"


class BaseApp(ABC):
    """Abstract base class for all FSW applications."""

    def __init__(self, app_id: str, priority: int = 0):
        self._app_id = app_id
        self._priority = priority
        self._operational_state = OperationalState.OFF
        self._last_heartbeat_met_s: float = 0.0
        self._bus = None
        self._clock = None
        self._osal = None
        self._config: dict = {}
        self._tick_count: int = 0

    @property
    def app_id(self) -> str:
        return self._app_id

    @property
    def operational_state(self) -> OperationalState:
        return self._operational_state

    @operational_state.setter
    def operational_state(self, state: OperationalState) -> None:
        self._operational_state = state

    @property
    def last_heartbeat_met_s(self) -> float:
        return self._last_heartbeat_met_s

    @property
    def priority(self) -> int:
        return self._priority

    def initialize(self, config: dict, bus, clock, osal) -> None:
        """Initialize the app with config, bus, clock, and OSAL references."""
        self._config = config
        self._bus = bus
        self._clock = clock
        self._osal = osal
        self._operational_state = OperationalState.NOMINAL
        self._on_initialize()

    def _on_initialize(self) -> None:
        """Override in subclasses for custom initialization."""
        pass

    @abstractmethod
    def tick(self, dt_s: float) -> None:
        """Called every engine tick. Must complete in O(1) time."""
        pass

    def shutdown(self) -> None:
        """Clean shutdown."""
        self._operational_state = OperationalState.OFF
        if self._bus:
            self._bus.unsubscribe(self._app_id)

    def emit_heartbeat(self) -> None:
        """Publish heartbeat message to bus."""
        if self._bus and self._clock:
            from ..uci.messages import HeartbeatMessage
            self._last_heartbeat_met_s = self._clock.met_s
            msg = HeartbeatMessage(
                source_app_id=self._app_id,
                timestamp_met_s=self._clock.met_s,
                app_id_source=self._app_id,
                operational_state=self._operational_state.value,
            )
            self._bus.publish(msg)

    def handle_power_mode_command(self, msg) -> None:
        """Handle power mode command from FDIR/system."""
        power_state = msg.power_state
        state_map = {
            'ON': OperationalState.NOMINAL,
            'OFF': OperationalState.OFF,
            'STANDBY': OperationalState.DEGRADED,
            'SAFE_MODE': OperationalState.SAFE_MODE,
        }
        if power_state in state_map:
            self._operational_state = state_map[power_state]

    def handle_fault(self, fault_code: str) -> None:
        """Override in subclasses for component-level fault handling."""
        self._operational_state = OperationalState.DEGRADED

    def get_telemetry(self) -> dict:
        """Return app telemetry as dict. Override in subclasses."""
        return {
            'app_id': self._app_id,
            'operational_state': self._operational_state.value,
            'last_heartbeat_met_s': self._last_heartbeat_met_s,
            'tick_count': self._tick_count,
        }

    def _publish(self, message) -> None:
        """Convenience method to publish a message on the bus."""
        if self._bus:
            self._bus.publish(message)

    def _subscribe(self, message_type: str, callback) -> None:
        """Convenience method to subscribe to a message type."""
        if self._bus:
            self._bus.subscribe(message_type, callback, self._app_id)
