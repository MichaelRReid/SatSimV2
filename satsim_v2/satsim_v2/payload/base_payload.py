"""Base Payload - abstract base for all payload instruments."""
from abc import abstractmethod
from enum import Enum
from ..bus.base_app import BaseApp, OperationalState
from ..uci.messages import PayloadPowerReport

class PayloadPowerState(Enum):
    OFF = "OFF"
    WARMUP = "WARMUP"
    OPERATIONAL = "OPERATIONAL"
    COOLDOWN = "COOLDOWN"
    STANDBY = "STANDBY"
    FAULT = "FAULT"

class BasePayload(BaseApp):
    def __init__(self, app_id: str, priority: int = 3):
        super().__init__(app_id, priority)
        self._power_state = PayloadPowerState.OFF
        self._warmup_time_s = 300
        self._cooldown_time_s = 60
        self._warmup_elapsed_s = 0.0
        self._cooldown_elapsed_s = 0.0
        self._power_draw_W = 0.0
        self._power_levels = {'standby': 5.0, 'warmup': 40.0, 'operational': 80.0, 'safe': 2.0}
        self._payload_id = app_id
        self._data_generated_bytes = 0

    def _on_initialize(self):
        self._load_payload_config()

    def _load_payload_config(self):
        payloads = self._config.get('payloads', {})
        for key, pcfg in payloads.items():
            if pcfg.get('payload_id') == self._payload_id:
                self._power_levels = pcfg.get('power_W', self._power_levels)
                self._warmup_time_s = pcfg.get('warmup_time_s', 300)
                self._cooldown_time_s = pcfg.get('cooldown_time_s', 60)
                self._init_from_config(pcfg)
                break

    def _init_from_config(self, cfg):
        pass

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            self._power_state = PayloadPowerState.OFF
            self._power_draw_W = 0.0
            return
        self._tick_count += 1
        self._update_power_state(dt_s)
        self._update_power_draw()
        met = self._clock.met_s if self._clock else 0
        self._publish(PayloadPowerReport(
            source_app_id=self._app_id, timestamp_met_s=met,
            payload_id=self._payload_id, power_state=self._power_state.value,
            power_draw_W=self._power_draw_W,
        ))
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _update_power_state(self, dt_s):
        if self._power_state == PayloadPowerState.WARMUP:
            self._warmup_elapsed_s += dt_s
            if self._warmup_elapsed_s >= self._warmup_time_s:
                self._power_state = PayloadPowerState.OPERATIONAL
        elif self._power_state == PayloadPowerState.COOLDOWN:
            self._cooldown_elapsed_s += dt_s
            if self._cooldown_elapsed_s >= self._cooldown_time_s:
                self._power_state = PayloadPowerState.STANDBY

    def _update_power_draw(self):
        state_map = {
            PayloadPowerState.OFF: 0.0,
            PayloadPowerState.STANDBY: self._power_levels.get('standby', 5.0),
            PayloadPowerState.WARMUP: self._power_levels.get('warmup', 40.0),
            PayloadPowerState.OPERATIONAL: self._power_levels.get('operational', 80.0),
            PayloadPowerState.COOLDOWN: self._power_levels.get('warmup', 40.0),
            PayloadPowerState.FAULT: self._power_levels.get('safe', 2.0),
        }
        self._power_draw_W = state_map.get(self._power_state, 0.0)

    def command_on(self):
        if self._power_state == PayloadPowerState.OFF:
            self._power_state = PayloadPowerState.STANDBY
            self._operational_state = OperationalState.NOMINAL

    def command_warmup(self):
        if self._power_state == PayloadPowerState.STANDBY:
            self._power_state = PayloadPowerState.WARMUP
            self._warmup_elapsed_s = 0.0

    def command_operational(self):
        self._power_state = PayloadPowerState.OPERATIONAL

    def command_standby(self):
        if self._power_state == PayloadPowerState.OPERATIONAL:
            self._power_state = PayloadPowerState.COOLDOWN
            self._cooldown_elapsed_s = 0.0
        else:
            self._power_state = PayloadPowerState.STANDBY

    def command_off(self):
        self._power_state = PayloadPowerState.OFF

    @abstractmethod
    def collect(self, task: dict) -> dict:
        pass

    def get_status(self) -> dict:
        return {'payload_id': self._payload_id, 'power_state': self._power_state.value,
                'power_draw_W': self._power_draw_W}

    def get_telemetry(self):
        t = super().get_telemetry()
        t.update(self.get_status())
        t['data_generated_bytes'] = self._data_generated_bytes
        return t
