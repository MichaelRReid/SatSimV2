"""Monitor and Control - ground-side spacecraft state model."""


class MonitorControl:
    def __init__(self):
        self._state_model = {}
        self._telemetry_history = []

    def update_from_telemetry(self, app_id: str, telemetry: dict):
        self._state_model[app_id] = telemetry
        self._telemetry_history.append({'app_id': app_id, 'data': telemetry})
        if len(self._telemetry_history) > 10000:
            self._telemetry_history = self._telemetry_history[-5000:]

    def get_parameter(self, app_id: str, param_name: str):
        return self._state_model.get(app_id, {}).get(param_name)

    def get_state_summary(self) -> dict:
        return {app_id: {'operational_state': data.get('operational_state', 'UNKNOWN')}
                for app_id, data in self._state_model.items()}
