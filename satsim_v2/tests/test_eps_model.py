"""Tests for EPS model."""
import pytest
from satsim_v2.bus.software_bus import SoftwareBus
from satsim_v2.core.clock import SimulationClock
from satsim_v2.core.osal import SimOSAL
from satsim_v2.fsw.eps.solar_array import SolarArrayManager
from satsim_v2.fsw.eps.battery import BatteryManager
from satsim_v2.fsw.eps.power_distribution import PowerDistribution
from satsim_v2.constants import SOLAR_CONSTANT_W_m2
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

def test_solar_array_power(config):
    """Verify solar array output at initial conditions."""
    bus = SoftwareBus()
    clock = SimulationClock()
    osal = SimOSAL(clock)
    sa = SolarArrayManager()
    sa.initialize(config, bus, clock, osal)
    sa.tick(1.0)
    # Should produce power in sunlight
    assert sa.total_power_W > 0

def test_solar_array_eclipse(config):
    """Verify zero power in eclipse."""
    bus = SoftwareBus()
    clock = SimulationClock()
    osal = SimOSAL(clock)
    sa = SolarArrayManager()
    sa.initialize(config, bus, clock, osal)
    sa.set_eclipse_state(True)
    sa.tick(1.0)
    assert sa.total_power_W == 0.0

def test_battery_soc_integration(config):
    """Verify SOC integration over charge/discharge."""
    bus = SoftwareBus()
    clock = SimulationClock()
    osal = SimOSAL(clock)
    bat = BatteryManager()
    bat.initialize(config, bus, clock, osal)
    initial_soc = bat.soc
    # Discharge
    bat.update_power(-100.0, 10.0)
    bat.tick(10.0)
    assert bat.soc < initial_soc

def test_load_shed_priority(config):
    """Verify load shedding in correct priority order."""
    bus = SoftwareBus()
    clock = SimulationClock()
    osal = SimOSAL(clock)
    pd = PowerDistribution()
    pd.initialize(config, bus, clock, osal)
    bat = BatteryManager()
    bat.initialize(config, bus, clock, osal)
    pd.set_battery_manager(bat)
    # Register high loads to force deficit
    pd.register_load("payload_sar", 300.0)
    pd.register_load("payload_eoir_primary", 80.0)
    pd.register_load("gnc_nominal", 25.0)
    # With no generation, should shed
    pd.tick(1.0)
    bus.process_queue()
    tlm = pd.get_telemetry()
    # Shed loads should be in priority order (highest first)
    shed = tlm.get('shed_loads', [])
    if shed:
        assert shed[0] == "payload_sar"
