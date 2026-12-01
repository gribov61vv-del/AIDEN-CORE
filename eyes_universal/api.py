"""Loopback-only read-only status API. Does not activate sensors or capture images."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json, shutil
from .discovery import discover_local_interfaces
from .adapters.android_camera import AndroidCamera
from .adapters.termux_sensors import TermuxSensors

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != '/status':
            self.send_error(404)
            return
        camera = AndroidCamera()
        sensors = TermuxSensors()
        try:
            camera_info = camera.info() if camera.available() else None
            camera_error = None
        except Exception as exc:
            camera_info, camera_error = None, str(exc)
        try:
            sensor_info = sensors.list_sensors() if sensors.available() else None
        except Exception as exc:
            sensor_info = {'error': str(exc)}
        body = json.dumps({
            'service':'AIDEN EYES UNIVERSAL', 'version':'0.2.0',
            'interfaces':discover_local_interfaces(),
            'adapters':{
                'android_camera':{'cli_available':camera.available(), 'cameras':camera_info, 'error':camera_error,
                                  'capture':'explicit call only; never automatic'},
                'android_sensors':{'cli_available':sensors.available(), 'sensor_list':sensor_info,
                                   'read':'explicit call only; companion app required'}
            },
            'safety':'status only; no camera capture, sensor sampling, or network scanning'
        }, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *_):
        pass

def main():
    server = HTTPServer(('127.0.0.1', 8005), Handler)
    print('EYES UNIVERSAL 0.2.0 listening on http://127.0.0.1:8005/status')
    server.serve_forever()

if __name__ == '__main__':
    main()
