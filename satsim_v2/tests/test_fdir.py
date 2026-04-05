"""Tests for FDIR subsystem."""
import pytest
from satsim_v2.bus.software_bus import SoftwareBus
from satsim_v2.core.clock import SimulationClock
from satsim_v2.core.osal import SimOSAL
from satsim_v2.fsw.fdir.system_fdir import SystemFDIR
from satsim_v2.fsw.fdir.subsystem_fdir import SubsystemFDIR
from satsim_v2.fsw.fdir.component_fdir import ComponentFDIR
from satsim_v2.fsw.fdir.limit_monitor import TelemetryLimitMonitor
from satsim_v2.uci.messages import FaultReport, HeartbeatMessage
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

def test_component_fdir_tracks_faults(config):
    bus = SoftwareBus()
    clock = SimulationClock()
    osal = SimOSAL(clock)
    cfdir = ComponentFDIR()
    cfdir.initialize(config, bus, clock, osal)
    fault = FaultReport(source_app_id='test', timestamp_met_s=0,
                        fault_source='sensor_a', fault_code='FAIL', severity='WARNING',
                        description='test fault')
    bus.publish(fault)
    bus.process_queue()
    assert cfdir.get_telemetry()['fault_counts'].get('sensor_a', 0) >= 1

def test_system_fdir_safe_mode(config):
    bus = SoftwareBus()
    clock = SimulationClock()
    osal = SimOSAL(clock)
    sfdir = SystemFDIR()
    sfdir.initialize(config, bus, clock, osal)
    # Inject critical fault
    fault = FaultReport(source_app_id='test', timestamp_met_s=0,
                        fault_source='gnc', fault_code='FAIL', severity='CRITICAL',
                        description='critical gnc failure')
    bus.publish(fault)
    bus.process_queue()
    assert sfdir.vehicle_mode == 'SAFE_MODE'

def test_heartbeat_tracking(config):
    bus = SoftwareBus()
    clock = SimulationClock()
    osal = SimOSAL(clock)
    sfdir = SystemFDIR()
    sfdir.initialize(config, bus, clock, osal)
    sfdir.register_monitored_app("test_app")
    hb = HeartbeatMessage(source_app_id='test_app', timestamp_met_s=1.0,
                           app_id_source='test_app', operational_state='NOMINAL')
    bus.publish(hb)
    bus.process_queue()
    # Should have updated tracker
    assert sfdir._heartbeat_tracker['test_app']['missed'] == 0

def test_limit_monitor(config):
    bus = SoftwareBus()
    clock = SimulationClock()
    osal = SimOSAL(clock)
    lm = TelemetryLimitMonitor()
    lm.initialize(config, bus, clock, osal)
    lm.register_limits("temperature", {'yellow_high': 300, 'red_high': 350})
    clock.advance(20)
    lm.check_value("temperature", 310, "thermal", clock.met_s)
    bus.process_queue()
    violations = bus.get_message_log(100, 'LimitViolationEvent')
    assert len(violations) >= 1
