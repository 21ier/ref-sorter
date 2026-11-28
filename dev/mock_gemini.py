"""Fake Gemini API for tests: python3 dev/mock_gemini.py <root> <port>
Use with REFSORT_GEMINI_API=http://127.0.0.1:<port>/v1beta REFSORT_GEMINI_KEY=TESTKEY.
<root>/answers.json: [{"match": "<text in the request>", "label": {...}}] (first match wins, else 기타).
<root>/daily_models: "<model> <N>" lines → that model alone answers "daily quota used up" after N answers.
Touch <root>/fail429 → the next generateContent answers 429 once; <root>/block → answers with no content (SAFETY).
Every request is checked against what refsort must send and logged to <root>/requests.log."""
import base64, http.server, json, os, re, sys
ROOT, PORT = sys.argv[1], int(sys.argv[2])
MODELS = [{"name": "models/gemini-2.0-flash", "supportedGenerationMethods": ["generateContent", "countTokens"]},
          {"name": "models/gemini-2.0-flash-lite", "supportedGenerationMethods": ["generateContent", "countTokens"]},
          {"name": "models/gemini-flash-latest", "supportedGenerationMethods": ["generateContent", "countTokens"]},
          {"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]}]
STATE = {"ok": 0}  # labelling answers given so far (for daily_after)


def log(line):
    with open(os.path.join(ROOT, "requests.log"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _auth(self):
        if self.headers.get("x-goog-api-key") == "TESTKEY":
            return True
        self._send(400, {"error": {"code": 400, "status": "INVALID_ARGUMENT",
                                   "message": "API key not valid. Please pass a valid API key."}})
        return False

    def do_GET(self):
        if not self.path.startswith("/v1beta/models"):
            return self._send(404, {"error": {"code": 404, "message": "not found"}})
        if self._auth():
            self._send(200, {"models": MODELS})

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))  # read it all first, like the real API
        m = re.match(r"/v1beta/models/([^/:?]+):generateContent$", self.path)
        if not m:
            return self._send(404, {"error": {"code": 404, "message": "not found"}})
        if not self._auth():
            return
        if "models/" + m.group(1) not in [x["name"] for x in MODELS]:
            log(f"404 model={m.group(1)}")
            return self._send(404, {"error": {"code": 404, "message": f"models/{m.group(1)} is not found"}})
        busy = os.path.join(ROOT, "busy")  # model names, one per line → 503 "high demand" for those
        if os.path.exists(busy) and m.group(1) in open(busy).read().split():
            log(f"503 busy model={m.group(1)}")
            return self._send(503, {"error": {"code": 503, "status": "UNAVAILABLE",
                                              "message": "This model is currently experiencing high demand."}})
        body = json.loads(raw)
        daily = os.path.join(ROOT, "daily_after")  # contains N: after N answers every call is "daily quota used up"
        per_model = os.path.join(ROOT, "daily_models")  # "<model> <N>" lines: that model alone runs out after N answers
        limits = dict(l.split() for l in open(per_model).read().splitlines() if l.strip()) if os.path.exists(per_model) else {}
        if m.group(1) in limits and STATE.setdefault(m.group(1), 0) >= int(limits[m.group(1)]):
            log(f"429 daily model={m.group(1)}")
            daily = None
        if daily is None or (os.path.exists(daily) and STATE["ok"] >= int(open(daily).read().strip() or 0)):
            log("429 daily")
            return self._send(429, {"error": {
                "code": 429, "status": "RESOURCE_EXHAUSTED",
                "message": "You exceeded your current quota. Quota exceeded for metric: "
                           "generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 250",
                "details": [{"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [
                                {"quotaMetric": "generativelanguage.googleapis.com/generate_content_free_tier_requests",
                                 "quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]},
                            {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "40s"}]}})
        if os.path.exists(os.path.join(ROOT, "fail429")):
            os.remove(os.path.join(ROOT, "fail429"))
            log("429 sent")
            return self._send(429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "Resource exhausted",
                                              "details": [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "1s"}]}})
        parts = body["contents"][0]["parts"]
        text = parts[0].get("text", "")
        gc = body.get("generationConfig") or {}
        if "responseSchema" in gc:  # a labelling request: check its shape
            assert gc.get("responseMimeType") == "application/json", gc
            enum = gc["responseSchema"]["properties"]["category"]["enum"]
            system = body["systemInstruction"]["parts"][0]["text"]
            assert "[분류 목록]" in system and text.startswith("[레퍼런스]"), (system[:80], text[:80])
            imgs = [p["inlineData"] for p in parts if "inlineData" in p]
            for im in imgs:
                assert im["mimeType"].startswith("image/") and len(base64.b64decode(im["data"])) > 100
            log(f"label model={m.group(1)} images={len(imgs)} enum={len(enum)} guide={'[분류지침]' in system} "
                f"name={re.search(r'파일 이름: (.*)', text).group(1)}")
        else:
            log(f"plain model={m.group(1)}")
        if os.path.exists(os.path.join(ROOT, "block")):
            os.remove(os.path.join(ROOT, "block"))
            return self._send(200, {"candidates": [{"finishReason": "SAFETY"}]})
        label = {"category": "etc", "subcategory": "", "title": "테스트", "tags": ["테스트", "목업"], "mood": [],
                 "note": "가짜 응답", "confidence": 0.9}
        path = os.path.join(ROOT, "answers.json")
        for a in (json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []):
            if a["match"] in text:
                label = dict(label, **a["label"])
                break
        STATE["ok"] += 1
        STATE[m.group(1)] = STATE.get(m.group(1), 0) + 1
        self._send(200, {"candidates": [{"content": {"role": "model", "parts": [{"text": json.dumps(label, ensure_ascii=False)}]},
                                         "finishReason": "STOP"}]})


http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
