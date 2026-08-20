import json
from http.server import BaseHTTPRequestHandler
# FIX: Import __version__ dari sub-modul version
from yt_dlp.version import __version__ 

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        def send_json(status_code, data):
            self.send_response(status_code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')
            self.end_headers()
            self.wfile.write(json.dumps(data).encode('utf-8'))

        send_json(200, {
            "status": "success",
            "yt_dlp_version": __version__
        })

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()