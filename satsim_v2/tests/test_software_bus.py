"""Tests for software bus."""
import pytest
from satsim_v2.bus.software_bus import SoftwareBus

@pytest.fixture(autouse=True)
def reset_bus():
    SoftwareBus.reset_singleton()
    yield
    SoftwareBus.reset_singleton()

class MockMessage:
    pass

class AnotherMessage:
    pass

def test_publish_subscribe():
    """Verify message reaches all subscribers."""
    bus = SoftwareBus()
    received = []
    bus.subscribe("MockMessage", lambda m: received.append(m), "app1")
    bus.subscribe("MockMessage", lambda m: received.append(m), "app2")
    msg = MockMessage()
    bus.publish(msg)
    bus.process_queue()
    assert len(received) == 2

def test_no_cross_coupling():
    """Verify subscribers only get their message type."""
    bus = SoftwareBus()
    mock_received = []
    another_received = []
    bus.subscribe("MockMessage", lambda m: mock_received.append(m), "app1")
    bus.subscribe("AnotherMessage", lambda m: another_received.append(m), "app2")
    bus.publish(MockMessage())
    bus.process_queue()
    assert len(mock_received) == 1
    assert len(another_received) == 0

def test_message_log():
    """Verify log returns correct messages."""
    bus = SoftwareBus()
    for _ in range(5):
        bus.publish(MockMessage())
    for _ in range(3):
        bus.publish(AnotherMessage())
    bus.process_queue()
    all_msgs = bus.get_message_log(100)
    assert len(all_msgs) == 8
    mock_msgs = bus.get_message_log(100, "MockMessage")
    assert len(mock_msgs) == 5

def test_unsubscribe():
    """Verify unsubscribe stops message delivery."""
    bus = SoftwareBus()
    received = []
    bus.subscribe("MockMessage", lambda m: received.append(m), "app1")
    bus.publish(MockMessage())
    bus.process_queue()
    assert len(received) == 1
    bus.unsubscribe("app1", "MockMessage")
    bus.publish(MockMessage())
    bus.process_queue()
    assert len(received) == 1
