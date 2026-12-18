import http.server
import socketserver
import urllib.request
import urllib.error
import ssl
import base64
import os

PORT = 5000
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
KLIVO_PUBLIC = "kp_live_d4e88c52fc40c7b8d88fc2d5"
KLIVO_SECRET = "sk_live_5RAyWGxKG-1R7Mj-qTyCvKaflAue4x_j6qZbmJ_C8wQ"
KLIVO_AUTH = "Basic " + base64.b64encode(f"{KLIVO_PUBLIC}:{KLIVO_SECRET}".encode()).decode()

AVEN_API_KEY = "3BhRxPFdU2beyFoiX23eweJhc_ILlhs4JSYsNAYCcBk"
AVEN_AUTH = f"Bearer {AVEN_API_KEY}"

# Ignore expired/local SSL clock issues if system clock is ahead
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE


class ProxyHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT_DIR, **kwargs)

    def _proxy_request(self, method, base_url, prefix, auth_header):
        target_path = self.path[len(prefix):]
        url = f"{base_url}{target_path}"
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length > 0 else None

        headers = {
            "Authorization": auth_header,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, context=SSL_CTX, timeout=20) as resp:
                resp_body = resp.read()
                self.send_response(resp.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(resp_body)
        except urllib.error.HTTPError as e:
            resp_body = e.read()
            self.send_response(e.code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(resp_body)
        except Exception as e:
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(f'{{"error":"{str(e)}"}}'.encode())

    def do_POST(self):
        if self.path.startswith("/api/avenpayments/"):
            self._proxy_request("POST", "https://api.avenpayments.com/v1", "/api/avenpayments", AVEN_AUTH)
        elif self.path.startswith("/api/klivopay/"):
            self._proxy_request("POST", "https://api.klivopay.com/v1", "/api/klivopay", KLIVO_AUTH)
        else:
            self.send_error(404)

    def do_GET(self):
        if self.path.startswith("/api/avenpayments/"):
            self._proxy_request("GET", "https://api.avenpayments.com/v1", "/api/avenpayments", AVEN_AUTH)
        elif self.path.startswith("/api/klivopay/"):
            self._proxy_request("GET", "https://api.klivopay.com/v1", "/api/klivopay", KLIVO_AUTH)
        else:
            super().do_GET()


if __name__ == "__main__":
    http.server.ThreadingHTTPServer.allow_reuse_address = True
    with http.server.ThreadingHTTPServer(("", PORT), ProxyHandler) as httpd:
        print(f"Serving on http://localhost:{PORT} with KlivoPay proxy")
        httpd.serve_forever()
