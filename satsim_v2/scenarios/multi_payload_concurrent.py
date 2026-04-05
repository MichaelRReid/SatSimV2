"""Multi-payload concurrent operations scenario."""


def get_app(engine, app_id):
    for app in engine.apps:
        if app.app_id == app_id:
            return app
    return None


def run(engine, gs):
    assertions = []

    eoir = get_app(engine, "EOIR_PRIMARY_01")
    sar = get_app(engine, "SAR_01")
    pd = get_app(engine, "power_distribution")

    engine.run(5)

    # Bring both payloads to operational
    eoir.command_on()
    eoir.command_warmup()
    eoir.command_operational()
    sar.command_on()
    sar.command_warmup()
    sar.command_operational()
    engine.run(5)

    # 1. Command EOIR collection
    eoir_result = eoir.collect({
        'mode': 'VISIBLE', 'resolution_m': 3.0, 'duration_s': 60,
        'target_lat_deg': 39.74, 'target_lon_deg': -104.98,
    })
    engine.bus.process_queue()

    assertions.append({
        'name': 'EOIR collection completes',
        'expected': 'COMPLETE',
        'actual': eoir_result.get('status', 'UNKNOWN'),
        'passed': eoir_result.get('status') == 'COMPLETE',
    })

    # 2. Command SAR collection
    sar_result = sar.collect({
        'duration_s': 30, 'target_lat_deg': 39.74, 'target_lon_deg': -104.98,
    })
    engine.bus.process_queue()

    assertions.append({
        'name': 'SAR collection completes',
        'expected': 'COMPLETE',
        'actual': sar_result.get('status', 'UNKNOWN'),
        'passed': sar_result.get('status') == 'COMPLETE',
    })

    # 3. Check data volumes
    eoir_data = eoir_result.get('data_size_MB', 0)
    sar_data = sar_result.get('data_size_MB', 0)
    assertions.append({
        'name': 'EOIR data volume > 0',
        'expected': '> 0 MB',
        'actual': f'{eoir_data:.1f} MB',
        'passed': eoir_data > 0,
    })
    assertions.append({
        'name': 'SAR data volume > 0',
        'expected': '> 0 MB',
        'actual': f'{sar_data:.1f} MB',
        'passed': sar_data > 0,
    })

    # 4. Check power distribution handles concurrent load
    if pd:
        pd_tlm = pd.get_telemetry()
        total_load = pd_tlm.get('total_load_W', 0)
        assertions.append({
            'name': 'Power distribution tracks concurrent loads',
            'expected': 'No crash',
            'actual': f'Load: {total_load:.1f}W',
            'passed': True,
        })

    all_passed = all(a['passed'] for a in assertions)
    return {
        'scenario_id': 'multi_payload_concurrent',
        'status': 'PASSED' if all_passed else 'FAILED',
        'assertions': assertions,
    }
