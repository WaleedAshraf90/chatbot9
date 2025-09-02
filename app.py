
import os
import json
import time
import mimetypes
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
from models import ChatRequest
from chat_service import ChatService

HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))

os.environ.setdefault('PROVIDER','auto')
os.environ.setdefault('MODEL_NAME','gpt-4o-mini')

# DO NOT override OPENAI_API_KEY here; read from environment/.env

service = ChatService()

def read_json_body(rfile, content_length: int):
    raw = rfile.read(content_length)
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception:
        return None

class Handler(BaseHTTPRequestHandler):
    server_version = "InventoryChatbot/1.0"

    def _send(self, code=200, content_type="application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_OPTIONS(self):
        self._send(204)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        # Serve UI
        if path == "/" or path == "/index.html":
            file_path = os.path.join(os.path.dirname(__file__), "static", "index.html")
            return self._send_file(file_path, "text/html; charset=utf-8")

        if path.startswith("/static/"):
            file_path = os.path.join(os.path.dirname(__file__), path.lstrip("/"))
            guessed, _ = mimetypes.guess_type(file_path)
            ctype = guessed or "application/octet-stream"
            return self._send_file(file_path, ctype)

        self._send(404, "text/plain; charset=utf-8")
        self.wfile.write(b"Not Found")

    def _send_file(self, file_path, ctype):
        try:
            with open(file_path, "rb") as f:
                data = f.read()
            self._send(200, ctype)
            self.wfile.write(data)
        except FileNotFoundError:
            self._send(404, "text/plain; charset=utf-8")
            self.wfile.write(b"File not found")

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/chat":
            content_length = int(self.headers.get("Content-Length", "0"))
            payload = read_json_body(self.rfile, content_length)
            if payload is None:
                self._send(400)
                self.wfile.write(json.dumps({"error": "Invalid JSON"}).encode("utf-8"))
                return

            try:
                req = ChatRequest(**payload)
            except Exception as e:
                self._send(400)
                self.wfile.write(json.dumps({"error": f"Validation error: {e}"}).encode("utf-8"))
                return

            t0 = time.perf_counter()
            res = service.handle_chat(req)
            latency_ms = int((time.perf_counter() - t0) * 1000)
            res.latency_ms = latency_ms

            self._send(200)
            self.wfile.write(res.model_dump_json().encode("utf-8"))
            return

        self._send(404, "text/plain; charset=utf-8")
        self.wfile.write(b"Not Found")


if __name__ == "__main__":
    print(f"Starting server on http://{HOST}:{PORT}")
    httpd = HTTPServer((HOST, PORT), Handler)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        print("Server stopped.")
