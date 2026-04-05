"""Propellant Manager - mass bookkeeping and PVT cross-check."""
import math
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import PropellantReport, FaultReport
from ...constants import G0_m_s2

class PropellantManager(BaseApp):
    def __init__(self):
        super().__init__("propellant_manager", priority=2)
        self._initial_mass_kg = 30.0
        self._consumed_mass_kg = 0.0
        self._pressure_Pa = 2.1e6
        self._temperature_K = 293.0
        self._initial_pressure_Pa = 2.1e6
        self._total_isp_s = 220.0
        self._warning_issued = False

    def _on_initialize(self):
        prop_cfg = self._config.get('propulsion', {})
        pcfg = prop_cfg.get('propellant', {})
        self._initial_mass_kg = float(pcfg.get('propellant_mass_kg', 30.0))
        self._pressure_Pa = float(pcfg.get('initial_pressure_Pa', 2.1e6))
        self._initial_pressure_Pa = self._pressure_Pa
        self._subscribe("ThrusterReport", self._handle_thruster)

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        remaining = self._initial_mass_kg - self._consumed_mass_kg
        met = self._clock.met_s if self._clock else 0
        if remaining < 0.1 * self._initial_mass_kg and not self._warning_issued:
            self._publish(FaultReport(
                source_app_id=self._app_id, timestamp_met_s=met,
                fault_source="propellant", fault_code="LOW_PROP",
                severity="WARNING", description=f"Low propellant: {remaining:.2f} kg",
            ))
            self._warning_issued = True
        vehicle_cfg = self._config.get('vehicle', {})
        v = vehicle_cfg.get('vehicle', vehicle_cfg)
        dry_mass = v.get('dry_mass_kg', 420.0)
        dv_remaining = self._total_isp_s * G0_m_s2 * math.log((dry_mass + remaining) / dry_mass) if remaining > 0 else 0
        pvt_mass = self._initial_mass_kg * max(self._pressure_Pa / self._initial_pressure_Pa, 0)
        self._publish(PropellantReport(
            source_app_id=self._app_id, timestamp_met_s=met,
            mass_remaining_kg=remaining, pressure_Pa=self._pressure_Pa,
            temperature_K=self._temperature_K, bookkeeping_mass_kg=remaining,
            pvt_mass_kg=pvt_mass, delta_v_remaining_m_s=dv_remaining,
        ))
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _handle_thruster(self, msg):
        if hasattr(msg, 'prop_consumed_kg'):
            self._consumed_mass_kg += msg.prop_consumed_kg
            frac = max((self._initial_mass_kg - self._consumed_mass_kg) / self._initial_mass_kg, 0.1)
            self._pressure_Pa = self._initial_pressure_Pa * frac

    @property
    def mass_remaining_kg(self):
        return self._initial_mass_kg - self._consumed_mass_kg

    def get_telemetry(self):
        t = super().get_telemetry()
        t.update({'mass_remaining_kg': self.mass_remaining_kg, 'pressure_Pa': self._pressure_Pa})
        return t
