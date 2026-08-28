import yt_dlp
import json
import logging
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from yt_dlp.version import __version__ as YTDLP_VERSION

# Setup logging agar error bisa terlihat di Vercel Logs
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed_path = urlparse(self.path)
        path = parsed_path.path.rstrip('/')
        
        if path == '/api/version':
            return self.handle_version()
        elif path == '/api/get_url' or path == '/api':
            return self.handle_get_url(parsed_path)
        else:
            self.send_json(404, {"status": "error", "message": "Endpoint not found"})

    def handle_version(self):
        self.send_json(200, {
            "status": "success",
            "yt_dlp_version": YTDLP_VERSION
        })

    def handle_get_url(self, parsed_path):
        query = parse_qs(parsed_path.query)
        target_url = query.get('url', [None])[0]

        if not target_url:
            return self.send_json(400, {"status": "error", "message": "Parameter 'url' wajib diisi"})

        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'format': 'best', 
            'noplaylist': True,
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            }
        }

        try:
            logger.info(f"Extracting info for: {target_url}")
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(target_url, download=False)
                
                final_url = info.get('url')
                if not final_url and info.get('requested_formats'):
                    final_url = info['requested_formats'][0].get('url')
                
                self.send_json(200, {
                    "status": "success",
                    "title": info.get('title', ''),
                    "thumbnail": info.get('thumbnail', ''),
                    "video_url": final_url
                })
        except Exception as e:
            logger.error(f"Error extracting info: {str(e)}")
            self.send_json(500, {"status": "error", "message": str(e)})

    def send_json(self, status_code, data):
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        # IMPROVEMENT: Tambah Cache-Control agar browser/CDN nge-cache hasil JSON
        self.send_header('Cache-Control', 'public, max-age=3600') 
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode('utf-8'))

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()