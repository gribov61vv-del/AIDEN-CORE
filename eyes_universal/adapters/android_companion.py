"""Native Android SensorManager bridge exposed by AIDEN Sensor Companion."""
import json
from urllib.request import urlopen
from urllib.error import URLError
from ..base import SensorAdapter
from ..models import Observation

class AndroidCompanionSensors(SensorAdapter):
    sensor_id = "android.companion.sensors"
    modality = "inertial_environmental"
    endpoint = "http://127.0.0.1:8765/sensors"

    def read_snapshot(self):
        with urlopen(self.endpoint, timeout=2.0) as response:
            if response.status != 200:
                raise RuntimeError("sensor companion returned HTTP " + str(response.status))
            return json.loads(response.read().decode("utf-8"))

    def available(self):
        try:
            data = self.read_snapshot()
            return bool(data.get("running"))
        except (OSError, URLError, ValueError, RuntimeError):
            return False

    def observe(self, **kwargs):
        data = self.read_snapshot()
        if not data.get("running"):
            raise RuntimeError("AIDEN Sensor Companion HTTP bridge is not running")
        return Observation(
            sensor_id=self.sensor_id,
            modality=self.modality,
            value=data,
            source="native_android_sensor_manager",
            confidence=1.0,
            metadata={
                "sampling": bool(data.get("sampling")),
                "available_sensor_count": len(data.get("available_sensors", [])),
                "reading_count": len(data.get("readings", [])),
                "companion_version": data.get("version")
            }
        )
