"""Nominal operations scenario."""


def get_app(engine, app_id):
    for app in engine.apps:
        if app.app_id == app_id:
            return app
    return None


def run(engine, gs):
    assertions = []

    # 1. Uplink imagery task
    eoir = get_app(engine, "EOIR_PRIMARY_01")
    atr = get_app(engine, "atr_processor")
    data_storage = get_app(engine, "data_storage")

    # Bring payload to operational
    eoir.command_on()
    eoir.command_warmup()
    eoir.command_operational()
    engine.run(5)

    # 2. Collect imagery
    result = eoir.collect({
        'target_lat_deg': 39.74, 'target_lon_deg': -104.98,
        'mode': 'VISIBLE', 'resolution_m': 3.0, 'duration_s': 60,
    })
    engine.bus.process_queue()
    engine.run(5)
    engine.bus.process_queue()

    assertions.append({
        'name': 'EOIR collection completes',
        'expected': 'COMPLETE',
        'actual': result.get('status', 'UNKNOWN'),
        'passed': result.get('status') == 'COMPLETE',
    })

    # 3. Check NIIRS
    niirs = result.get('niirs', 0)
    assertions.append({
        'name': 'NIIRS >= 4.0',
        'expected': '>= 4.0',
        'actual': f'{niirs:.2f}',
        'passed': niirs >= 4.0,
    })

    # 4. Check ATR detection
    atr_msgs = engine.bus.get_message_log(100, 'TargetDetectionReport')
    assertions.append({
        'name': 'ATR generates TargetDetectionReport',
        'expected': '>= 1',
        'actual': str(len(atr_msgs)),
        'passed': len(atr_msgs) >= 1,
    })

    # 5. Check data stored
    if data_storage:
        storage = data_storage.get_storage_status()
        has_data = any(p['file_count'] > 0 or p['write_count'] > 0 for p in storage.values())
    else:
        has_data = result.get('data_size_MB', 0) > 0
    assertions.append({
        'name': 'Data generated',
        'expected': 'True',
        'actual': str(has_data or result.get('data_size_MB', 0) > 0),
        'passed': has_data or result.get('data_size_MB', 0) > 0,
    })

    all_passed = all(a['passed'] for a in assertions)
    return {
        'scenario_id': 'nominal_ops',
        'status': 'PASSED' if all_passed else 'FAILED',
        'assertions': assertions,
    }
