# UCI Message Specification

## Overview

The Unified Command Interface (UCI) v6 defines all inter-subsystem messages in SatSim_V2. Every message is a Python dataclass that serializes to/from XML and is validated against `schemas/uci_v6.xsd`.

**Namespace**: `urn:satsim:uci:v6`

---

## XML Structure

Every UCI message has the same two-part structure:

```xml
<?xml version='1.0' encoding='UTF-8'?>
<UCIMessage xmlns="urn:satsim:uci:v6">
  <Header>
    <message_id>UUID-v4</message_id>
    <source_app_id>string</source_app_id>
    <timestamp_met_s>float</timestamp_met_s>
    <message_type>string</message_type>
  </Header>
  <Body>
    <!-- message-specific fields as child elements -->
  </Body>
</UCIMessage>
```

The `Body` element uses `xs:any` with `processContents="lax"`, allowing flexible payload schemas.

---

## XSD Validation

Validation is performed on every `to_xml()` and `from_xml()` call. Failures are logged as warnings and do not halt the simulation:

```python
from satsim_v2.uci.schema_loader import validate_xml, get_validation_errors
valid = validate_xml(xml_str)          # bool
errors = get_validation_errors(xml_str)  # list[str]
```

---

## Base Class

All messages inherit from `UCIMessageBase`:

```python
@dataclass
class UCIMessageBase:
    source_app_id: str = ""
    timestamp_met_s: float = 0.0
    message_id: str = field(default_factory=lambda: str(uuid.uuid4()))
```

Round-trip example:
```python
msg = BatteryReport(source_app_id="battery_mgr", soc=0.85, voltage_V=29.4)
xml = msg.to_xml()
restored = BatteryReport.from_xml(xml)
```

---

## Message Types (42 total)

### Command Messages (15)

| Message Type | Key Fields | Published By |
|-------------|-----------|-------------|
| `ImageryCapabilityCommand` | `target_lat_deg`, `target_lon_deg`, `mode`, `resolution_m`, `duration_s`, `priority` | Ground / CLI |
| `SARCollectionCommand` | `target_lat_deg`, `target_lon_deg`, `duration_s`, `priority` | Ground / CLI |
| `SlewCommand` | `target_quaternion: List[float]` | Ground / GNC |
| `PointingModeCommand` | `mode: str` | SystemFDIR, Guidance |
| `PowerModeCommand` | `target_app_id`, `power_state` | FDIR, CLI |
| `StatusRequest` | `target_app_id` | Ground |
| `TelemetryDumpRequest` | (none) | Ground |
| `ThrusterFireCommand` | `thruster_id`, `duration_ms` | OrbitControl |
| `ManeuverCommand` | `delta_v_m_s: List[float]`, `burn_start_met_s`, `burn_duration_s` | Ground |
| `CalibrationCommand` | `sensor_id`, `calibration_type` | SubsystemFDIR |
| `LoadSequenceCommand` | `sequence_id`, `commands: List[dict]` | Ground |
| `AbortSequenceCommand` | `sequence_id` | Ground / FDIR |
| `LoadTableCommand` | `table_id`, `table_data: Dict` | Ground |
| `OBCPUploadCommand` | `procedure_id`, `obcp_yaml: str` | Ground |
| `OBCPExecuteCommand` | `procedure_id` | Ground / Scheduler |

### Report Messages (27)

| Message Type | Key Fields | Published By |
|-------------|-----------|-------------|
| `ImageryReport` | `collection_id`, `status`, `niirs_rating`, `cloud_cover_pct`, `gsd_m`, `data_size_MB` | EOIRPayload |
| `SARImageReport` | `collection_id`, `mode`, `swath_width_km`, `range_res_m`, `azimuth_res_m`, `data_size_MB`, `polarization` | SARPayload |
| `TargetDetectionReport` | `image_id`, `targets_detected`, `detection_probability`, `false_alarm_rate` | ATRProcessor |
| `AttitudeStateReport` | `quaternion: List[float]`, `angular_rate_rad_s`, `pointing_error_deg`, `mode`, `sensor_status` | AttitudeDetermination |
| `NavigationStatusReport` | `position_eci_m`, `velocity_eci_m_s`, `lat_deg`, `lon_deg`, `alt_m`, `eclipse_status` | OrbitDetermination |
| `ManeuverStatusReport` | `maneuver_id`, `status`, `delta_v_achieved_m_s`, `propellant_used_kg` | OrbitControl |
| `SolarArrayReport` | `power_W_per_wing`, `total_power_W`, `efficiency`, `degradation_factor`, `eclipse_state` | SolarArrayManager |
| `BatteryReport` | `soc`, `voltage_V`, `current_A`, `temperature_K`, `capacity_remaining_Ah`, `state` | BatteryManager |
| `PowerBusReport` | `bus_voltage_V`, `total_load_W`, `generation_W`, `net_balance_W`, `shed_loads` | PowerDistribution |
| `PowerBudgetWarning` | `predicted_deficit_Wh`, `time_to_deficit_s`, `recommendation` | PowerBudgetManager |
| `ThermalNodeReport` | `node_temperatures: Dict[str, float]` | ThermalModel |
| `ThermalLimitEvent` | `node_id`, `temperature_K`, `limit_type`, `limit_value_K` | TemperatureMonitor |
| `HeaterStatusReport` | `heater_states: Dict[str, str]`, `total_heater_power_W` | HeaterControl |
| `LinkStatusReport` | `link_id`, `state`, `data_rate_bps`, `contact_duration_s`, `bytes_downlinked` | TransceiverControl |
| `ContactScheduleReport` | `contacts: List[dict]` | ContactScheduler |
| `ThrusterReport` | `thruster_id`, `state`, `impulse_Ns`, `prop_consumed_kg` | ThrusterControl |
| `PropellantReport` | `mass_remaining_kg`, `pressure_Pa`, `temperature_K`, `delta_v_remaining_m_s` | PropellantManager |
| `LimitViolationEvent` | `parameter_name`, `value`, `limit_color`, `limit_value`, `app_id` | TelemetryLimitMonitor |
| `SubsystemFaultReport` | `subsystem`, `fault_description`, `severity`, `action_taken` | SubsystemFDIR |
| `VehicleModeReport` | `current_mode`, `active_faults: List[str]`, `fdir_log: List[str]` | SystemFDIR |
| `OBCPStatusReport` | `procedure_id`, `state`, `current_step`, `elapsed_s` | OBCPExecutor |
| `SequenceStatusReport` | `sequence_id`, `state`, `current_step`, `total_steps` | StoredCommandSequencer |
| `StorageStatusReport` | `partitions: Dict[str, dict]` | DataStorage |
| `ScheduleStatusReport` | `activities: List[dict]`, `conflicts: List[dict]` | OnboardScheduler |
| `ResourceWarning` | `resource_type`, `current_value`, `predicted_value`, `threshold` | ResourceModel |
| `FaultReport` | `fault_source`, `fault_code`, `severity`, `description` | Any app |
| `HeartbeatMessage` | `app_id_source`, `operational_state` | Every app (every 10 ticks) |
| `PayloadPowerReport` | `payload_id`, `power_state`, `power_draw_W` | Payloads |

---

## Message Registry

```python
from satsim_v2.uci.messages import MESSAGE_REGISTRY, parse_uci_message

# Deserialize from XML string (type-dispatched)
msg = parse_uci_message(xml_str)

# All registered types
print(list(MESSAGE_REGISTRY.keys()))
```

---

## Subscribing to Messages on the Bus

```python
def handle_battery(msg):
    print(f"SOC={msg.soc:.3f}")

engine.bus.subscribe("BatteryReport", handle_battery, app_id="my_monitor")
```
