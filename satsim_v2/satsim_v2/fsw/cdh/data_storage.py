"""Data Storage - in-memory file system simulation."""

from collections import OrderedDict
from ...bus.base_app import BaseApp, OperationalState
from ...uci.messages import StorageStatusReport


class DataStorage(BaseApp):
    def __init__(self):
        super().__init__("data_storage", priority=0)
        self._partitions = {
            'science_data': {'files': OrderedDict(), 'max_bytes': 4 * 1024**3, 'used_bytes': 0, 'write_count': 0},
            'engineering_data': {'files': OrderedDict(), 'max_bytes': 1 * 1024**3, 'used_bytes': 0, 'write_count': 0},
            'fsw_images': {'files': OrderedDict(), 'max_bytes': 512 * 1024**2, 'used_bytes': 0, 'write_count': 0},
        }

    def _on_initialize(self):
        pass

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def _get_partition(self, path: str) -> str:
        for pname in self._partitions:
            if path.startswith(f"/{pname}/") or path.startswith(f"{pname}/"):
                return pname
        return 'science_data'

    def create_file(self, path: str, data: bytes = b'') -> bool:
        part_name = self._get_partition(path)
        part = self._partitions[part_name]
        size = len(data)
        while part['used_bytes'] + size > part['max_bytes'] and part['files']:
            oldest_path, oldest_data = next(iter(part['files'].items()))
            part['used_bytes'] -= len(oldest_data)
            del part['files'][oldest_path]
        part['files'][path] = data
        part['used_bytes'] += size
        part['write_count'] += 1
        return True

    def write_file(self, path: str, data: bytes) -> bool:
        return self.create_file(path, data)

    def read_file(self, path: str) -> bytes:
        part_name = self._get_partition(path)
        return self._partitions[part_name]['files'].get(path, b'')

    def delete_file(self, path: str) -> bool:
        part_name = self._get_partition(path)
        part = self._partitions[part_name]
        if path in part['files']:
            part['used_bytes'] -= len(part['files'][path])
            del part['files'][path]
            return True
        return False

    def get_storage_status(self) -> dict:
        return {pname: {'used_bytes': p['used_bytes'], 'max_bytes': p['max_bytes'],
                        'file_count': len(p['files']), 'write_count': p['write_count']}
                for pname, p in self._partitions.items()}

    def get_telemetry(self):
        t = super().get_telemetry()
        t['storage'] = self.get_storage_status()
        return t
