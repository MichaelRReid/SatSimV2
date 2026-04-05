"""Ground C2 Station - external ground system interface."""

from ..uci.messages import (
    ImageryCapabilityCommand, SARCollectionCommand, ManeuverCommand,
    PowerModeCommand, StatusRequest, TelemetryDumpRequest,
    OBCPUploadCommand, OBCPExecuteCommand, PointingModeCommand,
)


class GroundC2Station:
    """Ground station interface. NOT a bus-registered service."""

    def __init__(self, engine=None):
        self._engine = engine
        self._command_log = []
        self._received_reports = []
        self._bus = None
        self._command_ingest = None

    def set_bus(self, bus):
        self._bus = bus

    def set_command_ingest(self, ci):
        self._command_ingest = ci

    def _send(self, msg):
        self._command_log.append(msg)
        if self._command_ingest:
            self._command_ingest.ingest_command(msg)
        elif self._bus:
            self._bus.publish(msg)

    def send_imagery_command(self, lat, lon, mode='VISIBLE', res=3.0, dur=60,
                             priority='ROUTINE'):
        cmd = ImageryCapabilityCommand(
            source_app_id='ground', timestamp_met_s=0,
            target_lat_deg=lat, target_lon_deg=lon, mode=mode,
            resolution_m=res, duration_s=dur, priority=priority,
        )
        self._send(cmd)
        return cmd

    def send_sar_command(self, lat, lon, dur=30, priority='ROUTINE'):
        cmd = SARCollectionCommand(
            source_app_id='ground', timestamp_met_s=0,
            target_lat_deg=lat, target_lon_deg=lon,
            duration_s=dur, priority=priority,
        )
        self._send(cmd)
        return cmd

    def send_maneuver_command(self, delta_v, burn_start_met_s=0, burn_duration_s=60):
        cmd = ManeuverCommand(
            source_app_id='ground', timestamp_met_s=0,
            delta_v_m_s=delta_v, burn_start_met_s=burn_start_met_s,
            burn_duration_s=burn_duration_s,
        )
        self._send(cmd)
        return cmd

    def send_power_command(self, target_app_id, power_state):
        cmd = PowerModeCommand(
            source_app_id='ground', timestamp_met_s=0,
            target_app_id=target_app_id, power_state=power_state,
        )
        self._send(cmd)
        return cmd

    def send_pointing_command(self, mode):
        cmd = PointingModeCommand(
            source_app_id='ground', timestamp_met_s=0, mode=mode,
        )
        self._send(cmd)
        return cmd

    def send_obcp(self, procedure_id, obcp_yaml):
        cmd = OBCPUploadCommand(
            source_app_id='ground', timestamp_met_s=0,
            procedure_id=procedure_id, obcp_yaml=obcp_yaml,
        )
        self._send(cmd)
        exec_cmd = OBCPExecuteCommand(
            source_app_id='ground', timestamp_met_s=0,
            procedure_id=procedure_id,
        )
        self._send(exec_cmd)

    def request_telemetry_dump(self):
        cmd = TelemetryDumpRequest(source_app_id='ground', timestamp_met_s=0)
        self._send(cmd)

    def request_status(self, target_app_id):
        cmd = StatusRequest(
            source_app_id='ground', timestamp_met_s=0,
            target_app_id=target_app_id,
        )
        self._send(cmd)

    def receive_report(self, report):
        self._received_reports.append(report)

    def get_received_reports(self) -> list:
        return self._received_reports.copy()

    def get_mission_log(self) -> list:
        return self._command_log.copy()

    def send_mission_plan(self, plan_name, steps):
        for step in steps:
            self._send(step)
