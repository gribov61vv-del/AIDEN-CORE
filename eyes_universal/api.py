"""Loopback-only read-only status API; run manually after reviewing permissions."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from .discovery import discover_local_interfaces

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != '/status':
            self.send_error(404)
            return
        body = json.dumps({'service':'AIDEN EYES UNIVERSAL','version':'0.1.0',
                           'interfaces':discover_local_interfaces(),
                           'safety':'inventory only; no sensor activated'}, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *_):
        pass

def main():
    server = HTTPServer(('127.0.0.1', 8005), Handler)
    print('EYES UNIVERSAL listening on http://127.0.0.1:8005/status')
    server.serve_forever()

if __name__ == '__main__':
    main()
