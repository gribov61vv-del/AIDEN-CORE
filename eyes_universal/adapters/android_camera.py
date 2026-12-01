"""On-demand Android camera adapter via Termux:API.

No background capture. Call capture() explicitly after user authorization.
"""
import json, shutil, subprocess, tempfile
from pathlib import Path
from ..base import SensorAdapter
from ..models import Observation

class AndroidCamera(SensorAdapter):
    sensor_id = 'android.camera'
    modality = 'optical'

    def __init__(self, camera_id='0'):
        self.camera_id = str(camera_id)

    def available(self):
        return bool(shutil.which('termux-camera-photo') and shutil.which('termux-camera-info'))

    def info(self):
        if not self.available():
            raise RuntimeError('Termux:API camera commands unavailable')
        p = subprocess.run(['termux-camera-info'], capture_output=True, text=True, timeout=15)
        if p.returncode:
            raise RuntimeError(p.stderr.strip() or 'camera-info failed')
        return json.loads(p.stdout)

    def observe(self, output_path=None, **kwargs):
        if not self.available():
            raise RuntimeError('Termux:API camera commands unavailable')
        if output_path is None:
            fd, output_path = tempfile.mkstemp(prefix='aiden-eye-', suffix='.jpg')
            import os; os.close(fd); Path(output_path).unlink(missing_ok=True)
        p = subprocess.run(['termux-camera-photo', '-c', self.camera_id, str(output_path)],
                           capture_output=True, text=True, timeout=45)
        path = Path(output_path)
        if p.returncode or not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(p.stderr.strip() or 'camera capture failed; check Android permission')
        return Observation(sensor_id=self.sensor_id, modality=self.modality,
                           value={'image_path': str(path), 'bytes': path.stat().st_size},
                           source='android_camera_user_initiated', confidence=1.0,
                           metadata={'camera_id': self.camera_id, 'capture_mode':'single_shot'})
