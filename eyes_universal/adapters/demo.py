from ..base import SensorAdapter
from ..models import Observation

class DemoSensor(SensorAdapter):
    sensor_id = 'demo.manual'
    modality = 'manual'

    def available(self):
        return True

    def observe(self, value, unit=None, note=None):
        return Observation(sensor_id=self.sensor_id, modality=self.modality,
                           value=value, unit=unit, source='manual_input',
                           confidence=1.0, metadata={'note': note} if note else {})
