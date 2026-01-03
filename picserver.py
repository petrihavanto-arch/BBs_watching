#! /usr/bin/env python3

import os
from http.server import SimpleHTTPRequestHandler, HTTPServer
from dotenv import load_dotenv
load_dotenv()

# Configuration
RAM_DISK = os.getenv("RAM_DISK")
DIRECTORY = RAM_DISK

PORT = int(os.getenv("ALL_PICS_PORT"))

class ImageGalleryHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/':
            self.send_response(200)
            self.send_header("Content-type", "text/html")
            self.end_headers()

            # 1. List files, 2. Filter for JPGs starting with "2", 3. Sort Reverse Alphabetical
            files = [f for f in os.listdir(DIRECTORY)
                     if f.lower().endswith(('.jpg', '.jpeg')) and f.startswith('2')]
            files.sort(reverse=True)

            # Generate simple HTML
            html = "<html><body style='background:#1a1a1a; color:white; font-family:sans-serif;'>"
            html += f"<h1>Images in {DIRECTORY} (Filtered)</h1><div style='display:flex; flex-direction:column; gap:20px;'>"

            for filename in files:
                html += f'<div><p>{filename}</p><img src="/images/{filename}" style="max-width:800px;"></div>'

            html += "</div></body></html>"
            self.wfile.write(html.encode())

        elif self.path.startswith('/images/'):
            # Serve the actual image file
            filename = self.path.replace('/images/', '')
            filepath = os.path.join(DIRECTORY, filename)

            if os.path.exists(filepath):
                self.send_response(200)
                self.send_header("Content-type", "image/jpeg")
                self.end_headers()
                with open(filepath, 'rb') as f:
                    self.wfile.write(f.read())
            else:
                self.send_error(404, "File Not Found")
        else:
            super().do_GET()

if __name__ == "__main__":
    print(f"Serving images from {DIRECTORY} at http://localhost:{PORT}")
    HTTPServer(('0.0.0.0', PORT), ImageGalleryHandler).serve_forever()