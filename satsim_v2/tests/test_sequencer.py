"""Tests for stored command sequencer."""
import pytest
from satsim_v2.bus.software_bus import SoftwareBus
from satsim_v2.core.clock import SimulationClock
from satsim_v2.core.osal import SimOSAL
from satsim_v2.fsw.cdh.sequencer import StoredCommandSequencer
from satsim_v2.uci.messages import PointingModeCommand

@pytest.fixture(autouse=True)
def reset_bus():
    SoftwareBus.reset_singleton()
    yield
    SoftwareBus.reset_singleton()

def test_time_tagged_command():
    bus = SoftwareBus()
    clock = SimulationClock()
    osal = SimOSAL(clock)
    seq = StoredCommandSequencer()
    seq.initialize({}, bus, clock, osal)
    cmd = PointingModeCommand(source_app_id='seq', timestamp_met_s=0, mode='SUN_POINT')
    seq.load_sequence("seq1", [{'command': cmd, 'delay_s': 5.0}], base_met_s=0)
    # Before fire time
    clock.advance(3.0)
    seq.tick(3.0)
    bus.process_queue()
    pointing_msgs = bus.get_message_log(100, 'PointingModeCommand')
    assert len(pointing_msgs) == 0
    # After fire time
    clock.advance(3.0)
    seq.tick(3.0)
    bus.process_queue()
    pointing_msgs = bus.get_message_log(100, 'PointingModeCommand')
    assert len(pointing_msgs) >= 1

def test_sequence_abort():
    bus = SoftwareBus()
    clock = SimulationClock()
    osal = SimOSAL(clock)
    seq = StoredCommandSequencer()
    seq.initialize({}, bus, clock, osal)
    cmd1 = PointingModeCommand(source_app_id='seq', timestamp_met_s=0, mode='SUN_POINT')
    cmd2 = PointingModeCommand(source_app_id='seq', timestamp_met_s=0, mode='NADIR_POINT')
    seq.load_sequence("seq2", [
        {'command': cmd1, 'delay_s': 2.0},
        {'command': cmd2, 'delay_s': 10.0},
    ], base_met_s=0)
    clock.advance(3.0)
    seq.tick(3.0)
    bus.process_queue()
    seq.abort_sequence("seq2")
    clock.advance(10.0)
    seq.tick(10.0)
    bus.process_queue()
    # Second command should not have fired
    pointing_msgs = bus.get_message_log(100, 'PointingModeCommand')
    nadir = [m for m in pointing_msgs if getattr(m, 'mode', '') == 'NADIR_POINT']
    assert len(nadir) == 0
