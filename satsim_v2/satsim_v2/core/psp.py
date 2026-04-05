"""Simulated Platform Support Package (PSP)."""

from enum import Enum


class ResetType(Enum):
    POWER_ON = "power_on"
    PROCESSOR = "processor"
    WATCHDOG = "watchdog"


class SimPSP:
    """Platform Support Package: sim clock access, reset manager, watchdog."""

    def __init__(self, clock):
        self._clock = clock
        self._reset_count: int = 0
        self._last_reset_type: ResetType = ResetType.POWER_ON
        self._watchdog_enabled: bool = True
        self._watchdog_timeout_s: float = 10.0
        self._last_watchdog_pet_met_s: float = 0.0
        self._boot_met_s: float = 0.0

    def get_clock(self):
        return self._clock

    def get_time_met_s(self) -> float:
        return self._clock.met_s

    def pet_watchdog(self) -> None:
        self._last_watchdog_pet_met_s = self._clock.met_s

    def check_watchdog(self) -> bool:
        if not self._watchdog_enabled:
            return True
        elapsed = self._clock.met_s - self._last_watchdog_pet_met_s
        return elapsed < self._watchdog_timeout_s

    def set_watchdog_timeout(self, timeout_s: float) -> None:
        self._watchdog_timeout_s = timeout_s

    def enable_watchdog(self, enabled: bool) -> None:
        self._watchdog_enabled = enabled

    def trigger_reset(self, reset_type: ResetType) -> None:
        self._reset_count += 1
        self._last_reset_type = reset_type
        self._boot_met_s = self._clock.met_s

    @property
    def reset_count(self) -> int:
        return self._reset_count

    @property
    def last_reset_type(self) -> ResetType:
        return self._last_reset_type

    @property
    def uptime_s(self) -> float:
        return self._clock.met_s - self._boot_met_s
