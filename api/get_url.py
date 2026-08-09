import yt_dlp
import json
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Parse query parameter
        query = parse_qs(urlparse(self.path).query)
        ig_url = query.get('url', [None])[0]

        # CORS headers agar bisa dipanggil dari frontend domain lain
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')

        if not ig_url:
            self._send_json(400, {
                "status": "error",
                "message": "Parameter 'url' wajib diisi"
            })
            return

        # Konfigurasi yt-dlp: HANYA ambil info, JANGAN download
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'format': 'best[ext=mp4]/best',  # Cari mp4 tunggal, fallback ke format terbaik
            'noplaylist': True,
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(ig_url, download=False)

                # Ambil URL video utama
                video_url = info.get('url')
                
                # Kadang Instagram kasih format terpisah (DASH)
                # Kita coba cari format mp4 yang sudah include audio
                formats = info.get('formats', [])
                best_mp4_url = None
                
                for f in formats:
                    if f.get('ext') == 'mp4' and f.get('acodec') != 'none' and f.get('vcodec') != 'none':
                        best_mp4_url = f.get('url')
                        break

                final_url = best_mp4_url or video_url

                self._send_json(200, {
                    "status": "success",
                    "title": info.get('title', ''),
                    "thumbnail": info.get('thumbnail', ''),
                    "duration": info.get('duration', 0),
                    "video_url": final_url,
                    "all_formats_count": len(formats)
                })

        except yt_dlp.utils.ExtractorError as e:
            self._send_json(404, {
                "status": "error",
                "message": f"Gagal extract info: {str(e)}"
            })
        except Exception as e:
            self._send_json(500, {
                "status": "error",
                "message": f"Server error: {str(e)}"
            })

    def _send_json(self, status_code, data):
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())