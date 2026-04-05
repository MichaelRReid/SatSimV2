"""Command Ingest application - validates and routes uplinked commands."""

from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import FaultReport


class CommandIngestApp(BaseApp):
    def __init__(self):
        super().__init__("command_ingest", priority=0)
        self._sequence_counters = {}
        self._accepted_count = 0
        self._rejected_count = 0
        self._command_queue = []

    def _on_initialize(self):
        self._subscribe("UplinkData", self._handle_uplink)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        # Process queued commands
        for cmd in self._command_queue:
            self._publish(cmd)
        self._command_queue.clear()
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _handle_uplink(self, msg):
        if hasattr(msg, 'command'):
            cmd = msg.command
            if self._validate_command(cmd):
                self._accepted_count += 1
                self._command_queue.append(cmd)
            else:
                self._rejected_count += 1

    def _validate_command(self, cmd) -> bool:
        if not hasattr(cmd, 'source_app_id'):
            return False
        src = cmd.source_app_id
        if hasattr(cmd, 'sequence_count'):
            expected = self._sequence_counters.get(src, 0)
            if cmd.sequence_count != expected and expected > 0:
                self._publish(FaultReport(
                    source_app_id=self._app_id,
                    timestamp_met_s=self._clock.met_s if self._clock else 0,
                    fault_source=src,
                    fault_code="SEQ_GAP",
                    severity="WARNING",
                    description=f"Sequence gap: expected {expected}, got {cmd.sequence_count}"
                ))
            self._sequence_counters[src] = cmd.sequence_count + 1
        return True

    def ingest_command(self, cmd):
        """Direct command ingestion for ground station interface."""
        self._accepted_count += 1
        self._publish(cmd)

    def get_telemetry(self):
        t = super().get_telemetry()
        t.update({'accepted_count': self._accepted_count, 'rejected_count': self._rejected_count})
        return t
