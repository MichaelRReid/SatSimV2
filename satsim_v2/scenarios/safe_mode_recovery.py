"""Safe mode recovery scenario."""
from satsim_v2.uci.messages import FaultReport


def get_app(engine, app_id):
    for app in engine.apps:
        if app.app_id == app_id:
            return app
    return None


def run(engine, gs):
    assertions = []

    sys_fdir = get_app(engine, "system_fdir")
    ac = get_app(engine, "attitude_control")
    obcp = get_app(engine, "obcp_executor")

    engine.run(5)

    # 1. Inject critical fault to trigger safe mode
    fault = FaultReport(
        source_app_id='test', timestamp_met_s=engine.clock.met_s,
        fault_source='attitude_determination', fault_code='SENSOR_FAIL',
        severity='CRITICAL', description='Critical GNC failure',
    )
    engine.bus.publish(fault)
    engine.bus.process_queue()
    engine.run(5)
    engine.bus.process_queue()

    # 2. Check vehicle in SAFE_MODE
    if sys_fdir:
        mode = sys_fdir.vehicle_mode
        assertions.append({
            'name': 'Vehicle transitions to SAFE_MODE',
            'expected': 'SAFE_MODE',
            'actual': mode,
            'passed': mode == 'SAFE_MODE',
        })

    # 3. Check SUN_POINT commanded
    pointing_cmds = engine.bus.get_message_log(100, 'PointingModeCommand')
    sun_point = any(getattr(m, 'mode', '') == 'SUN_POINT' for m in pointing_cmds)
    assertions.append({
        'name': 'SUN_POINT attitude commanded',
        'expected': 'True',
        'actual': str(sun_point),
        'passed': sun_point,
    })

    # 4. Check S-band beacon (comms stays active)
    transceiver = get_app(engine, "transceiver")
    assertions.append({
        'name': 'Comms subsystem available',
        'expected': 'True',
        'actual': str(transceiver is not None),
        'passed': transceiver is not None,
    })

    # 5. Upload and execute recovery OBCP
    if obcp:
        recovery_steps = [
            {'type': 'command', 'action': 'clear_faults'},
            {'type': 'command', 'action': 'restore_nominal'},
        ]
        obcp.upload_procedure('recover_safe_mode', recovery_steps)
        obcp.execute_procedure('recover_safe_mode')
        engine.run(10)
        engine.bus.process_queue()

        obcp_reports = engine.bus.get_message_log(100, 'OBCPStatusReport')
        obcp_complete = any(getattr(m, 'state', '') == 'COMPLETE' for m in obcp_reports)
        assertions.append({
            'name': 'Recovery OBCP completes',
            'expected': 'COMPLETE',
            'actual': str(obcp_complete),
            'passed': obcp_complete,
        })

    # 6. Transition back to nominal
    if sys_fdir:
        sys_fdir.transition_to_nominal()
        mode = sys_fdir.vehicle_mode
        assertions.append({
            'name': 'Vehicle returns to NOMINAL',
            'expected': 'NOMINAL',
            'actual': mode,
            'passed': mode == 'NOMINAL',
        })

    all_passed = all(a['passed'] for a in assertions)
    return {
        'scenario_id': 'safe_mode_recovery',
        'status': 'PASSED' if all_passed else 'FAILED',
        'assertions': assertions,
    }
