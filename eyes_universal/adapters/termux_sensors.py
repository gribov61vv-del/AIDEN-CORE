"""Android sensor adapter using Termux:API, only on explicit observe()."""
import json, shutil, subprocess
from ..base import SensorAdapter
from ..models import Observation

class TermuxSensors(SensorAdapter):
    sensor_id = 'android.sensors'
    modality = 'inertial_environmental'

    def available(self):
        return bool(shutil.which('termux-sensor'))

    def list_sensors(self):
        if not self.available():
            raise RuntimeError('termux-sensor command not installed')
        p = subprocess.run(['termux-sensor','-l'], capture_output=True, text=True, timeout=15)
        if p.returncode:
            raise RuntimeError(p.stderr.strip() or p.stdout.strip() or 'sensor list failed')
        try:
            return json.loads(p.stdout)
        except json.JSONDecodeError:
            return {'raw':p.stdout.strip(), 'warning':'Termux:API companion may be missing or incompatible'}

    def observe(self, sensor_type=None, count=1, **kwargs):
        if not self.available():
            raise RuntimeError('termux-sensor command not installed')
        args=['termux-sensor','-n',str(max(1,min(int(count),10)))]
        if sensor_type:
            args += ['-s',str(sensor_type)]
        p=subprocess.run(args,capture_output=True,text=True,timeout=30)
        if p.returncode:
            raise RuntimeError(p.stderr.strip() or p.stdout.strip() or 'sensor read failed')
        try: data=json.loads(p.stdout)
        except json.JSONDecodeError: data={'raw':p.stdout.strip()}
        return Observation(sensor_id=self.sensor_id,modality=self.modality,value=data,
                           source='termux_api_explicit_read',confidence=1.0,
                           metadata={'sensor_type':sensor_type,'samples':count})
