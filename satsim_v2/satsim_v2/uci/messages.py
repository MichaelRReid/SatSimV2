"""UCI message dataclasses for SatSim V2.

Every inter-subsystem message is represented as a Python dataclass that can
round-trip through XML.  Schema validation is attempted but failures are
logged as warnings so that the simulation can still run when the XSD file
is not reachable.
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass, field, fields
from typing import Any, ClassVar, Dict, List, Optional

from lxml import etree

logger = logging.getLogger(__name__)

UCI_NS = "urn:satsim:uci:v6"
NSMAP = {None: UCI_NS}


def _try_validate(xml_bytes: bytes) -> None:
    """Best-effort schema validation.  Warns on failure instead of raising."""
    try:
        from .schema_loader import get_uci_schema
        schema = get_uci_schema()
        doc = etree.fromstring(xml_bytes)
        if not schema.validate(doc):
            for err in schema.error_log:
                logger.warning("UCI schema validation: %s", err)
    except Exception as exc:  # noqa: BLE001
        logger.warning("UCI schema validation skipped: %s", exc)


# ── helpers ────────────────────────────────────────────────────────────

def _elem(parent: etree._Element, tag: str, text: str | None = None) -> etree._Element:
    """Create a child element, optionally setting its text."""
    e = etree.SubElement(parent, tag)
    if text is not None:
        e.text = str(text)
    return e


def _serialize_value(parent: etree._Element, tag: str, value: Any) -> None:
    """Serialize a Python value into an XML child element."""
    if isinstance(value, list):
        list_el = _elem(parent, tag)
        for item in value:
            if isinstance(item, dict):
                item_el = _elem(list_el, "item")
                for k, v in item.items():
                    _serialize_value(item_el, k, v)
            else:
                _elem(list_el, "item", str(item))
    elif isinstance(value, dict):
        dict_el = _elem(parent, tag)
        for k, v in value.items():
            _serialize_value(dict_el, k, v)
    else:
        _elem(parent, tag, str(value))


def _deserialize_element(el: etree._Element) -> Any:
    """Recursively turn an XML element back into a Python value."""
    children = list(el)
    if not children:
        return el.text if el.text else ""
    # If all children are <item>, treat as list
    if all(c.tag == "item" for c in children):
        return [_deserialize_element(c) for c in children]
    # Otherwise treat as dict
    result: dict = {}
    for c in children:
        result[c.tag] = _deserialize_element(c)
    return result


def _cast(value: Any, target_type: type) -> Any:
    """Cast a deserialized string/structure to the expected Python type."""
    if value is None:
        return None

    origin = getattr(target_type, '__origin__', None)

    # list[float], list[dict], List[...] etc.
    if origin is list or target_type is list:
        if isinstance(value, list):
            args = getattr(target_type, '__args__', None)
            if args:
                return [_cast(v, args[0]) for v in value]
            return value
        return value

    # dict
    if origin is dict or target_type is dict:
        if isinstance(value, dict):
            args = getattr(target_type, '__args__', None)
            if args and len(args) == 2:
                kt, vt = args
                return {_cast(k, kt): _cast(v, vt) for k, v in value.items()}
            return value
        return value

    # Optional[X]
    if origin is type(None) or (hasattr(target_type, '__args__') and type(None) in getattr(target_type, '__args__', ())):
        if value == "" or value is None:
            return None
        inner = [a for a in target_type.__args__ if a is not type(None)]
        if inner:
            return _cast(value, inner[0])
        return value

    # scalars
    if target_type is float:
        return float(value)
    if target_type is int:
        return int(float(value))
    if target_type is bool:
        return str(value).lower() in ("true", "1", "yes")
    if target_type is str:
        return str(value)

    return value


# ── base class ─────────────────────────────────────────────────────────

@dataclass
class UCIMessageBase:
    """Base class for all UCI messages."""

    _message_type: ClassVar[str] = "UCIMessageBase"

    source_app_id: str = ""
    timestamp_met_s: float = 0.0
    message_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    # ── serialisation ──────────────────────────────────────────────────

    def to_xml(self) -> str:
        """Serialize to a UCI XML string."""
        root = etree.Element(f"{{{UCI_NS}}}UCIMessage", nsmap=NSMAP)

        header = _elem(root, "Header")
        _elem(header, "message_id", self.message_id)
        _elem(header, "source_app_id", self.source_app_id)
        _elem(header, "timestamp_met_s", str(self.timestamp_met_s))
        _elem(header, "message_type", self._message_type)

        body = _elem(root, "Body")
        base_names = {"source_app_id", "timestamp_met_s", "message_id"}
        for f in fields(self):
            if f.name in base_names:
                continue
            val = getattr(self, f.name)
            _serialize_value(body, f.name, val)

        xml_bytes = etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)
        _try_validate(xml_bytes)
        return xml_bytes.decode("utf-8")

    @classmethod
    def from_xml(cls, xml_str: str) -> "UCIMessageBase":
        """Deserialize from a UCI XML string."""
        raw = xml_str.encode("utf-8") if isinstance(xml_str, str) else xml_str
        _try_validate(raw)

        root = etree.fromstring(raw)

        # Strip namespace helper
        def _local(el: etree._Element) -> str:
            tag = el.tag
            if "}" in tag:
                return tag.split("}", 1)[1]
            return tag

        # Parse header
        header_el = None
        body_el = None
        for child in root:
            lt = _local(child)
            if lt == "Header":
                header_el = child
            elif lt == "Body":
                body_el = child

        header_vals: dict = {}
        if header_el is not None:
            for ch in header_el:
                header_vals[_local(ch)] = ch.text

        # Parse body
        body_vals: dict = {}
        if body_el is not None:
            for ch in body_el:
                body_vals[_local(ch)] = _deserialize_element(ch)

        # Build kwargs
        base_names = {"source_app_id", "timestamp_met_s", "message_id"}
        kwargs: dict = {}
        kwargs["message_id"] = header_vals.get("message_id", str(uuid.uuid4()))
        kwargs["source_app_id"] = header_vals.get("source_app_id", "")
        ts = header_vals.get("timestamp_met_s", "0.0")
        kwargs["timestamp_met_s"] = float(ts) if ts else 0.0

        import typing
        resolved_hints = typing.get_type_hints(cls)
        cls_fields = {f.name for f in fields(cls)}
        for f_name in cls_fields:
            if f_name in base_names:
                continue
            raw_val = body_vals.get(f_name)
            if raw_val is not None:
                target_type = resolved_hints.get(f_name, str)
                kwargs[f_name] = _cast(raw_val, target_type)
            # else rely on default

        return cls(**kwargs)


# ════════════════════════════════════════════════════════════════════════
# COMMAND MESSAGES
# ════════════════════════════════════════════════════════════════════════

@dataclass
class ImageryCapabilityCommand(UCIMessageBase):
    _message_type: ClassVar[str] = "ImageryCapabilityCommand"
    target_lat_deg: float = 0.0
    target_lon_deg: float = 0.0
    mode: str = ""
    resolution_m: float = 0.0
    duration_s: float = 0.0
    priority: str = "ROUTINE"


@dataclass
class SARCollectionCommand(UCIMessageBase):
    _message_type: ClassVar[str] = "SARCollectionCommand"
    target_lat_deg: float = 0.0
    target_lon_deg: float = 0.0
    duration_s: float = 0.0
    priority: str = "ROUTINE"


@dataclass
class SlewCommand(UCIMessageBase):
    _message_type: ClassVar[str] = "SlewCommand"
    target_quaternion: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0, 1.0])


@dataclass
class PointingModeCommand(UCIMessageBase):
    _message_type: ClassVar[str] = "PointingModeCommand"
    mode: str = ""


@dataclass
class PowerModeCommand(UCIMessageBase):
    _message_type: ClassVar[str] = "PowerModeCommand"
    target_app_id: str = ""
    power_state: str = ""


@dataclass
class StatusRequest(UCIMessageBase):
    _message_type: ClassVar[str] = "StatusRequest"
    target_app_id: str = ""


@dataclass
class TelemetryDumpRequest(UCIMessageBase):
    _message_type: ClassVar[str] = "TelemetryDumpRequest"


@dataclass
class ThrusterFireCommand(UCIMessageBase):
    _message_type: ClassVar[str] = "ThrusterFireCommand"
    thruster_id: str = ""
    duration_ms: float = 0.0


@dataclass
class ManeuverCommand(UCIMessageBase):
    _message_type: ClassVar[str] = "ManeuverCommand"
    delta_v_m_s: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    burn_start_met_s: float = 0.0
    burn_duration_s: float = 0.0


@dataclass
class CalibrationCommand(UCIMessageBase):
    _message_type: ClassVar[str] = "CalibrationCommand"
    sensor_id: str = ""
    calibration_type: str = ""


@dataclass
class LoadSequenceCommand(UCIMessageBase):
    _message_type: ClassVar[str] = "LoadSequenceCommand"
    sequence_id: str = ""
    commands: List[dict] = field(default_factory=list)


@dataclass
class AbortSequenceCommand(UCIMessageBase):
    _message_type: ClassVar[str] = "AbortSequenceCommand"
    sequence_id: str = ""


@dataclass
class LoadTableCommand(UCIMessageBase):
    _message_type: ClassVar[str] = "LoadTableCommand"
    table_id: str = ""
    table_data: Dict[str, Any] = field(default_factory=dict)


@dataclass
class OBCPUploadCommand(UCIMessageBase):
    _message_type: ClassVar[str] = "OBCPUploadCommand"
    procedure_id: str = ""
    obcp_yaml: str = ""


@dataclass
class OBCPExecuteCommand(UCIMessageBase):
    _message_type: ClassVar[str] = "OBCPExecuteCommand"
    procedure_id: str = ""


# ════════════════════════════════════════════════════════════════════════
# REPORT MESSAGES
# ════════════════════════════════════════════════════════════════════════

@dataclass
class ImageryReport(UCIMessageBase):
    _message_type: ClassVar[str] = "ImageryReport"
    collection_id: str = ""
    status: str = ""
    niirs_rating: float = 0.0
    cloud_cover_pct: float = 0.0
    gsd_m: float = 0.0
    file_path: str = ""
    start_met_s: float = 0.0
    end_met_s: float = 0.0
    data_size_MB: float = 0.0


@dataclass
class SARImageReport(UCIMessageBase):
    _message_type: ClassVar[str] = "SARImageReport"
    collection_id: str = ""
    mode: str = ""
    swath_width_km: float = 0.0
    range_res_m: float = 0.0
    azimuth_res_m: float = 0.0
    data_size_MB: float = 0.0
    polarization: str = ""


@dataclass
class TargetDetectionReport(UCIMessageBase):
    _message_type: ClassVar[str] = "TargetDetectionReport"
    image_id: str = ""
    targets_detected: int = 0
    detection_probability: float = 0.0
    false_alarm_rate: float = 0.0


@dataclass
class AttitudeStateReport(UCIMessageBase):
    _message_type: ClassVar[str] = "AttitudeStateReport"
    quaternion: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0, 1.0])
    angular_rate_rad_s: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    pointing_error_deg: float = 0.0
    mode: str = ""
    sensor_status: str = ""


@dataclass
class NavigationStatusReport(UCIMessageBase):
    _message_type: ClassVar[str] = "NavigationStatusReport"
    position_eci_m: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    velocity_eci_m_s: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    lat_deg: float = 0.0
    lon_deg: float = 0.0
    alt_m: float = 0.0
    eclipse_status: str = ""
    next_contact_met_s: float = 0.0
    next_eclipse_entry_met_s: float = 0.0
    next_eclipse_exit_met_s: float = 0.0


@dataclass
class ManeuverStatusReport(UCIMessageBase):
    _message_type: ClassVar[str] = "ManeuverStatusReport"
    maneuver_id: str = ""
    status: str = ""
    delta_v_achieved_m_s: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    propellant_used_kg: float = 0.0


@dataclass
class SolarArrayReport(UCIMessageBase):
    _message_type: ClassVar[str] = "SolarArrayReport"
    power_W_per_wing: List[float] = field(default_factory=lambda: [0.0, 0.0])
    total_power_W: float = 0.0
    efficiency: float = 0.0
    degradation_factor: float = 1.0
    eclipse_state: str = ""


@dataclass
class BatteryReport(UCIMessageBase):
    _message_type: ClassVar[str] = "BatteryReport"
    soc: float = 0.0
    voltage_V: float = 0.0
    current_A: float = 0.0
    temperature_K: float = 0.0
    capacity_remaining_Ah: float = 0.0
    state: str = ""


@dataclass
class PowerBusReport(UCIMessageBase):
    _message_type: ClassVar[str] = "PowerBusReport"
    bus_voltage_V: float = 0.0
    total_load_W: float = 0.0
    generation_W: float = 0.0
    net_balance_W: float = 0.0
    shed_loads: List[str] = field(default_factory=list)


@dataclass
class PowerBudgetWarning(UCIMessageBase):
    _message_type: ClassVar[str] = "PowerBudgetWarning"
    predicted_deficit_Wh: float = 0.0
    time_to_deficit_s: float = 0.0
    recommendation: str = ""


@dataclass
class ThermalNodeReport(UCIMessageBase):
    _message_type: ClassVar[str] = "ThermalNodeReport"
    node_temperatures: Dict[str, float] = field(default_factory=dict)


@dataclass
class ThermalLimitEvent(UCIMessageBase):
    _message_type: ClassVar[str] = "ThermalLimitEvent"
    node_id: str = ""
    temperature_K: float = 0.0
    limit_type: str = ""
    limit_value_K: float = 0.0


@dataclass
class HeaterStatusReport(UCIMessageBase):
    _message_type: ClassVar[str] = "HeaterStatusReport"
    heater_states: Dict[str, str] = field(default_factory=dict)
    total_heater_power_W: float = 0.0


@dataclass
class LinkStatusReport(UCIMessageBase):
    _message_type: ClassVar[str] = "LinkStatusReport"
    link_id: str = ""
    state: str = ""
    data_rate_bps: float = 0.0
    contact_duration_s: float = 0.0
    bytes_downlinked: float = 0.0
    bytes_uplinked: float = 0.0


@dataclass
class ContactScheduleReport(UCIMessageBase):
    _message_type: ClassVar[str] = "ContactScheduleReport"
    contacts: List[dict] = field(default_factory=list)


@dataclass
class ThrusterReport(UCIMessageBase):
    _message_type: ClassVar[str] = "ThrusterReport"
    thruster_id: str = ""
    state: str = ""
    impulse_Ns: float = 0.0
    prop_consumed_kg: float = 0.0


@dataclass
class PropellantReport(UCIMessageBase):
    _message_type: ClassVar[str] = "PropellantReport"
    mass_remaining_kg: float = 0.0
    pressure_Pa: float = 0.0
    temperature_K: float = 0.0
    bookkeeping_mass_kg: float = 0.0
    pvt_mass_kg: float = 0.0
    delta_v_remaining_m_s: float = 0.0


@dataclass
class LimitViolationEvent(UCIMessageBase):
    _message_type: ClassVar[str] = "LimitViolationEvent"
    parameter_name: str = ""
    value: float = 0.0
    limit_color: str = ""
    limit_value: float = 0.0
    app_id: str = ""


@dataclass
class SubsystemFaultReport(UCIMessageBase):
    _message_type: ClassVar[str] = "SubsystemFaultReport"
    subsystem: str = ""
    fault_description: str = ""
    severity: str = ""
    action_taken: str = ""


@dataclass
class VehicleModeReport(UCIMessageBase):
    _message_type: ClassVar[str] = "VehicleModeReport"
    current_mode: str = ""
    active_faults: List[str] = field(default_factory=list)
    fdir_log: List[str] = field(default_factory=list)


@dataclass
class OBCPStatusReport(UCIMessageBase):
    _message_type: ClassVar[str] = "OBCPStatusReport"
    procedure_id: str = ""
    state: str = ""
    current_step: int = 0
    elapsed_s: float = 0.0


@dataclass
class SequenceStatusReport(UCIMessageBase):
    _message_type: ClassVar[str] = "SequenceStatusReport"
    sequence_id: str = ""
    state: str = ""
    current_step: int = 0
    total_steps: int = 0


@dataclass
class StorageStatusReport(UCIMessageBase):
    _message_type: ClassVar[str] = "StorageStatusReport"
    partitions: Dict[str, dict] = field(default_factory=dict)


@dataclass
class ScheduleStatusReport(UCIMessageBase):
    _message_type: ClassVar[str] = "ScheduleStatusReport"
    activities: List[dict] = field(default_factory=list)
    conflicts: List[dict] = field(default_factory=list)


@dataclass
class ResourceWarning(UCIMessageBase):
    _message_type: ClassVar[str] = "ResourceWarning"
    resource_type: str = ""
    current_value: float = 0.0
    predicted_value: float = 0.0
    threshold: float = 0.0


@dataclass
class FaultReport(UCIMessageBase):
    _message_type: ClassVar[str] = "FaultReport"
    fault_source: str = ""
    fault_code: str = ""
    severity: str = ""
    description: str = ""


@dataclass
class HeartbeatMessage(UCIMessageBase):
    _message_type: ClassVar[str] = "HeartbeatMessage"
    app_id_source: str = ""
    operational_state: str = ""


@dataclass
class PayloadPowerReport(UCIMessageBase):
    _message_type: ClassVar[str] = "PayloadPowerReport"
    payload_id: str = ""
    power_state: str = ""
    power_draw_W: float = 0.0


# ════════════════════════════════════════════════════════════════════════
# Registry: message_type string -> class (for generic deserialization)
# ════════════════════════════════════════════════════════════════════════

MESSAGE_REGISTRY: Dict[str, type] = {
    cls._message_type: cls
    for cls in [
        ImageryCapabilityCommand,
        SARCollectionCommand,
        SlewCommand,
        PointingModeCommand,
        PowerModeCommand,
        StatusRequest,
        TelemetryDumpRequest,
        ThrusterFireCommand,
        ManeuverCommand,
        CalibrationCommand,
        LoadSequenceCommand,
        AbortSequenceCommand,
        LoadTableCommand,
        OBCPUploadCommand,
        OBCPExecuteCommand,
        ImageryReport,
        SARImageReport,
        TargetDetectionReport,
        AttitudeStateReport,
        NavigationStatusReport,
        ManeuverStatusReport,
        SolarArrayReport,
        BatteryReport,
        PowerBusReport,
        PowerBudgetWarning,
        ThermalNodeReport,
        ThermalLimitEvent,
        HeaterStatusReport,
        LinkStatusReport,
        ContactScheduleReport,
        ThrusterReport,
        PropellantReport,
        LimitViolationEvent,
        SubsystemFaultReport,
        VehicleModeReport,
        OBCPStatusReport,
        SequenceStatusReport,
        StorageStatusReport,
        ScheduleStatusReport,
        ResourceWarning,
        FaultReport,
        HeartbeatMessage,
        PayloadPowerReport,
    ]
}


def parse_uci_message(xml_str: str) -> UCIMessageBase:
    """Parse a UCI XML string into the appropriate message dataclass.

    Uses the ``message_type`` header field to look up the correct class
    from :data:`MESSAGE_REGISTRY`.
    """
    raw = xml_str.encode("utf-8") if isinstance(xml_str, str) else xml_str
    root = etree.fromstring(raw)

    # Find message_type in header
    msg_type = None
    for child in root:
        tag = child.tag
        if "}" in tag:
            tag = tag.split("}", 1)[1]
        if tag == "Header":
            for hc in child:
                htag = hc.tag
                if "}" in htag:
                    htag = htag.split("}", 1)[1]
                if htag == "message_type":
                    msg_type = hc.text
                    break
            break

    if msg_type is None:
        raise ValueError("UCI XML has no message_type in Header")

    cls = MESSAGE_REGISTRY.get(msg_type)
    if cls is None:
        raise ValueError(f"Unknown UCI message type: {msg_type}")

    return cls.from_xml(xml_str)
