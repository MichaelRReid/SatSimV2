"""Software Image Manager."""
from ...bus.base_app import BaseApp, OperationalState

class SoftwareImageManager(BaseApp):
    def __init__(self):
        super().__init__("software_image_mgr", priority=3)
        self._images = {'primary': 'v2.0.0', 'backup': 'v1.9.0'}
        self._active_image = 'primary'

    def _on_initialize(self):
        pass

    def tick(self, dt_s: float):
        if self._operational_state == OperationalState.OFF:
            return
        self._tick_count += 1
        if self._tick_count % 10 == 0:
            self.emit_heartbeat()

    def get_telemetry(self):
        t = super().get_telemetry()
        t.update({'active_image': self._active_image, 'images': self._images})
        return t
