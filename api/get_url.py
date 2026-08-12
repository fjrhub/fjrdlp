import yt_dlp
import json
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs


class Handler(BaseHTTPRequestHandler):
    """HTTP Request Handler for extracting video information using yt-dlp."""

    def _send_json_response(self, status_code: int, data: dict):
        """Helper method to send a JSON response with CORS headers."""
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        
        # CORS Headers (Required for frontend cross-origin requests)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        
        self.end_headers()
        self.wfile.write(json.dumps(data).encode('utf-8'))

    def do_GET(self):
        """Handle GET requests to extract video metadata and direct URL."""
        # Parse URL and query parameters
        parsed_path = urlparse(self.path)
        query_params = parse_qs(parsed_path.query)
        target_url = query_params.get('url', [None])[0]

        # New: support manual yt-dlp format from query parameter
        manual_format = query_params.get('format', [None])[0]

        if not target_url:
            self._send_json_response(400, {
                "status": "error", 
                "message": "Missing required parameter: 'url'"
            })
            return

        # yt-dlp configuration options
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'format': manual_format or 'best[ext=mp4]/best',
            'noplaylist': True,
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(target_url, download=False)

                default_video_url = info.get('url')
                formats = info.get('formats', [])
                requested_formats = info.get('requested_formats', [])
                best_mp4_url = None

                # Find the best MP4 format that includes both audio and video
                for fmt in formats:
                    has_audio = fmt.get('acodec') != 'none'
                    has_video = fmt.get('vcodec') != 'none'
                    
                    if fmt.get('ext') == 'mp4' and has_audio and has_video:
                        best_mp4_url = fmt.get('url')
                        break

                # If manual format is provided, respect yt-dlp selected URL
                if manual_format:
                    final_video_url = default_video_url

                    # Fallback for formats that return requested_formats
                    if not final_video_url and requested_formats:
                        final_video_url = requested_formats[0].get('url')

                    # Last fallback: take any available format URL
                    if not final_video_url:
                        for fmt in formats:
                            if fmt.get('url'):
                                final_video_url = fmt.get('url')
                                break

                # Default behavior: prioritize MP4 with audio + video
                else:
                    final_video_url = best_mp4_url or default_video_url

                self._send_json_response(200, {
                    "status": "success",
                    "title": info.get('title', ''),
                    "thumbnail": info.get('thumbnail', ''),
                    "video_url": final_video_url
                })

        except Exception as e:
            self._send_json_response(500, {
                "status": "error", 
                "message": str(e)
            })

    def do_OPTIONS(self):
        """Handle CORS preflight (OPTIONS) requests."""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()