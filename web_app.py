from http.server import BaseHTTPRequestHandler, HTTPServer
import html
import json
import urllib.parse

from after import AssetItem, PackagerService, ReportWriter

DEFAULT_SAMPLE = json.dumps(
    [
        {"id": "A1", "name": "hero.png", "kind": "sprite", "size_kb": 300, "status": "ready"},
        {"id": "A2", "name": "bgm.wav", "kind": "audio", "size_kb": 512, "status": "ready"},
        {"id": "A3", "name": "lore.txt", "kind": "text", "size_kb": 120, "status": "draft"},
        {"id": "A4", "name": "boss.png", "kind": "sprite", "size_kb": 700, "status": "ready"},
    ],
    ensure_ascii=False,
    indent=2,
)


def render_page(raw_json: str = DEFAULT_SAMPLE, target: str = "web", result_text: str = "") -> str:
    options = []
    for t in ("web", "desktop", "mobile_demo"):
        selected = "selected" if t == target else ""
        options.append(f'<option value="{t}" {selected}>{t}</option>')

    return f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <title>창작 에셋 검수·패키징 도구</title>
  <style>
    body {{ font-family: sans-serif; max-width: 760px; margin: 32px auto; padding: 0 16px; }}
    textarea {{ width: 100%; height: 220px; font-family: monospace; }}
    pre {{ background: #f4f4f4; padding: 12px; border-radius: 6px; overflow-x: auto; }}
    .row {{ margin: 12px 0; }}
  </style>
</head>
<body>
  <h2>창작 에셋 검수·패키징 웹 도구</h2>
  <form method="post" action="/pack">
    <div class="row">
      <label>대상 플랫폼:
        <select name="target">{''.join(options)}</select>
      </label>
    </div>
    <div class="row">
      <label>에셋 목록 (JSON):</label><br>
      <textarea name="assets_json">{html.escape(raw_json)}</textarea>
    </div>
    <button type="submit">검수 및 저장 실행</button>
  </form>
  <h3>실행 결과 (web_report.json 저장됨)</h3>
  <pre>{html.escape(result_text or '실행 버튼을 누르면 결과가 표시됩니다.')}</pre>
</body>
</html>"""


class AssetWebHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._send_html(render_page())

    def do_POST(self):
        if self.path != "/pack":
            self.send_error(404)
            return

        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length).decode("utf-8")
        params = urllib.parse.parse_qs(body)
        target = params.get("target", ["web"])[0]
        raw_json = params.get("assets_json", ["[]"])[0]

        try:
            parsed = json.loads(raw_json)
            if not isinstance(parsed, list):
                raise ValueError("JSON 최상위는 배열([])이어야 합니다.")
            items = [
                AssetItem(
                    asset_id=str(x["id"]),
                    name=str(x["name"]),
                    kind=str(x["kind"]),
                    size_kb=x["size_kb"],
                    status=str(x.get("status", "ready")),
                )
                for x in parsed
            ]
            service = PackagerService(ReportWriter("web_report.json"))
            ok, msg, res = service.pack(items, target)
            output = f"상태: {ok}\n메시지: {msg}\n상세 결과:\n{json.dumps(res, ensure_ascii=False, indent=2)}"
        except Exception as e:
            output = f"입력 처리 오류: {e}"

        self._send_html(render_page(raw_json=raw_json, target=target, result_text=output))

    def _send_html(self, content: str):
        encoded = content.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8000), AssetWebHandler)
    print("웹 서버 실행 중: http://127.0.0.1:8000 (종료: Ctrl+C)")
    server.serve_forever()