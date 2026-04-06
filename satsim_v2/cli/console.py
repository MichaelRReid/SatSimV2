"""Interactive CLI console for SatSim_V2."""

import cmd
import os
import sys
import json

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box

# Ensure imports work
_base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _base not in sys.path:
    sys.path.insert(0, _base)

from satsim_v2.core.engine import SimulationEngine
from satsim_v2.core.clock import SimulationClock
from satsim_v2.bus.software_bus import SoftwareBus
from satsim_v2.fsw.cdh.command_ingest import CommandIngestApp
from satsim_v2.fsw.cdh.sequencer import StoredCommandSequencer
from satsim_v2.fsw.cdh.telemetry_server import TelemetryServer
from satsim_v2.fsw.cdh.data_storage import DataStorage
from satsim_v2.fsw.cdh.time_manager import TimeManager
from satsim_v2.fsw.gnc.attitude_determination import AttitudeDetermination
from satsim_v2.fsw.gnc.attitude_control import AttitudeControl
from satsim_v2.fsw.gnc.orbit_determination import OrbitDetermination
from satsim_v2.fsw.gnc.orbit_control import OrbitControl
from satsim_v2.fsw.gnc.guidance import Guidance
from satsim_v2.fsw.eps.solar_array import SolarArrayManager
from satsim_v2.fsw.eps.battery import BatteryManager
from satsim_v2.fsw.eps.power_distribution import PowerDistribution
from satsim_v2.fsw.eps.power_budget import PowerBudgetManager
from satsim_v2.fsw.thermal.thermal_model import ThermalModel
from satsim_v2.fsw.thermal.heater_control import HeaterControl
from satsim_v2.fsw.thermal.temperature_monitor import TemperatureMonitor
from satsim_v2.fsw.comms.transceiver import TransceiverControl
from satsim_v2.fsw.comms.link_protocol import LinkProtocol
from satsim_v2.fsw.comms.antenna import Antenna
from satsim_v2.fsw.comms.contact_scheduler import ContactScheduler
from satsim_v2.fsw.propulsion.thruster_control import ThrusterControl
from satsim_v2.fsw.propulsion.propellant_manager import PropellantManager
from satsim_v2.fsw.fdir.system_fdir import SystemFDIR
from satsim_v2.fsw.fdir.subsystem_fdir import SubsystemFDIR
from satsim_v2.fsw.fdir.component_fdir import ComponentFDIR
from satsim_v2.fsw.fdir.limit_monitor import TelemetryLimitMonitor
from satsim_v2.fsw.autonomy.obcp_executor import OBCPExecutor
from satsim_v2.fsw.autonomy.onboard_scheduler import OnboardScheduler
from satsim_v2.payload.eoir_payload import EOIRPayload
from satsim_v2.payload.sar_payload import SARPayload
from satsim_v2.payload.atr_processor import ATRProcessor
from satsim_v2.mms.ground_station import GroundC2Station

console = Console()


def find_config_dir():
    """Find the config directory."""
    candidates = [
        os.path.join(_base, 'config'),
        os.path.join(os.path.dirname(_base), 'config'),
        os.path.join(os.getcwd(), 'config'),
        os.path.join(os.getcwd(), 'satsim_v2', 'config'),
    ]
    for c in candidates:
        if os.path.isdir(c):
            return c
    return candidates[0]


def create_simulation(orbit_override=None):
    """Create and initialize a full simulation with all FSW apps."""
    config_dir = find_config_dir()

    # Reset singleton
    SoftwareBus.reset_singleton()

    engine = SimulationEngine(config_dir)

    # --- Handle Active Orbit Override and Format ---
    if hasattr(engine, 'config') and 'orbit' in engine.config:
        orb_cfg = engine.config['orbit']
        if 'orbits' in orb_cfg:
            active = orbit_override if orbit_override else orb_cfg.get('active_orbit', 'default_leo')
            if active in orb_cfg['orbits']:
                orb_cfg['orbit'] = orb_cfg['orbits'][active]
                orb_cfg['active_orbit'] = active
            else:
                console.print(f"[yellow]Warning: Orbit '{active}' not found in configuration.[/yellow]")

    engine.initialize()

    # Create all apps
    apps = {
        'command_ingest': CommandIngestApp(),
        'sequencer': StoredCommandSequencer(),
        'telemetry_server': TelemetryServer(),
        'data_storage': DataStorage(),
        'time_manager': TimeManager(),
        'attitude_determination': AttitudeDetermination(),
        'attitude_control': AttitudeControl(),
        'orbit_determination': OrbitDetermination(),
        'orbit_control': OrbitControl(),
        'guidance': Guidance(),
        'solar_array_mgr': SolarArrayManager(),
        'battery_mgr': BatteryManager(),
        'power_distribution': PowerDistribution(),
        'power_budget': PowerBudgetManager(),
        'thermal_model': ThermalModel(),
        'heater_control': HeaterControl(),
        'temperature_monitor': TemperatureMonitor(),
        'transceiver': TransceiverControl(),
        'link_protocol': LinkProtocol(),
        'antenna': Antenna(),
        'contact_scheduler': ContactScheduler(),
        'thruster_control': ThrusterControl(),
        'propellant_manager': PropellantManager(),
        'system_fdir': SystemFDIR(),
        'subsystem_fdir': SubsystemFDIR(),
        'component_fdir': ComponentFDIR(),
        'limit_monitor': TelemetryLimitMonitor(),
        'obcp_executor': OBCPExecutor(),
        'onboard_scheduler': OnboardScheduler(),
        'eoir_primary': EOIRPayload("EOIR_PRIMARY_01"),
        'eoir_secondary': EOIRPayload("EOIR_SECONDARY_01"),
        'sar': SARPayload("SAR_01"),
        'atr_processor': ATRProcessor(),
    }

    # Register all apps
    for name, app in apps.items():
        engine.register_app(app)

    # Wire up cross-references that need direct refs
    apps['orbit_determination'].set_propagator(engine.orbit_propagator)
    apps['orbit_control'].set_propagator(engine.orbit_propagator)
    apps['power_distribution'].set_battery_manager(apps['battery_mgr'])
    apps['heater_control'].set_thermal_model(apps['thermal_model'])
    apps['temperature_monitor'].set_thermal_model(apps['thermal_model'])

    # Register telemetry sources
    tlm_server = apps['telemetry_server']
    for name, app in apps.items():
        tlm_server.register_telemetry_source(app)

    # Register apps for heartbeat monitoring
    sys_fdir = apps['system_fdir']
    for name, app in apps.items():
        if name != 'system_fdir':
            sys_fdir.register_monitored_app(app.app_id)

    # Ground station
    gs = GroundC2Station(engine)
    gs.set_bus(engine.bus)
    gs.set_command_ingest(apps['command_ingest'])

    return engine, apps, gs


class SatSimConsole(cmd.Cmd):
    intro = "SatSim_V2 Interactive Console. Type 'help' for commands."
    prompt = "satsim> "

    def __init__(self, orbit_override=None):
        super().__init__()
        console.print("[bold cyan]Initializing SatSim_V2...[/bold cyan]")
        self.orbit_override = orbit_override
        self.engine, self.apps, self.gs = create_simulation(orbit_override)
        # Run a few ticks to stabilize
        for _ in range(3):
            self.engine.tick()
        console.print("[bold green]Simulation ready.[/bold green]")

    def _state_color(self, state: str) -> str:
        colors = {'NOMINAL': 'green', 'DEGRADED': 'yellow', 'FAULT': 'red',
                  'SAFE_MODE': 'red', 'OFF': 'bright_black'}
        return colors.get(state, 'white')

    def do_status(self, arg):
        """Show status of all apps."""
        table = Table(title="System Status", box=box.ROUNDED)
        table.add_column("App ID", style="cyan")
        table.add_column("State", justify="center")
        table.add_column("Last HB (MET s)", justify="right")
        table.add_column("Key Info")
        for name, app in sorted(self.apps.items()):
            state = app.operational_state.value
            color = self._state_color(state)
            tlm = app.get_telemetry()
            info_parts = []
            for k in ['soc', 'total_power_W', 'vehicle_mode', 'pointing_error_deg',
                       'mass_remaining_kg', 'control_mode']:
                if k in tlm:
                    v = tlm[k]
                    if isinstance(v, float):
                        info_parts.append(f"{k}={v:.2f}")
                    else:
                        info_parts.append(f"{k}={v}")
            info = ", ".join(info_parts[:3]) if info_parts else ""
            table.add_row(name, f"[{color}]{state}[/{color}]",
                          f"{app.last_heartbeat_met_s:.1f}", info)
        console.print(table)

    def do_orbit(self, arg):
        """orbit info | orbit predict <hours>"""
        parts = arg.strip().split()
        if not parts or parts[0] == 'info':
            prop = self.engine.orbit_propagator
            state = prop.state_vector()
            elems = prop.get_keplerian_elements()
            lat, lon, alt = prop.get_lat_lon_alt()
            table = Table(title="Orbit Info", box=box.ROUNDED)
            table.add_column("Parameter", style="cyan")
            table.add_column("Value", justify="right")
            table.add_row("Position ECI (km)", f"[{state[0]/1e3:.1f}, {state[1]/1e3:.1f}, {state[2]/1e3:.1f}]")
            table.add_row("Velocity ECI (km/s)", f"[{state[3]/1e3:.3f}, {state[4]/1e3:.3f}, {state[5]/1e3:.3f}]")
            table.add_row("SMA (km)", f"{elems['semi_major_axis_km']:.2f}")
            table.add_row("Eccentricity", f"{elems['eccentricity']:.6f}")
            table.add_row("Inclination (deg)", f"{elems['inclination_deg']:.2f}")
            table.add_row("RAAN (deg)", f"{elems['raan_deg']:.2f}")
            table.add_row("Lat/Lon/Alt", f"{lat:.2f} deg, {lon:.2f} deg, {alt/1e3:.1f} km")
            table.add_row("Period (s)", f"{prop.period_s:.1f}")
            table.add_row("MET (s)", f"{self.engine.clock.met_s:.1f}")
            console.print(table)
        elif parts[0] == 'predict' and len(parts) > 1:
            console.print(f"[yellow]Orbit prediction for {parts[1]} hours (simplified)[/yellow]")

    def do_eps(self, arg):
        """eps status | eps budget"""
        parts = arg.strip().split()
        cmd_name = parts[0] if parts else 'status'
        if cmd_name == 'status':
            sa = self.apps['solar_array_mgr'].get_telemetry()
            bat = self.apps['battery_mgr'].get_telemetry()
            pd = self.apps['power_distribution'].get_telemetry()
            table = Table(title="EPS Status", box=box.ROUNDED)
            table.add_column("Parameter", style="cyan")
            table.add_column("Value", justify="right")
            table.add_row("Solar Array Power (W)", f"{sa.get('total_power_W', 0):.1f}")
            table.add_row("Eclipse", str(sa.get('eclipse_state', False)))
            table.add_row("Battery SOC", f"{bat.get('soc', 0):.3f}")
            table.add_row("Battery Voltage (V)", f"{bat.get('voltage_V', 0):.2f}")
            table.add_row("Battery State", bat.get('state', 'UNKNOWN'))
            table.add_row("Bus Voltage (V)", f"{pd.get('bus_voltage_V', 0):.1f}")
            table.add_row("Total Load (W)", f"{pd.get('total_load_W', 0):.1f}")
            table.add_row("Generation (W)", f"{pd.get('generation_W', 0):.1f}")
            table.add_row("Net Balance (W)", f"{pd.get('net_balance_W', 0):.1f}")
            table.add_row("Shed Loads", str(pd.get('shed_loads', [])))
            console.print(table)
        elif cmd_name == 'budget':
            pb = self.apps['power_budget'].get_telemetry()
            console.print(f"Predicted Generation: {pb.get('predicted_generation_Wh', 0):.1f} Wh")
            console.print(f"Predicted Consumption: {pb.get('predicted_consumption_Wh', 0):.1f} Wh")
            console.print(f"Energy Margin: {pb.get('energy_margin_Wh', 0):.1f} Wh")

    def do_thermal(self, arg):
        """Show thermal status."""
        tm = self.apps['thermal_model'].get_telemetry()
        hc = self.apps['heater_control'].get_telemetry()
        table = Table(title="Thermal Status", box=box.ROUNDED)
        table.add_column("Node", style="cyan")
        table.add_column("Temperature (K)", justify="right")
        table.add_column("Heater")
        temps = tm.get('node_temperatures', {})
        heaters = hc.get('heater_states', {})
        for nid, temp in temps.items():
            h_state = ""
            for hid, on in heaters.items():
                if nid in hid or hid.startswith(nid[:4]):
                    h_state = "[green]ON[/green]" if on else "[red]OFF[/red]"
            table.add_row(nid, f"{temp:.2f}", h_state)
        console.print(table)

    def do_gnc(self, arg):
        """gnc status | gnc slew <qw> <qx> <qy> <qz>"""
        parts = arg.strip().split()
        cmd_name = parts[0] if parts else 'status'
        if cmd_name == 'status':
            ad = self.apps['attitude_determination'].get_telemetry()
            ac = self.apps['attitude_control'].get_telemetry()
            table = Table(title="GNC Status", box=box.ROUNDED)
            table.add_column("Parameter", style="cyan")
            table.add_column("Value", justify="right")
            q = ad.get('quaternion', [0,0,0,0])
            table.add_row("Quaternion", f"[{q[0]:.4f}, {q[1]:.4f}, {q[2]:.4f}, {q[3]:.4f}]")
            table.add_row("Pointing Error (deg)", f"{ad.get('pointing_error_deg', 0):.4f}")
            table.add_row("Mode", ad.get('mode', 'UNKNOWN'))
            table.add_row("Control Mode", ac.get('control_mode', 'UNKNOWN'))
            ws = ac.get('wheel_speeds_rpm', [])
            table.add_row("Wheel Speeds (RPM)", str([f"{w:.1f}" for w in ws]))
            console.print(table)
        elif cmd_name == 'slew' and len(parts) >= 5:
            q = [float(parts[i]) for i in range(1, 5)]
            from satsim_v2.uci.messages import SlewCommand
            cmd = SlewCommand(source_app_id='cli', timestamp_met_s=0, target_quaternion=q)
            self.engine.bus.publish(cmd)
            console.print(f"[green]Slew commanded to {q}[/green]")

    def do_propulsion(self, arg):
        """Show propulsion status."""
        tc = self.apps['thruster_control'].get_telemetry()
        pm = self.apps['propellant_manager'].get_telemetry()
        table = Table(title="Propulsion Status", box=box.ROUNDED)
        table.add_column("Parameter", style="cyan")
        table.add_column("Value", justify="right")
        table.add_row("Propellant Mass (kg)", f"{pm.get('mass_remaining_kg', 0):.2f}")
        table.add_row("Pressure (kPa)", f"{pm.get('pressure_Pa', 0)/1e3:.1f}")
        for tid, th in tc.get('thrusters', {}).items():
            table.add_row(f"Thruster {tid}", f"{th.get('state', 'UNKNOWN')}")
        console.print(table)

    def do_comms(self, arg):
        """Show comms status."""
        tc = self.apps['transceiver'].get_telemetry()
        table = Table(title="Comms Status", box=box.ROUNDED)
        table.add_column("Parameter", style="cyan")
        table.add_column("Value", justify="right")
        table.add_row("In Contact", str(tc.get('in_contact', False)))
        table.add_row("Bytes Downlinked", str(tc.get('bytes_downlinked', 0)))
        for lid, state in tc.get('links', {}).items():
            table.add_row(f"Link {lid}", state)
        console.print(table)

    def do_payload(self, arg):
        """payload status <payload_id>"""
        pid = arg.strip() if arg.strip() else None
        payloads = {'EOIR_PRIMARY_01': 'eoir_primary', 'EOIR_SECONDARY_01': 'eoir_secondary', 'SAR_01': 'sar'}
        if pid and pid in payloads:
            app = self.apps[payloads[pid]]
            tlm = app.get_telemetry()
            console.print(Panel(json.dumps(tlm, indent=2, default=str), title=f"Payload {pid}"))
        else:
            for pid_name, key in payloads.items():
                tlm = self.apps[key].get_telemetry()
                console.print(f"  {pid_name}: {tlm.get('power_state', 'OFF')} | "
                              f"Power: {tlm.get('power_draw_W', 0):.1f}W | "
                              f"Data: {tlm.get('data_generated_bytes', 0)} bytes")

    def do_task(self, arg):
        """task eoir <lat> <lon> [options] | task sar <lat> <lon> [options]"""
        parts = arg.strip().split()
        if len(parts) < 3:
            console.print("[red]Usage: task eoir <lat> <lon> | task sar <lat> <lon>[/red]")
            return
        task_type = parts[0]
        lat = float(parts[1])
        lon = float(parts[2])
        # Parse optional arguments
        mode = 'VISIBLE'
        res = 3.0
        dur = 60
        i = 3
        while i < len(parts):
            if parts[i] == '--mode' and i+1 < len(parts):
                mode = parts[i+1]; i += 2
            elif parts[i] == '--res' and i+1 < len(parts):
                res = float(parts[i+1]); i += 2
            elif parts[i] == '--dur' and i+1 < len(parts):
                dur = float(parts[i+1]); i += 2
            else:
                i += 1

        if task_type == 'eoir':
            payload = self.apps['eoir_primary']
            if payload._power_state.value != 'OPERATIONAL':
                payload.command_on()
                payload.command_warmup()
                payload.command_operational()
            result = payload.collect({'mode': mode, 'resolution_m': res, 'duration_s': dur,
                                       'target_lat_deg': lat, 'target_lon_deg': lon})
            self.engine.bus.process_queue()
            console.print(Panel(json.dumps(result, indent=2, default=str), title="EOIR Collection Result"))
        elif task_type == 'sar':
            payload = self.apps['sar']
            if payload._power_state.value != 'OPERATIONAL':
                payload.command_on()
                payload.command_warmup()
                payload.command_operational()
            result = payload.collect({'duration_s': dur, 'target_lat_deg': lat, 'target_lon_deg': lon})
            self.engine.bus.process_queue()
            console.print(Panel(json.dumps(result, indent=2, default=str), title="SAR Collection Result"))

    def do_fdir(self, arg):
        """Show FDIR status."""
        sf = self.apps['system_fdir'].get_telemetry()
        console.print(f"Vehicle Mode: {sf.get('vehicle_mode', 'UNKNOWN')}")
        console.print(f"Active Faults: {sf.get('active_faults', 0)}")

    def do_service(self, arg):
        """service fault <app_id> <code> | service power <app_id> <state>"""
        parts = arg.strip().split()
        if len(parts) < 3:
            console.print("[red]Usage: service fault <app_id> <code> | service power <app_id> <state>[/red]")
            return
        if parts[0] == 'fault':
            from satsim_v2.uci.messages import FaultReport
            msg = FaultReport(source_app_id='cli', timestamp_met_s=self.engine.clock.met_s,
                              fault_source=parts[1], fault_code=parts[2],
                              severity='ERROR', description=f"Injected fault: {parts[2]}")
            self.engine.bus.publish(msg)
            self.engine.bus.process_queue()
            console.print(f"[yellow]Fault injected: {parts[1]} {parts[2]}[/yellow]")
        elif parts[0] == 'power':
            from satsim_v2.uci.messages import PowerModeCommand
            msg = PowerModeCommand(source_app_id='cli', timestamp_met_s=0,
                                   target_app_id=parts[1], power_state=parts[2])
            self.engine.bus.publish(msg)
            self.engine.bus.process_queue()
            console.print(f"[green]Power command sent: {parts[1]} -> {parts[2]}[/green]")

    def do_telemetry(self, arg):
        """telemetry dump"""
        packets = self.apps['telemetry_server'].flush_downlink()
        console.print(f"Flushed {len(packets)} CCSDS packets")

    def do_log(self, arg):
        """log messages [--last N] [--type <type>] | log mission"""
        parts = arg.strip().split()
        if not parts or parts[0] == 'messages':
            n = 20
            msg_type = None
            i = 1
            while i < len(parts):
                if parts[i] == '--last' and i+1 < len(parts):
                    n = int(parts[i+1]); i += 2
                elif parts[i] == '--type' and i+1 < len(parts):
                    msg_type = parts[i+1]; i += 2
                else:
                    i += 1
            msgs = self.engine.bus.get_message_log(n, msg_type)
            for m in msgs:
                console.print(f"  {type(m).__name__}: {getattr(m, 'source_app_id', '?')}")
        elif parts[0] == 'mission':
            for entry in self.gs.get_mission_log()[-20:]:
                console.print(f"  {type(entry).__name__}")

    def do_sim(self, arg):
        """sim speed <factor> | sim advance <seconds> | sim reset"""
        parts = arg.strip().split()
        if not parts:
            console.print(f"MET: {self.engine.clock.met_s:.1f}s | Speed: {self.engine.clock.time_acceleration_factor}x")
            return
        if parts[0] == 'speed' and len(parts) > 1:
            self.engine.clock.time_acceleration_factor = float(parts[1])
            console.print(f"[green]Time acceleration set to {parts[1]}x[/green]")
        elif parts[0] == 'advance' and len(parts) > 1:
            secs = float(parts[1])
            console.print(f"[yellow]Advancing {secs}s...[/yellow]")
            self.engine.run(secs)
            console.print(f"[green]Advanced to MET {self.engine.clock.met_s:.1f}s[/green]")
        elif parts[0] == 'reset':
            SoftwareBus.reset_singleton()
            self.engine, self.apps, self.gs = create_simulation(self.orbit_override)
            console.print("[green]Simulation reset.[/green]")

    def do_scenario(self, arg):
        """scenario list | scenario run <name>"""
        parts = arg.strip().split()
        if not parts or parts[0] == 'list':
            scenarios = ['nominal_ops', 'eclipse_power_stress', 'sensor_fault_recovery',
                         'orbit_raise_maneuver', 'multi_payload_concurrent', 'safe_mode_recovery']
            for s in scenarios:
                console.print(f"  {s}")
        elif parts[0] == 'run' and len(parts) > 1:
            name = parts[1]
            try:
                # Reset for clean scenario
                SoftwareBus.reset_singleton()
                self.engine, self.apps, self.gs = create_simulation(self.orbit_override)
                mod = __import__(f'scenarios.{name}', fromlist=['run'])
                result = mod.run(self.engine, self.gs)
                status = result.get('status', 'UNKNOWN')
                color = 'green' if status == 'PASSED' else 'red'
                console.print(f"\n[{color}]Scenario {name}: {status}[/{color}]")
                for assertion in result.get('assertions', []):
                    a_color = 'green' if assertion.get('passed') else 'red'
                    console.print(f"  [{a_color}]{'PASS' if assertion.get('passed') else 'FAIL'}[/{a_color}] "
                                  f"{assertion.get('name', '')}")
            except Exception as e:
                console.print(f"[red]Error running scenario: {e}[/red]")

    def do_config(self, arg):
        """config show <subsystem> | config reload"""
        parts = arg.strip().split()
        if not parts:
            return
        if parts[0] == 'show' and len(parts) > 1:
            cfg = self.engine.config.get(parts[1], {})
            console.print(Panel(json.dumps(cfg, indent=2, default=str), title=f"Config: {parts[1]}"))
        elif parts[0] == 'reload':
            config_dir = find_config_dir()
            self.engine.load_config(config_dir)
            console.print("[green]Config reloaded.[/green]")

    def do_plan(self, arg):
        """plan load <file> | plan status"""
        console.print("[yellow]Plan management available.[/yellow]")

    def do_help(self, arg):
        """Show all commands."""
        commands = [
            ("status", "Show all apps state"),
            ("orbit info", "ECI state, lat/lon/alt, period"),
            ("orbit predict <hours>", "Predict ground track"),
            ("eps status", "Power generation, load, SOC"),
            ("eps budget", "Predicted power balance"),
            ("thermal status", "Node temperatures, heaters"),
            ("gnc status", "Attitude, pointing error, wheels"),
            ("gnc slew <qw> <qx> <qy> <qz>", "Command slew"),
            ("propulsion status", "Propellant, thrusters"),
            ("comms status", "Links, contacts"),
            ("payload [payload_id]", "Payload status"),
            ("task eoir <lat> <lon> [--mode M] [--res R] [--dur D]", "EOIR collection"),
            ("task sar <lat> <lon> [--dur D]", "SAR collection"),
            ("fdir status", "Active faults, vehicle mode"),
            ("service fault <app> <code>", "Inject fault"),
            ("service power <app> <state>", "Power command"),
            ("telemetry dump", "Flush downlink queue"),
            ("log messages [--last N]", "Bus message log"),
            ("log mission", "Mission command log"),
            ("sim speed <factor>", "Set time acceleration"),
            ("sim advance <seconds>", "Advance simulation"),
            ("sim reset", "Reset to initial conditions"),
            ("scenario list", "List scenarios"),
            ("scenario run <name>", "Run scenario"),
            ("config show <subsystem>", "Show config"),
            ("config reload", "Reload YAML configs"),
            ("quit / exit", "Clean shutdown"),
        ]
        table = Table(title="SatSim_V2 Commands", box=box.ROUNDED)
        table.add_column("Command", style="cyan")
        table.add_column("Description")
        for cmd_str, desc in commands:
            table.add_row(cmd_str, desc)
        console.print(table)

    def do_quit(self, arg):
        """Exit."""
        console.print("[yellow]Shutting down...[/yellow]")
        return True

    def do_exit(self, arg):
        """Exit."""
        return self.do_quit(arg)

    def do_EOF(self, arg):
        console.print()
        return True

    def default(self, line):
        # Handle "orbit info", "eps status" etc as two-word commands
        parts = line.strip().split(None, 1)
        if len(parts) == 2:
            cmd_name = parts[0]
            method = getattr(self, f'do_{cmd_name}', None)
            if method:
                method(parts[1])
                return
        console.print(f"[red]Unknown command: {line}[/red]")

    def completedefault(self, text, line, begidx, endidx):
        commands = ['status', 'orbit', 'eps', 'thermal', 'gnc', 'propulsion', 'comms',
                    'payload', 'task', 'fdir', 'service', 'telemetry', 'log', 'sim',
                    'scenario', 'config', 'plan', 'help', 'quit', 'exit']
        return [c for c in commands if c.startswith(text)]


def main():
    """Entry point for CLI."""
    import sys
    args = sys.argv[1:]

    # Intercept and remove the --orbit argument if present
    orbit_override = None
    if '--orbit' in args:
        idx = args.index('--orbit')
        if idx + 1 < len(args):
            orbit_override = args[idx + 1]
            args.pop(idx + 1)
            args.pop(idx)

    if not args:
        # Interactive mode
        try:
            sim_console = SatSimConsole(orbit_override=orbit_override)
            sim_console.cmdloop()
        except KeyboardInterrupt:
            console.print("\n[yellow]Interrupted.[/yellow]")
    else:
        # Non-interactive mode
        SoftwareBus.reset_singleton()
        engine, apps, gs = create_simulation(orbit_override)
        for _ in range(3):
            engine.tick()

        if args[0] == 'status':
            result = {}
            for name, app in apps.items():
                result[name] = app.get_telemetry()
            if '--json' in args:
                print(json.dumps(result, indent=2, default=str))
            else:
                for name, tlm in result.items():
                    print(f"{name}: {tlm.get('operational_state', 'UNKNOWN')}")
        elif args[0] == 'task':
            # Parse task args
            lat = lon = 0.0
            mode = 'VISIBLE'
            res = 3.0
            dur = 60
            for i, a in enumerate(args):
                if a == '--lat' and i+1 < len(args): lat = float(args[i+1])
                if a == '--lon' and i+1 < len(args): lon = float(args[i+1])
                if a == '--mode' and i+1 < len(args): mode = args[i+1]
                if a == '--res' and i+1 < len(args): res = float(args[i+1])
                if a == '--dur' and i+1 < len(args): dur = float(args[i+1])
            payload = apps['eoir_primary']
            payload.command_on()
            payload.command_warmup()
            payload.command_operational()
            result = payload.collect({'mode': mode, 'resolution_m': res, 'duration_s': dur})
            engine.bus.process_queue()
            print(json.dumps(result, indent=2, default=str))
        elif args[0] == 'scenario' and '--run' in args:
            idx = args.index('--run')
            if idx+1 < len(args):
                name = args[idx+1]
                try:
                    mod = __import__(f'scenarios.{name}', fromlist=['run'])
                    result = mod.run(engine, gs)
                    print(json.dumps(result, indent=2, default=str))
                except Exception as e:
                    print(json.dumps({'error': str(e)}))
        elif args[0] == 'orbit':
            prop = engine.orbit_propagator
            elems = prop.get_keplerian_elements()
            lat, lon, alt = prop.get_lat_lon_alt()
            result = {'elements': elems, 'lat_deg': lat, 'lon_deg': lon, 'alt_m': alt,
                       'period_s': prop.period_s}
            if '--json' in args:
                print(json.dumps(result, indent=2, default=str))
            else:
                for k, v in result.items():
                    print(f"{k}: {v}")


if __name__ == '__main__':
    main()
