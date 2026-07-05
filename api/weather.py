from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse

from app import build_weather_payload


class handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        location = (parse_qs(parsed.query).get("location") or [""])[0].strip()

        if not location:
            self.send_json({"error": "위치를 입력해주세요."}, status=400)
            return

        try:
            self.send_json(build_weather_payload(location))
        except ValueError as exc:
            self.send_json({"error": str(exc)}, status=404)
        except (HTTPError, URLError, TimeoutError) as exc:
            self.send_json({"error": f"날씨 API 호출에 실패했습니다: {exc}"}, status=502)
        except Exception as exc:
            self.send_json({"error": f"서버 오류가 발생했습니다: {exc}"}, status=500)

    def send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
