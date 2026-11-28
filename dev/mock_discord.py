import http.server, json, os, sys, urllib.parse
ROOT, PORT = sys.argv[1], int(sys.argv[2])
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body=b"", ctype="application/json"):
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query))
        if u.path.startswith("/cdn/"):
            fn = os.path.join(ROOT, "cdn", os.path.basename(u.path)); ext = os.path.splitext(fn)[1]
            if not os.path.exists(fn): return self._send(404, b"missing")
            return self._send(200, open(fn, "rb").read(), {".png": "image/png", ".jpg": "image/jpeg", ".heic": "image/heic", ".mp4": "video/mp4"}[ext])
        if u.path in ("/page.html", "/article.html"):
            return self._send(200, open(os.path.join(ROOT, u.path[1:]), "rb").read(), "text/html; charset=utf-8")
        if self.headers.get("Authorization") != "Bot TESTTOKEN": return self._send(401, b'{"message":"401: Unauthorized"}')
        if not self.headers.get("User-Agent", "").startswith("DiscordBot"): return self._send(400, b'{"message":"bad UA"}')
        parts = u.path[len("/api/v10/"):].split("/")
        if parts == ["users", "@me"]: return self._send(200, json.dumps({"id": "900000000000000001", "username": "ref-bot"}).encode())
        msgs = sorted(json.load(open(os.path.join(ROOT, "messages.json"))), key=lambda m: int(m["id"]))
        if parts[:2] != ["channels", "112233445566778899"]: return self._send(404, b"{}")
        if len(parts) == 2:
            return self._send(200, json.dumps({"id": parts[1], "guild_id": "998877665544332211", "name": "레퍼런스", "type": 0}).encode())
        if parts[2:] == ["messages"]:
            lim = int(q.get("limit", 50))
            ms = [m for m in msgs if int(m["id"]) > int(q["after"])][:lim] if "after" in q else msgs[-lim:]
            return self._send(200, json.dumps(list(reversed(ms)), ensure_ascii=False).encode())
        return self._send(404, b"{}")
    def do_PUT(self):
        if self.headers.get("Authorization") != "Bot TESTTOKEN": return self._send(401)
        open(os.path.join(ROOT, "reactions.log"), "a").write(urllib.parse.unquote(self.path) + "\n"); self._send(204)
http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
