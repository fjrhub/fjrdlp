import yt_dlp
import json
import logging
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, quote
from yt_dlp.version import __version__ as YTDLP_VERSION

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Konstanta untuk memudahkan kustomisasi dan pemeliharaan
TEKATEKI_API_URL = "https://api-faa.my.id/faa/tekateki"
DEFAULT_USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'

class handler(BaseHTTPRequestHandler):
    """
    Handler HTTP untuk API Teka-Teki dan Proxy Stream Video.
    Mendukung CORS dan dirancang untuk lingkungan serverless (misal: Vercel).
    """

    def do_GET(self):
        """Menangani permintaan HTTP GET dan merutekannya ke method yang sesuai."""
        parsed_path = urlparse(self.path)
        path = parsed_path.path.rstrip('/')
        
        # Routing endpoint
        if path == '' or path == '/':
            return self.handle_docs()
        elif path == '/api/version':
            return self.handle_version()
        elif path == '/api/tekateki':
            return self.handle_tekateki()
        elif path == '/api/get_url' or path == '/api':
            return self.handle_get_url(parsed_path)
        elif path == '/api/stream':
            return self.handle_stream(parsed_path)
        else:
            self.send_json(404, {"status": "error", "message": "Endpoint tidak ditemukan"})

    def handle_docs(self):
        """Menampilkan dokumentasi API dalam format JSON agar mudah dibaca developer."""
        docs = {
            "api_name": "TekaTeki & YT-DLP Proxy API",
            "version": YTDLP_VERSION,
            "description": "API untuk mengambil teka-teki acak dan proxy streaming video.",
            "endpoints": {
                "/": "Menampilkan dokumentasi ini.",
                "/api/version": "Mendapatkan versi yt_dlp yang aktif.",
                "/api/tekateki": "Mengambil data teka-teki acak (soal & jawaban).",
                "/api/get_url": "Mendapatkan metadata dan URL stream video. Parameter wajib: ?url=<target_url>",
                "/api/stream": "Proxy streaming video untuk menghindari blokir 403/CORS. Parameter wajib: ?url=<video_url>"
            }
        }
        self.send_json(200, docs)

    def handle_version(self):
        """Mengembalikan versi library yt_dlp yang sedang digunakan."""
        self.send_json(200, {"status": "success", "yt_dlp_version": YTDLP_VERSION})

    def handle_tekateki(self):
        try:
            logger.info("Fetching teka-teki dari API eksternal...")
            headers = {
                'User-Agent': DEFAULT_USER_AGENT,
                'Accept': 'application/json, text/plain, */*',
                'Accept-Language': 'id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7',
                'Referer': 'https://api-faa.my.id/',
            }
            req = urllib.request.Request(TEKATEKI_API_URL, headers=headers)
            
            with urllib.request.urlopen(req, timeout=10) as response:
                data = json.loads(response.read().decode('utf-8'))
                self.send_json(200, {
                    "status": "success",
                    "creator": data.get("creator", "Faa"),
                    "result": data.get("result", {})
                })
                
        except urllib.error.HTTPError as e:
            body = e.read().decode('utf-8', errors='ignore')[:300]
            logger.error(f"HTTP Error {e.code} tekateki: {body}")
            self.send_json(502, {
                "status": "error",
                "code": e.code,
                "message": "Ditolak server target",
                "preview": body
            })
        except urllib.error.URLError as e:
            logger.error(f"Network Error fetching tekateki: {str(e)}")
            self.send_json(502, {"status": "error", "message": "Gagal terhubung ke API teka-teki"})
        except Exception as e:
            logger.error(f"Unexpected Error in tekateki: {str(e)}")
            self.send_json(500, {"status": "error", "message": "Terjadi kesalahan internal"})
            
    def handle_get_url(self, parsed_path):
        """
        Mengekstrak informasi video menggunakan yt_dlp.
        Mengembalikan judul, thumbnail, dan URL stream yang diproxy.
        """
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
                'User-Agent': DEFAULT_USER_AGENT,
                'Referer': 'https://www.tiktok.com/'
            }
        }

        try:
            logger.info(f"Extracting info from: {target_url}")
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(target_url, download=False)
                
                final_url = info.get('url')
                if not final_url and info.get('requested_formats'):
                    final_url = info['requested_formats'][0].get('url')
                
                if not final_url:
                    raise ValueError("Tidak dapat menemukan URL video yang valid")
                
                self.send_json(200, {
                    "status": "success",
                    "title": info.get('title', 'Unknown Title'),
                    "thumbnail": info.get('thumbnail', ''),
                    "video_url": final_url,
                    "stream_url": f"/api/stream?url={quote(final_url, safe='')}"
                })
        except Exception as e:
            logger.error(f"Error extracting URL: {str(e)}")
            self.send_json(500, {"status": "error", "message": str(e)})

    def handle_stream(self, parsed_path):
        """
        Proxy endpoint untuk melewati blokir 403 TikTok CDN atau masalah CORS.
        Streaming data dalam chunk kecil (8KB) untuk menghemat penggunaan memori.
        """
        query = parse_qs(parsed_path.query)
        video_url = query.get('url', [None])[0]

        if not video_url:
            return self.send_json(400, {"status": "error", "message": "Parameter 'url' wajib diisi"})

        try:
            req = urllib.request.Request(
                video_url, 
                headers={
                    'User-Agent': DEFAULT_USER_AGENT,
                    'Referer': 'https://www.tiktok.com/'
                }
            )
            
            with urllib.request.urlopen(req, timeout=15) as response:
                self.send_response(200)
                self.send_header('Content-Type', response.headers.get('Content-Type', 'video/mp4'))
                self.send_header('Access-Control-Allow-Origin', '*')
                self.send_header('Cache-Control', 'public, max-age=3600')
                self.end_headers()
                
                # Streaming data dalam chunk kecil agar tidak kena limit memori
                while True:
                    chunk = response.read(8192)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    
        except urllib.error.URLError as e:
            logger.error(f"Stream Network Error: {str(e)}")
            self.send_json(502, {"status": "error", "message": "Gagal memuat video dari sumber"})
        except Exception as e:
            logger.error(f"Stream Error: {str(e)}")
            self.send_json(500, {"status": "error", "message": "Terjadi kesalahan saat streaming"})

    def send_json(self, status_code, data):
        """Helper method untuk mengirim respons JSON dengan header CORS yang sesuai."""
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        # ensure_ascii=False agar karakter Unicode (emoji/teks khusus) tidak rusak
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def do_OPTIONS(self):
        """Menangani preflight request untuk CORS."""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def log_message(self, format, *args):
        """Override log_message agar menggunakan logger yang sudah dikonfigurasi."""
        logger.info(f"{self.address_string()} - {format % args}")