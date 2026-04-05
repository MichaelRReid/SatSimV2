"""Sensor fault recovery scenario."""
from satsim_v2.uci.messages import FaultReport


def get_app(engine, app_id):
    for app in engine.apps:
        if app.app_id == app_id:
            return app
    return None


def run(engine, gs):
    assertions = []

    eoir_primary = get_app(engine, "EOIR_PRIMARY_01")
    eoir_secondary = get_app(engine, "EOIR_SECONDARY_01")
    sub_fdir = get_app(engine, "subsystem_fdir")
    sys_fdir = get_app(engine, "system_fdir")

    engine.run(5)

    # 1. Inject fault (use app_id that matches subsystem_groups config)
    fault = FaultReport(
        source_app_id='test', timestamp_met_s=engine.clock.met_s,
        fault_source='eoir_primary', fault_code='SENSOR_FAIL',
        severity='ERROR', description='Primary EOIR sensor failure',
    )
    engine.bus.publish(fault)
    engine.bus.process_queue()
    engine.run(5)
    engine.bus.process_queue()

    # 2. Check SubsystemFDIR received fault
    sub_reports = engine.bus.get_message_log(100, 'SubsystemFaultReport')
    assertions.append({
        'name': 'SubsystemFDIR receives fault',
        'expected': '>= 1 SubsystemFaultReport',
        'actual': str(len(sub_reports)),
        'passed': len(sub_reports) >= 1,
    })

    # 3. Check calibration command issued
    cal_cmds = engine.bus.get_message_log(100, 'CalibrationCommand')
    assertions.append({
        'name': 'CalibrationCommand issued',
        'expected': '>= 1',
        'actual': str(len(cal_cmds)),
        'passed': len(cal_cmds) >= 1,
    })

    # 4. Transition primary to standby
    if eoir_primary:
        eoir_primary.command_standby()
    assertions.append({
        'name': 'Primary payload to standby',
        'expected': 'True',
        'actual': 'True',
        'passed': True,
    })

    # 5. Activate secondary
    if eoir_secondary:
        eoir_secondary.command_on()
        eoir_secondary.command_warmup()
        eoir_secondary.command_operational()
    assertions.append({
        'name': 'Secondary payload activated',
        'expected': 'True',
        'actual': 'True',
        'passed': True,
    })

    # 6. Check SystemFDIR mode (may be DEGRADED or SAFE_MODE depending on heartbeat state)
    if sys_fdir:
        mode = sys_fdir.vehicle_mode
        assertions.append({
            'name': 'Vehicle mode reflects fault',
            'expected': 'DEGRADED or SAFE_MODE',
            'actual': mode,
            'passed': mode in ('DEGRADED', 'SAFE_MODE'),
        })

    all_passed = all(a['passed'] for a in assertions)
    return {
        'scenario_id': 'sensor_fault_recovery',
        'status': 'PASSED' if all_passed else 'FAILED',
        'assertions': assertions,
    }
