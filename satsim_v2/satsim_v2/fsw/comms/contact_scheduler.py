"""Contact Scheduler - computes and manages ground station contact windows."""
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import ContactScheduleReport

class ContactScheduler(BaseApp):
    def __init__(self):
        super().__init__("contact_scheduler", priority=2)
        self._ground_stations = []
        self._contact_schedule = []

    def _on_initialize(self):
        comms_cfg = self._config.get('comms', {})
        self._ground_stations = comms_cfg.get('ground_stations', [])

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def update_schedule(self, contacts: list):
        self._contact_schedule = sorted(contacts, key=lambda c: c.get('start_met_s', 0))

    def get_next_contact(self, met_s: float) -> dict:
        for c in self._contact_schedule:
            if c.get('end_met_s', 0) > met_s:
                return c
        return {}

    def is_in_contact(self, met_s: float) -> bool:
        for c in self._contact_schedule:
            if c.get('start_met_s', 0) <= met_s <= c.get('end_met_s', 0):
                return True
        return False

    def get_telemetry(self):
        t = super().get_telemetry()
        t['num_contacts_scheduled'] = len(self._contact_schedule)
        return t
