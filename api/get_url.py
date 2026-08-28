import yt_dlp
import json
import logging
import urllib.request
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from yt_dlp.version import __version__ as YTDLP_VERSION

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
        elif path == '/api/stream':
            return self.handle_stream(parsed_path)
        else:
            self.send_json(404, {"status": "error", "message": "Endpoint not found"})

    def handle_version(self):
        self.send_json(200, {"status": "success", "yt_dlp_version": YTDLP_VERSION})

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
                'Referer': 'https://www.tiktok.com/'
            }
        }

        try:
            logger.info(f"Extracting: {target_url}")
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(target_url, download=False)
                
                final_url = info.get('url')
                if not final_url and info.get('requested_formats'):
                    final_url = info['requested_formats'][0].get('url')
                
                self.send_json(200, {
                    "status": "success",
                    "title": info.get('title', ''),
                    "thumbnail": info.get('thumbnail', ''),
                    "video_url": final_url,
                    # Tambahkan URL stream yang aman untuk frontend
                    "stream_url": f"/api/stream?url={urllib.parse.quote(final_url, safe='')}"
                })
        except Exception as e:
            logger.error(f"Error: {str(e)}")
            self.send_json(500, {"status": "error", "message": str(e)})

    def handle_stream(self, parsed_path):
        """Proxy endpoint untuk melewati blokir 403 TikTok CDN"""
        query = parse_qs(parsed_path.query)
        video_url = query.get('url', [None])[0]

        if not video_url:
            return self.send_json(400, {"status": "error", "message": "Parameter 'url' wajib diisi"})

        try:
            # Buat request ke TikTok dengan header yang "disetujui" oleh CDN mereka
            req = urllib.request.Request(video_url, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Referer': 'https://www.tiktok.com/'
            })
            
            with urllib.request.urlopen(req, timeout=10) as response:
                self.send_response(200)
                self.send_header('Content-Type', response.headers.get('Content-Type', 'video/mp4'))
                self.send_header('Access-Control-Allow-Origin', '*')
                self.send_header('Cache-Control', 'public, max-age=3600')
                self.end_headers()
                
                # Streaming data dalam chunk kecil agar tidak kena limit memori Vercel
                while True:
                    chunk = response.read(8192)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    
        except Exception as e:
            logger.error(f"Stream Error: {str(e)}")
            self.send_json(500, {"status": "error", "message": "Gagal memuat video dari sumber"})

    def send_json(self, status_code, data):
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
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