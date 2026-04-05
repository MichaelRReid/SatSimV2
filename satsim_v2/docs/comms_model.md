# Communications Model

## Architecture

The comms subsystem comprises four FSW apps:

```
ContactScheduler ──▶ ContactScheduleReport
       │
       ▼
TransceiverControl ──▶ LinkStatusReport
       │
       ▼
LinkProtocol (CFDP framing)
       │
       ▼
Antenna (pointing model)
```

---

## RF Links

Two downlink bands and one uplink band, configured in `config/comms.yaml`:

| Link ID | Band | Frequency | EIRP / G/T | Data Rate | Role |
|---------|------|-----------|-----------|-----------|------|
| `sband_downlink` | S | 2.2 GHz | 12 dBW EIRP | 1 Mbps | TT&C, HK telemetry |
| `xband_downlink` | X | 8.1 GHz | 24 dBW EIRP | 150 Mbps | Payload data downlink |
| `sband_uplink` | S | 2.05 GHz | −5 dB/K G/T | 64 kbps | Command uplink |

### Link Budget Parameters

The `TransceiverControl` app manages link state. During a contact window:
- Link state transitions: `IDLE` → `TX` (downlink) or `RX` (uplink)
- Bytes transferred per tick: `bytes = (data_rate_bps × dt_s) / 8`
- Cumulative totals tracked in `bytes_downlinked` and `bytes_uplinked`

---

## Ground Stations

| Station ID | Lat (°) | Lon (°) | Altitude (m) | Min Elevation (°) |
|------------|---------|---------|-------------|------------------|
| `GS_DENVER` | 39.74 | −104.98 | 1609 | 5.0 |
| `GS_FAIRBANKS` | 64.84 | −147.72 | 136 | 5.0 |

Contact windows are determined by elevation geometry computed in `ContactScheduler`.

---

## Contact Scheduling

**App**: `ContactScheduler` (`fsw/comms/contact_scheduler.py`)

Predicts ground station contact windows based on spacecraft position and ground station locations. Published in `ContactScheduleReport` as a list of contact dicts with `{station_id, entry_met_s, exit_met_s, max_elevation_deg}`.

The `TransceiverControl` app reads the schedule to set contact state: when a contact window is active, links transition from `IDLE` to `TX`.

---

## Link Protocol (CFDP)

**App**: `LinkProtocol` (`fsw/comms/link_protocol.py`)

Implements a simplified CCSDS File Delivery Protocol (CFDP) for reliable file transfer:
- Segmentation of payload data files into CFDP PDUs
- Acknowledgement and retransmit on detected loss
- End-of-file (EOF) and Finished PDU exchange

---

## Antenna

**App**: `Antenna` (`fsw/comms/antenna.py`)

Models antenna pointing. For S-band TT&C, an omni-directional pattern is assumed. For X-band payload downlink, a steerable high-gain antenna tracks the ground station through the contact window.

---

## Data Volume Estimation

During a typical 10-minute contact over Denver:

- S-band: 1 Mbps × 600 s = 75 MB TT&C
- X-band: 150 Mbps × 600 s = 11.25 GB payload data

---

## Telemetry Server and CCSDS Packetization

**App**: `TelemetryServer` (`fsw/cdh/telemetry_server.py`)

Aggregates telemetry from all registered sources and packetizes into CCSDS secondary header frames for downlink. The `flush_downlink()` method returns queued packets.

```python
# CLI
telemetry dump    # flush and count CCSDS packets in downlink queue
comms status      # show link states and bytes transferred
```

---

## Contact State Control

```python
# Manually set contact state (used in test scenarios)
transceiver = engine.apps['transceiver']
transceiver.set_contact_state(True)   # open link
transceiver.set_contact_state(False)  # close link
```

---

## Configuration Example

```yaml
# config/comms.yaml
links:
  - id: "sband_downlink"
    band: "S"
    frequency_GHz: 2.2
    eirp_dBW: 12.0
    data_rate_bps: 1.0e6
    duty_cycle_max: 1.0
  - id: "xband_downlink"
    band: "X"
    frequency_GHz: 8.1
    eirp_dBW: 24.0
    data_rate_bps: 150.0e6
    duty_cycle_max: 1.0

ground_stations:
  - id: "GS_DENVER"
    lat_deg: 39.74
    lon_deg: -104.98
    alt_m: 1609.0
    min_elevation_deg: 5.0
```
