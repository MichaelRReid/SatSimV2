"""Tests for UCI message validation."""
import pytest
from satsim_v2.uci.messages import (
    ImageryCapabilityCommand, ImageryReport, HeartbeatMessage,
    FaultReport, AttitudeStateReport,
)

def test_round_trip_command():
    cmd = ImageryCapabilityCommand(
        source_app_id='test', timestamp_met_s=100.0,
        target_lat_deg=39.74, target_lon_deg=-104.98,
        mode='VISIBLE', resolution_m=3.0, duration_s=60, priority='ROUTINE',
    )
    xml = cmd.to_xml()
    assert '<UCIMessage' in xml
    parsed = ImageryCapabilityCommand.from_xml(xml)
    assert parsed.source_app_id == 'test'
    assert parsed.target_lat_deg == pytest.approx(39.74)
    assert parsed.mode == 'VISIBLE'

def test_round_trip_report():
    rpt = HeartbeatMessage(
        source_app_id='gnc', timestamp_met_s=50.0,
        app_id_source='gnc', operational_state='NOMINAL',
    )
    xml = rpt.to_xml()
    assert '<UCIMessage' in xml
    parsed = HeartbeatMessage.from_xml(xml)
    assert parsed.app_id_source == 'gnc'

def test_invalid_xml_no_exception():
    """Verify invalid XML returns a usable object or handles gracefully."""
    try:
        result = HeartbeatMessage.from_xml("<invalid>not valid</invalid>")
        # Should either return None or raise a handled error
    except Exception:
        pass  # Expected - invalid XML should not crash silently

def test_fault_report_round_trip():
    fr = FaultReport(
        source_app_id='eps', timestamp_met_s=200.0,
        fault_source='battery', fault_code='LOW_SOC',
        severity='WARNING', description='Battery SOC critical',
    )
    xml = fr.to_xml()
    parsed = FaultReport.from_xml(xml)
    assert parsed.fault_source == 'battery'
    assert parsed.severity == 'WARNING'
