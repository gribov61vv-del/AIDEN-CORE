"""Loopback-only read-only status and sensor proxy API."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from .discovery import discover_local_interfaces
from .adapters.android_camera import AndroidCamera
from .adapters.termux_sensors import TermuxSensors
from .adapters.android_companion import AndroidCompanionSensors

class Handler(BaseHTTPRequestHandler):
    def _send(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        companion = AndroidCompanionSensors()
        if self.path == '/sensors':
            try:
                observation = companion.observe()
                self._send(observation.to_dict())
            except Exception as exc:
                self._send({'error':str(exc), 'companion':'not_connected'}, 503)
            return
        if self.path != '/status':
            self.send_error(404)
            return
        camera = AndroidCamera()
        termux_sensors = TermuxSensors()
        try:
            camera_info = camera.info() if camera.available() else None
            camera_error = None
        except Exception as exc:
            camera_info, camera_error = None, str(exc)
        try:
            sensor_info = termux_sensors.list_sensors() if termux_sensors.available() else None
        except Exception as exc:
            sensor_info = {'error': str(exc)}
        try:
            companion_info = companion.read_snapshot()
        except Exception as exc:
            companion_info = {'connected':False, 'error':str(exc)}
        else:
            companion_info['connected'] = bool(companion_info.get('running'))
        self._send({
            'service':'AIDEN EYES UNIVERSAL', 'version':'0.3.0',
            'interfaces':discover_local_interfaces(),
            'adapters':{
                'android_camera':{'cli_available':camera.available(), 'cameras':camera_info, 'error':camera_error,
                                  'capture':'explicit call only; never automatic'},
                'android_sensors_termux_api':{'cli_available':termux_sensors.available(), 'sensor_list':sensor_info},
                'android_sensors_companion':companion_info
            },
            'safety':'loopback-only; companion exposes Android sensor readings only while its app is active'
        })

    def log_message(self, *_):
        pass

def main():
    server = HTTPServer(('127.0.0.1', 8005), Handler)
    print('EYES UNIVERSAL 0.3.0 listening on http://127.0.0.1:8005/status')
    server.serve_forever()

if __name__ == '__main__':
    main()
