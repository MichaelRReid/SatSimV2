"""Flight Dynamics - ground-side orbit determination and maneuver planning."""

import math
from ..constants import MU_EARTH_m3_s2, TWO_PI


class FlightDynamics:
    def __init__(self):
        self._nav_state = {}
        self._maneuver_plans = []

    def update_from_navigation(self, nav_report: dict):
        self._nav_state = nav_report

    def compute_orbit_period(self, sma_m: float) -> float:
        return TWO_PI * math.sqrt(sma_m**3 / MU_EARTH_m3_s2)

    def design_hohmann_transfer(self, r1_m: float, r2_m: float) -> dict:
        v1 = math.sqrt(MU_EARTH_m3_s2 / r1_m)
        a_t = (r1_m + r2_m) / 2
        v_t1 = math.sqrt(MU_EARTH_m3_s2 * (2 / r1_m - 1 / a_t))
        v_t2 = math.sqrt(MU_EARTH_m3_s2 * (2 / r2_m - 1 / a_t))
        v2 = math.sqrt(MU_EARTH_m3_s2 / r2_m)
        return {
            'delta_v1_m_s': v_t1 - v1,
            'delta_v2_m_s': v2 - v_t2,
            'total_delta_v_m_s': abs(v_t1 - v1) + abs(v2 - v_t2),
            'transfer_time_s': math.pi * math.sqrt(a_t**3 / MU_EARTH_m3_s2),
        }

    def get_state(self) -> dict:
        return self._nav_state
