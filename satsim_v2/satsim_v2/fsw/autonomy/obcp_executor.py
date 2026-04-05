"""OBCP Executor - executes uploaded Onboard Control Procedures."""
import yaml as _yaml
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import OBCPStatusReport

class OBCPExecutor(BaseApp):
    def __init__(self):
        super().__init__("obcp_executor", priority=3)
        self._procedures = {}
        self._active_procedures = {}

    def _on_initialize(self):
        self._subscribe("OBCPUploadCommand", self._handle_upload)
        self._subscribe("OBCPExecuteCommand", self._handle_execute)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        met = self._clock.met_s if self._clock else 0
        completed = []
        for pid, proc in self._active_procedures.items():
            proc['elapsed_s'] += dt_s
            steps = proc.get('steps', [])
            while proc['current_step'] < len(steps):
                step = steps[proc['current_step']]
                stype = step.get('type', 'command') if isinstance(step, dict) else 'command'
                if stype == 'wait_time':
                    if proc['elapsed_s'] < proc.get('wait_start', 0) + step.get('seconds', 0):
                        break
                proc['current_step'] += 1
                proc['wait_start'] = proc['elapsed_s']
            if proc['current_step'] >= len(steps):
                proc['state'] = 'COMPLETE'
                completed.append(pid)
            self._publish(OBCPStatusReport(
                source_app_id=self._app_id, timestamp_met_s=met,
                procedure_id=pid, state=proc['state'],
                current_step=proc['current_step'], elapsed_s=proc['elapsed_s'],
            ))
        for pid in completed:
            del self._active_procedures[pid]
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _handle_upload(self, msg):
        pid = msg.procedure_id
        try:
            steps = _yaml.safe_load(msg.obcp_yaml) if isinstance(msg.obcp_yaml, str) else msg.obcp_yaml
            if isinstance(steps, dict):
                steps = steps.get('steps', [])
            self._procedures[pid] = steps if isinstance(steps, list) else []
        except Exception:
            self._procedures[pid] = []

    def _handle_execute(self, msg):
        pid = msg.procedure_id
        if pid in self._procedures:
            self._active_procedures[pid] = {
                'steps': self._procedures[pid], 'current_step': 0,
                'elapsed_s': 0.0, 'state': 'RUNNING', 'wait_start': 0.0,
            }

    def upload_procedure(self, procedure_id, steps):
        self._procedures[procedure_id] = steps

    def execute_procedure(self, procedure_id):
        if procedure_id in self._procedures:
            self._active_procedures[procedure_id] = {
                'steps': self._procedures[procedure_id], 'current_step': 0,
                'elapsed_s': 0.0, 'state': 'RUNNING', 'wait_start': 0.0,
            }

    def get_telemetry(self):
        t = super().get_telemetry()
        t['active_procedures'] = list(self._active_procedures.keys())
        t['loaded_procedures'] = list(self._procedures.keys())
        return t
