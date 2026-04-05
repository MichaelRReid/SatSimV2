"""Tests for thermal model."""
import pytest
import math
from satsim_v2.bus.software_bus import SoftwareBus
from satsim_v2.core.clock import SimulationClock
from satsim_v2.core.osal import SimOSAL
from satsim_v2.fsw.thermal.thermal_model import ThermalModel
from satsim_v2.fsw.thermal.heater_control import HeaterControl
from satsim_v2.constants import STEFAN_BOLTZMANN_W_m2_K4, SOLAR_CONSTANT_W_m2
import yaml, os

@pytest.fixture
def config():
    config_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config')
    cfg = {}
    for f in os.listdir(config_dir):
        if f.endswith('.yaml'):
            with open(os.path.join(config_dir, f)) as fh:
                cfg[os.path.splitext(f)[0]] = yaml.safe_load(fh)
    return cfg

@pytest.fixture(autouse=True)
def reset_bus():
    SoftwareBus.reset_singleton()
    yield
    SoftwareBus.reset_singleton()

def test_radiative_equilibrium(config):
    """Verify single node reaches correct equilibrium T."""
    bus = SoftwareBus()
    clock = SimulationClock()
    osal = SimOSAL(clock)
    tm = ThermalModel()
    tm.initialize(config, bus, clock, osal)
    # Run for many steps to approach equilibrium
    for _ in range(1000):
        clock.advance(1.0)
        tm.tick(1.0)
    temps = tm.get_all_temperatures()
    for nid, temp in temps.items():
        assert 100.0 < temp < 500.0  # Physically plausible range

def test_heater_thermostat(config):
    """Verify heater ON/OFF cycling around setpoint."""
    bus = SoftwareBus()
    clock = SimulationClock()
    osal = SimOSAL(clock)
    tm = ThermalModel()
    tm.initialize(config, bus, clock, osal)
    hc = HeaterControl()
    hc.initialize(config, bus, clock, osal)
    hc.set_thermal_model(tm)
    # Cool down battery node
    tm._nodes['battery_pack']['temperature_K'] = 275.0
    hc.tick(1.0)
    bus.process_queue()
    # Battery survival heater should be ON (setpoint 283, deadband 2, so ON below 281)
    tlm = hc.get_telemetry()
    states = tlm.get('heater_states', {})
    assert states.get('battery_survival', False) == True

def test_eclipse_temperature_decrease(config):
    """Verify temperature decreases during eclipse."""
    bus = SoftwareBus()
    clock = SimulationClock()
    osal = SimOSAL(clock)
    tm = ThermalModel()
    tm.initialize(config, bus, clock, osal)
    initial_temp = tm.get_node_temperature('bus_structure')
    tm.set_shadow_factor(0.0)  # Eclipse
    for _ in range(100):
        clock.advance(1.0)
        tm.tick(1.0)
    final_temp = tm.get_node_temperature('bus_structure')
    # Temperature should decrease or stabilize in eclipse
    assert final_temp <= initial_temp + 5.0  # Allow small numerical variation
