"""Subsystem FDIR - Level 2."""
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import SubsystemFaultReport, CalibrationCommand

class SubsystemFDIR(BaseApp):
    def __init__(self):
        super().__init__("subsystem_fdir", priority=4)
        self._subsystem_groups = {}
        self._active_faults = []

    def _on_initialize(self):
        fdir_cfg = self._config.get('fdir', {})
        self._subsystem_groups = fdir_cfg.get('subsystem_groups', {})
        self._subscribe("FaultReport", self._handle_fault)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _handle_fault(self, msg):
        severity = msg.severity if hasattr(msg, 'severity') else 'WARNING'
        source = msg.fault_source if hasattr(msg, 'fault_source') else ''
        self._active_faults.append({'source': source, 'severity': severity})
        if len(self._active_faults) > 100:
            self._active_faults = self._active_faults[-50:]
        for group_name, group in self._subsystem_groups.items():
            apps = group.get('apps', [])
            if source in apps or any(source.startswith(a) for a in apps):
                if severity == 'ERROR':
                    met = self._clock.met_s if self._clock else 0
                    self._publish(SubsystemFaultReport(
                        source_app_id=self._app_id, timestamp_met_s=met,
                        subsystem=group_name, fault_description=f"Fault in {source}",
                        severity=severity, action_taken="recovery_initiated",
                    ))
                    self._publish(CalibrationCommand(
                        source_app_id=self._app_id, timestamp_met_s=met,
                        sensor_id=source, calibration_type="RESET",
                    ))
                break

    def get_telemetry(self):
        t = super().get_telemetry()
        t['active_faults'] = len(self._active_faults)
        return t
