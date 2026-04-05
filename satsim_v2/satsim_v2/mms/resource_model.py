"""Resource Model - ground-side resource prediction."""


class ResourceModel:
    def __init__(self):
        self._eps_state = {'soc': 1.0, 'generation_W': 0, 'load_W': 0}
        self._storage_state = {'used_bytes': 0, 'max_bytes': 4e9}
        self._propellant_state = {'mass_kg': 30.0}

    def update_from_telemetry(self, telemetry: dict):
        if 'soc' in telemetry:
            self._eps_state['soc'] = telemetry['soc']
        if 'generation_W' in telemetry:
            self._eps_state['generation_W'] = telemetry['generation_W']
        if 'mass_remaining_kg' in telemetry:
            self._propellant_state['mass_kg'] = telemetry['mass_remaining_kg']

    def check_feasibility(self, activity: dict) -> dict:
        power_ok = self._eps_state['soc'] > 0.5
        storage_ok = self._storage_state['used_bytes'] < self._storage_state['max_bytes'] * 0.85
        return {'feasible': power_ok and storage_ok, 'power_ok': power_ok, 'storage_ok': storage_ok}

    def get_state(self) -> dict:
        return {'eps': self._eps_state, 'storage': self._storage_state,
                'propellant': self._propellant_state}
