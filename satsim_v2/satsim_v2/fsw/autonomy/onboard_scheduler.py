"""Onboard Scheduler - resource-aware activity scheduling."""
from ...bus.base_app import BaseApp, OperationalState

class OnboardScheduler(BaseApp):
    def __init__(self):
        super().__init__("onboard_scheduler", priority=3)
        self._activities = []
        self._conflicts = []

    def _on_initialize(self):
        pass

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def schedule_activity(self, activity):
        self._activities.append(activity)
        self._activities.sort(key=lambda a: a.get('start_met_s', 0))
        return True

    def get_telemetry(self):
        t = super().get_telemetry()
        t['num_activities'] = len(self._activities)
        return t
