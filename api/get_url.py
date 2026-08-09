import yt_dlp
import json
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Parse URL dan parameter
        parsed_path = urlparse(self.path)
        query = parse_qs(parsed_path.query)
        ig_url = query.get('url', [None])[0]

        # Helper untuk mengirim response JSON
        def send_json(status_code, data):
            self.send_response(status_code)
            self.send_header('Content-Type', 'application/json')
            # CORS Headers (Wajib agar bisa dipanggil dari domain frontend)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')
            self.end_headers()
            self.wfile.write(json.dumps(data).encode('utf-8'))

        if not ig_url:
            send_json(400, {"status": "error", "message": "Parameter 'url' wajib diisi"})
            return

        # Setting yt-dlp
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
                
                video_url = info.get('url')
                formats = info.get('formats', [])
                best_mp4_url = None
                
                # Cari format mp4 yang sudah include audio
                for f in formats:
                    if f.get('ext') == 'mp4' and f.get('acodec') != 'none' and f.get('vcodec') != 'none':
                        best_mp4_url = f.get('url')
                        break

                final_url = best_mp4_url or video_url

                send_json(200, {
                    "status": "success",
                    "title": info.get('title', ''),
                    "thumbnail": info.get('thumbnail', ''),
                    "video_url": final_url
                })

        except Exception as e:
            send_json(500, {"status": "error", "message": str(e)})

    # Handle CORS preflight request (OPTIONS)
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()