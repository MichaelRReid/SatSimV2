"""Simulation clock - all time references in the simulation flow through this class."""

import datetime
from typing import Callable, Optional


class SimulationClock:
    """Deterministic simulation clock. No wall-clock calls."""

    def __init__(self, epoch_utc: Optional[str] = None, time_acceleration_factor: float = 60.0):
        if epoch_utc:
            self._epoch = datetime.datetime.fromisoformat(epoch_utc.replace('Z', '+00:00'))
        else:
            self._epoch = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)
        self._met_s: float = 0.0
        self.time_acceleration_factor: float = time_acceleration_factor
        self._periodic_callbacks: list = []  # (callback, interval_s, app_id, next_fire_met_s)
        self._one_shot_callbacks: list = []  # (callback, fire_met_s, app_id)

    @property
    def met_s(self) -> float:
        return self._met_s

    @property
    def epoch(self) -> datetime.datetime:
        return self._epoch

    def now(self) -> datetime.datetime:
        return self._epoch + datetime.timedelta(seconds=self._met_s)

    def advance(self, seconds: float) -> None:
        self._met_s += seconds

    def register_periodic(self, callback: Callable, interval_s: float, app_id: str) -> None:
        next_fire = self._met_s + interval_s
        self._periodic_callbacks.append({
            'callback': callback,
            'interval_s': interval_s,
            'app_id': app_id,
            'next_fire_met_s': next_fire,
        })

    def register_one_shot(self, callback: Callable, met_s: float, app_id: str) -> None:
        self._one_shot_callbacks.append({
            'callback': callback,
            'fire_met_s': met_s,
            'app_id': app_id,
        })

    def fire_due_callbacks(self, delta_t_s: float) -> None:
        current_met = self._met_s
        # Fire one-shot callbacks
        remaining_one_shots = []
        for entry in self._one_shot_callbacks:
            if current_met >= entry['fire_met_s']:
                entry['callback']()
            else:
                remaining_one_shots.append(entry)
        self._one_shot_callbacks = remaining_one_shots

        # Fire periodic callbacks
        for entry in self._periodic_callbacks:
            while current_met >= entry['next_fire_met_s']:
                entry['callback']()
                entry['next_fire_met_s'] += entry['interval_s']

    def unregister_app(self, app_id: str) -> None:
        self._periodic_callbacks = [e for e in self._periodic_callbacks if e['app_id'] != app_id]
        self._one_shot_callbacks = [e for e in self._one_shot_callbacks if e['app_id'] != app_id]

    def reset(self, epoch_utc: Optional[str] = None) -> None:
        self._met_s = 0.0
        self._periodic_callbacks.clear()
        self._one_shot_callbacks.clear()
        if epoch_utc:
            self._epoch = datetime.datetime.fromisoformat(epoch_utc.replace('Z', '+00:00'))
