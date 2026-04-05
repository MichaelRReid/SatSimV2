"""Deterministic simulation engine - the main tick loop."""

import os
import yaml
from typing import Optional

from .clock import SimulationClock
from .osal import SimOSAL
from .psp import SimPSP


class SimulationEngine:
    """Main simulation engine with deterministic fixed-step tick loop."""

    def __init__(self, config_dir: Optional[str] = None):
        self._config_dir = config_dir
        self._config: dict = {}
        self._clock: Optional[SimulationClock] = None
        self._osal: Optional[SimOSAL] = None
        self._psp: Optional[SimPSP] = None
        self._bus = None
        self._apps: list = []
        self._orbit_propagator = None
        self._environment_models: dict = {}
        self._thermal_model = None
        self._initialized = False
        self._step_size_s = 1.0

        if config_dir:
            self.load_config(config_dir)

    def load_config(self, config_dir: str) -> None:
        """Load all YAML config files from config directory."""
        self._config_dir = config_dir
        self._config = {}
        for fname in os.listdir(config_dir):
            if fname.endswith('.yaml') or fname.endswith('.yml'):
                fpath = os.path.join(config_dir, fname)
                with open(fpath, 'r') as f:
                    key = os.path.splitext(fname)[0]
                    self._config[key] = yaml.safe_load(f)

        # Load payload configs
        payloads_dir = os.path.join(config_dir, 'payloads')
        if os.path.isdir(payloads_dir):
            self._config['payloads'] = {}
            for fname in os.listdir(payloads_dir):
                if fname.endswith('.yaml') or fname.endswith('.yml'):
                    fpath = os.path.join(payloads_dir, fname)
                    with open(fpath, 'r') as f:
                        key = os.path.splitext(fname)[0]
                        self._config['payloads'][key] = yaml.safe_load(f)

        # Extract step size from orbit config
        if 'orbit' in self._config:
            prop_cfg = self._config['orbit'].get('propagator', {})
            self._step_size_s = prop_cfg.get('step_size_s', 1.0)

    def initialize(self) -> None:
        """Initialize all simulation components."""
        from ..bus.software_bus import SoftwareBus
        from ..orbit.propagator import OrbitalPropagator
        from ..environment.solar_model import SolarModel
        from ..environment.atmosphere import AtmosphereModel
        from ..environment.magnetic_field import MagneticFieldModel

        # Initialize core
        vehicle_cfg = self._config.get('vehicle', {})
        mission_cfg = vehicle_cfg.get('mission', {})
        epoch_utc = mission_cfg.get('epoch_utc', '2026-01-01T00:00:00Z')

        self._clock = SimulationClock(epoch_utc=epoch_utc, time_acceleration_factor=60.0)
        self._osal = SimOSAL(self._clock)
        self._psp = SimPSP(self._clock)
        self._bus = SoftwareBus()

        # Initialize orbit propagator
        orbit_cfg = self._config.get('orbit', {})
        self._orbit_propagator = OrbitalPropagator(orbit_cfg, vehicle_cfg.get('vehicle', {}))

        # Initialize environment models
        self._environment_models['solar'] = SolarModel()
        self._environment_models['atmosphere'] = AtmosphereModel()
        self._environment_models['magnetic'] = MagneticFieldModel()

        self._initialized = True

    def register_app(self, app) -> None:
        """Register an FSW app."""
        app.initialize(self._config, self._bus, self._clock, self._osal)
        self._apps.append(app)

    def tick(self, wall_dt_s: float = None) -> None:
        """Advance simulation by one step."""
        if not self._initialized:
            self.initialize()

        dt_s = self._step_size_s if wall_dt_s is None else wall_dt_s * self._clock.time_acceleration_factor

        # 1. Propagate orbit
        if self._orbit_propagator:
            self._orbit_propagator.propagate(dt_s)

        # 2. Update environment models
        sun_pos = self._environment_models.get('solar')
        if sun_pos:
            sun_pos.update(self._clock.met_s)

        # 3. Fire due clock callbacks
        self._clock.advance(dt_s)
        self._clock.fire_due_callbacks(dt_s)

        # 4. Process software bus message queue
        if self._bus:
            self._bus.process_queue()

        # 5. Tick all apps
        for app in self._apps:
            app.tick(dt_s)

    def run(self, duration_s: float, real_time: bool = False) -> None:
        """Run simulation for specified simulated duration."""
        import time as _time
        elapsed_s = 0.0
        while elapsed_s < duration_s:
            step = min(self._step_size_s, duration_s - elapsed_s)
            if real_time:
                wall_start = _time.monotonic()

            # Direct tick without wall_dt conversion
            if self._orbit_propagator:
                self._orbit_propagator.propagate(step)
            self._clock.advance(step)
            self._clock.fire_due_callbacks(step)
            if self._bus:
                self._bus.process_queue()
            for app in self._apps:
                app.tick(step)

            elapsed_s += step

            if real_time:
                wall_elapsed = _time.monotonic() - wall_start
                sleep_time = step - wall_elapsed
                if sleep_time > 0:
                    _time.sleep(sleep_time)

    def reset(self) -> None:
        """Reset simulation to initial conditions."""
        if self._clock:
            self._clock.reset()
        if self._osal:
            self._osal.reset()
        if self._bus:
            self._bus.reset()
        for app in self._apps:
            app.shutdown()
        self._apps.clear()
        if self._config_dir:
            self.load_config(self._config_dir)
        self._initialized = False

    @property
    def clock(self) -> SimulationClock:
        return self._clock

    @property
    def bus(self):
        return self._bus

    @property
    def osal(self) -> SimOSAL:
        return self._osal

    @property
    def psp(self) -> SimPSP:
        return self._psp

    @property
    def config(self) -> dict:
        return self._config

    @property
    def orbit_propagator(self):
        return self._orbit_propagator

    @property
    def environment_models(self) -> dict:
        return self._environment_models

    @property
    def apps(self) -> list:
        return self._apps

    @property
    def step_size_s(self) -> float:
        return self._step_size_s
