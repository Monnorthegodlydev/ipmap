import base64, hmac, html, os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs
import core

HERE = Path(__file__).parent
PASSWORD = os.environ.get("IPMAP_PASSWORD", "")


def row(m):
    e = {k: html.escape(str(v)) for k, v in m.items()}
    state = core.status(m)
    label = {"up": "Reachable", "down": "Unreachable", "unknown": "Not checked"}[state]
    return (f"<li><div><strong>{e['name'] or e['target']}</strong>"
            f"<code>{e['ip']}:{e['port']}</code> to <code>{e['target']}</code> ({e['proto']})</div>"
            f"<span class='{state}'>{label}</span><form method=post action=/remove>"
            f"<button class=quiet name=key value='{html.escape(core.key(m))}'>Remove</button></form></li>")


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body=b"", kind="text/html", headers=()):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Security-Policy", "default-src 'self'")
        for h in headers:
            self.send_header(*h)
        self.end_headers()
        self.wfile.write(body)

    def authed(self):
        want = "Basic " + base64.b64encode(f"admin:{PASSWORD}".encode()).decode()
        if hmac.compare_digest(self.headers.get("Authorization", "").encode(), want.encode()):
            return True
        self.reply(401, headers=[("WWW-Authenticate", 'Basic realm="ipmap"')])

    def page(self, error=""):
        rows = "".join(map(row, core.load()["maps"])) or "<li>No mappings yet. Add your first one above.</li>"
        alert = f"<p role=alert>{html.escape(error)}</p>" if error else ""
        body = (HERE / "page.html").read_text().replace("{{alert}}", alert).replace("{{rows}}", rows)
        self.reply(200, body.encode())

    def do_GET(self):
        if not self.authed():
            return
        if self.path == "/style.css":
            self.reply(200, (HERE / "style.css").read_bytes(), "text/css")
        else:
            self.page()

    def do_POST(self):
        if not self.authed():
            return
        if self.headers.get("Origin") != f"http://{self.headers.get('Host')}":
            return self.reply(403)
        size = min(int(self.headers.get("Content-Length", 0)), 4096)
        f = {k: v[0] for k, v in parse_qs(self.rfile.read(size).decode()).items()}
        try:
            if self.path == "/add":
                core.add(f.get("name", ""), f["ip"], f["port"], f["target"], f["proto"])
            elif self.path == "/remove":
                core.remove(f["key"])
            else:
                return self.reply(404)
        except (ValueError, KeyError, OSError) as err:
            return self.page(str(err))
        self.reply(303, headers=[("Location", "/")])


if __name__ == "__main__":
    if not PASSWORD:
        raise SystemExit("Set IPMAP_PASSWORD")
    core.restore()
    address = (os.environ.get("IPMAP_BIND", "0.0.0.0"), int(os.environ.get("IPMAP_UI_PORT", "8088")))
    HTTPServer(address, Handler).serve_forever()
