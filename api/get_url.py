import yt_dlp
import json
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
# FIX: Import __version__ dari sub-modul version untuk menghindari AttributeError
from yt_dlp.version import __version__ as YTDLP_VERSION 

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed_path = urlparse(self.path)
        path = parsed_path.path.rstrip('/') # Normalisasi path
        
        # ROUTER MANUAL: Arahkan berdasarkan URL path
        if path == '/api/version':
            return self.handle_version()
        elif path == '/api/get_url' or path == '/api':
            return self.handle_get_url(parsed_path)
        else:
            self.send_json(404, {"status": "error", "message": "Endpoint not found"})

    def handle_version(self):
        """Handle GET /api/version"""
        self.send_json(200, {
            "status": "success",
            "yt_dlp_version": YTDLP_VERSION
        })

    def handle_get_url(self, parsed_path):
        """Handle GET /api/get_url?url=..."""
        query = parse_qs(parsed_path.query)
        ig_url = query.get('url', [None])[0]

        if not ig_url:
            self.send_json(400, {"status": "error", "message": "Parameter 'url' wajib diisi"})
            return

        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'format': 'best[ext=mp4]/best',
            'noplaylist': True,
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(ig_url, download=False)
                formats = info.get('formats', [])
                best_mp4_url = None
                
                for f in formats:
                    if f.get('ext') == 'mp4' and f.get('acodec') != 'none' and f.get('vcodec') != 'none':
                        best_mp4_url = f.get('url')
                        break
                        
                final_url = best_mp4_url or info.get('url')
                
                self.send_json(200, {
                    "status": "success",
                    "title": info.get('title', ''),
                    "thumbnail": info.get('thumbnail', ''),
                    "video_url": final_url
                })
        except Exception as e:
            self.send_json(500, {"status": "error", "message": str(e)})

    def send_json(self, status_code, data):
        """Helper method untuk mengirim response JSON + CORS"""
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode('utf-8'))

    def do_OPTIONS(self):
        """Handle CORS Preflight"""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()