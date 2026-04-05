"""Heater Control - thermostat logic for survival and operational heaters."""
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import HeaterStatusReport

class HeaterControl(BaseApp):
    def __init__(self):
        super().__init__("heater_control", priority=3)
        self._heaters = {}
        self._thermal_model = None
        self._total_heater_power_W = 0.0

    def _on_initialize(self):
        thermal_cfg = self._config.get('thermal', {})
        for h in thermal_cfg.get('heaters', []):
            self._heaters[h['id']] = {
                'node': h.get('node', ''), 'power_W': h.get('power_W', 5.0),
                'setpoint_K': h.get('setpoint_K', 283.0), 'deadband_K': h.get('deadband_K', 2.0),
                'mode': h.get('mode', 'survival'), 'state': False,
            }

    def set_thermal_model(self, thermal_model):
        self._thermal_model = thermal_model

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        self._total_heater_power_W = 0.0
        for hid, heater in self._heaters.items():
            if heater['mode'] == 'operational' and self._operational_state == OperationalState.SAFE_MODE:
                heater['state'] = False
                continue
            if self._thermal_model:
                temp_K = self._thermal_model.get_node_temperature(heater['node'])
                if temp_K < heater['setpoint_K'] - heater['deadband_K']:
                    heater['state'] = True
                elif temp_K > heater['setpoint_K'] + heater['deadband_K']:
                    heater['state'] = False
                if heater['state']:
                    self._thermal_model.set_heater_power(heater['node'], heater['power_W'])
                    self._total_heater_power_W += heater['power_W']
                else:
                    self._thermal_model.set_heater_power(heater['node'], 0.0)
        met = self._clock.met_s if self._clock else 0
        self._publish(HeaterStatusReport(
            source_app_id=self._app_id, timestamp_met_s=met,
            heater_states={hid: h['state'] for hid, h in self._heaters.items()},
            total_heater_power_W=self._total_heater_power_W,
        ))
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def get_telemetry(self):
        t = super().get_telemetry()
        t.update({'heater_states': {hid: h['state'] for hid, h in self._heaters.items()},
                  'total_heater_power_W': self._total_heater_power_W})
        return t
