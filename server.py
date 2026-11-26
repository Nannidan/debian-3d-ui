import json
import os
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STATE = {"cwd": os.path.expanduser("~")}
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send(self, code, content_type, body):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.end_headers()
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            with open(os.path.join(BASE_DIR, "index.html"), "rb") as f:
                self._send(200, "text/html; charset=utf-8", f.read())
        else:
            self._send(404, "text/plain", "Not Found")

    def do_POST(self):
        if self.path != "/run":
            self._send(404, "application/json", json.dumps({"error": "Not found"}))
            return
        length = int(self.headers.get("Content-Length", 0))
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        cmd = payload.get("cmd", "").strip()
        if not cmd:
            self._send(200, "application/json", json.dumps({
                "stdout": "", "stderr": "", "code": 0, "cwd": STATE["cwd"]
            }))
            return
        marker = "__DEBIAN_CWD_9941__"
        wrapped = f'{cmd}\n__EC=$?\nprintf "\\n{marker}%s\\n" "$(pwd)"\nexit $__EC'
        try:
            proc = subprocess.run(
                ["/bin/bash", "-c", wrapped],
                cwd=STATE["cwd"],
                capture_output=True,
                text=True,
                timeout=30
            )
            out = proc.stdout
            if marker in out:
                parts = out.rsplit(marker, 1)
                out = parts[0].rstrip("\n")
                new_cwd = parts[1].strip()
                if os.path.isdir(new_cwd):
                    STATE["cwd"] = new_cwd
            resp = {
                "stdout": out,
                "stderr": proc.stderr.rstrip("\n"),
                "code": proc.returncode,
                "cwd": STATE["cwd"]
            }
        except subprocess.TimeoutExpired:
            resp = {
                "stdout": "",
                "stderr": "Command timed out after 30s.",
                "code": 124,
                "cwd": STATE["cwd"]
            }
        self._send(200, "application/json", json.dumps(resp))

if __name__ == "__main__":
    print("Debian 3D UI running at http://localhost:7777")
    ThreadingHTTPServer(("0.0.0.0", 7777), Handler).serve_forever()
