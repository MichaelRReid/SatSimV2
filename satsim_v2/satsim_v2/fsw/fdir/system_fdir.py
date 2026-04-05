"""System FDIR - Level 3 vehicle mode management."""
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import VehicleModeReport, PointingModeCommand

class SystemFDIR(BaseApp):
    def __init__(self):
        super().__init__("system_fdir", priority=5)
        self._vehicle_mode = "NOMINAL"
        self._heartbeat_tracker = {}
        self._heartbeat_timeout_s = 3.0
        self._max_missed = 3
        self._active_faults = []
        self._fdir_log = []
        self._registered_app_ids = []

    def _on_initialize(self):
        fdir_cfg = self._config.get('fdir', {})
        hb_cfg = fdir_cfg.get('heartbeat', {})
        self._heartbeat_timeout_s = hb_cfg.get('timeout_s', 3.0)
        self._max_missed = hb_cfg.get('max_missed', 3)
        self._subscribe("HeartbeatMessage", self._handle_heartbeat)
        self._subscribe("FaultReport", self._handle_fault)

    def register_monitored_app(self, app_id):
        self._registered_app_ids.append(app_id)
        self._heartbeat_tracker[app_id] = {'last_met_s': 0.0, 'missed': 0}

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        met = self._clock.met_s if self._clock else 0
        for app_id, tracker in self._heartbeat_tracker.items():
            elapsed = met - tracker['last_met_s']
            if elapsed > self._heartbeat_timeout_s and met > self._heartbeat_timeout_s:
                tracker['missed'] += 1
                if tracker['missed'] >= self._max_missed and self._vehicle_mode != "SAFE_MODE":
                    self._transition_to_safe_mode(f"Missed heartbeat from {app_id}", met)
        if self._tick_count % 5 == 0:
            self._publish(VehicleModeReport(
                source_app_id=self._app_id, timestamp_met_s=met,
                current_mode=self._vehicle_mode,
                active_faults=[f.get('description', '') for f in self._active_faults[-10:]],
                fdir_log=self._fdir_log[-20:],
            ))
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _handle_heartbeat(self, msg):
        app_id = msg.app_id_source if hasattr(msg, 'app_id_source') else msg.source_app_id
        if app_id in self._heartbeat_tracker:
            self._heartbeat_tracker[app_id] = {'last_met_s': msg.timestamp_met_s, 'missed': 0}

    def _handle_fault(self, msg):
        severity = msg.severity if hasattr(msg, 'severity') else 'WARNING'
        desc = msg.description if hasattr(msg, 'description') else ''
        self._active_faults.append({'severity': severity, 'description': desc})
        if len(self._active_faults) > 100:
            self._active_faults = self._active_faults[-50:]
        if severity == 'CRITICAL':
            self._transition_to_safe_mode(f"Critical fault: {desc}", msg.timestamp_met_s)
        elif severity == 'ERROR' and self._vehicle_mode == 'NOMINAL':
            self._vehicle_mode = 'DEGRADED'

    def _transition_to_safe_mode(self, reason, met_s):
        self._vehicle_mode = "SAFE_MODE"
        self._fdir_log.append(f"[{met_s:.1f}] SAFE_MODE: {reason}")
        self._publish(PointingModeCommand(
            source_app_id=self._app_id, timestamp_met_s=met_s, mode="SUN_POINT",
        ))

    def transition_to_nominal(self):
        self._vehicle_mode = "NOMINAL"
        self._active_faults.clear()

    @property
    def vehicle_mode(self):
        return self._vehicle_mode

    def get_telemetry(self):
        t = super().get_telemetry()
        t.update({'vehicle_mode': self._vehicle_mode, 'active_faults': len(self._active_faults)})
        return t
