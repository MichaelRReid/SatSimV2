"""Stored Command Sequencer - time-tagged command execution."""

import heapq
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import SequenceStatusReport, LoadSequenceCommand, AbortSequenceCommand


class StoredCommandSequencer(BaseApp):
    def __init__(self):
        super().__init__("sequencer", priority=1)
        self._sequences = {}  # seq_id -> {commands, state, current_step}
        self._time_queue = []  # heap of (met_s, seq_id, step_idx, cmd)

    def _on_initialize(self):
        self._subscribe("LoadSequenceCommand", self._handle_load)
        self._subscribe("AbortSequenceCommand", self._handle_abort)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        met = self._clock.met_s if self._clock else 0
        # Fire due commands
        while self._time_queue and self._time_queue[0][0] <= met:
            fire_met, seq_id, step_idx, cmd = heapq.heappop(self._time_queue)
            if seq_id in self._sequences and self._sequences[seq_id]['state'] == 'RUNNING':
                self._publish(cmd)
                self._sequences[seq_id]['current_step'] = step_idx + 1
                if self._sequences[seq_id]['current_step'] >= len(self._sequences[seq_id]['commands']):
                    self._sequences[seq_id]['state'] = 'COMPLETE'
                    self._publish_status(seq_id)
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def load_sequence(self, sequence_id: str, commands: list, base_met_s: float = None):
        met = base_met_s if base_met_s is not None else (self._clock.met_s if self._clock else 0)
        self._sequences[sequence_id] = {
            'commands': commands,
            'state': 'RUNNING',
            'current_step': 0,
            'total_steps': len(commands),
        }
        for i, entry in enumerate(commands):
            cmd = entry.get('command') if isinstance(entry, dict) else entry
            delay = entry.get('delay_s', i) if isinstance(entry, dict) else i
            fire_met = met + delay
            heapq.heappush(self._time_queue, (fire_met, sequence_id, i, cmd))
        self._publish_status(sequence_id)

    def abort_sequence(self, sequence_id: str):
        if sequence_id in self._sequences:
            self._sequences[sequence_id]['state'] = 'ABORTED'
            self._time_queue = [(t, s, i, c) for t, s, i, c in self._time_queue if s != sequence_id]
            heapq.heapify(self._time_queue)
            self._publish_status(sequence_id)

    def pause_sequence(self, sequence_id: str):
        if sequence_id in self._sequences:
            self._sequences[sequence_id]['state'] = 'PAUSED'

    def resume_sequence(self, sequence_id: str):
        if sequence_id in self._sequences:
            self._sequences[sequence_id]['state'] = 'RUNNING'

    def _handle_load(self, msg):
        cmds = msg.commands if hasattr(msg, 'commands') else []
        self.load_sequence(msg.sequence_id, cmds)

    def _handle_abort(self, msg):
        self.abort_sequence(msg.sequence_id)

    def _publish_status(self, seq_id: str):
        seq = self._sequences.get(seq_id, {})
        self._publish(SequenceStatusReport(
            source_app_id=self._app_id,
            timestamp_met_s=self._clock.met_s if self._clock else 0,
            sequence_id=seq_id,
            state=seq.get('state', 'UNKNOWN'),
            current_step=seq.get('current_step', 0),
            total_steps=seq.get('total_steps', 0),
        ))

    def get_telemetry(self):
        t = super().get_telemetry()
        t['active_sequences'] = {k: v['state'] for k, v in self._sequences.items()}
        return t
