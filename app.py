from __future__ import annotations

import json
import mimetypes
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlencode, urlparse
from urllib.request import Request, urlopen
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


ROOT = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "public"
PORT = 8000


WEATHER_LABELS = {
    0: "맑음",
    1: "대체로 맑음",
    2: "부분적으로 흐림",
    3: "흐림",
    45: "안개",
    48: "서리 안개",
    51: "약한 이슬비",
    53: "이슬비",
    55: "강한 이슬비",
    61: "약한 비",
    63: "비",
    65: "강한 비",
    71: "약한 눈",
    73: "눈",
    75: "강한 눈",
    80: "약한 소나기",
    81: "소나기",
    82: "강한 소나기",
    95: "뇌우",
    96: "우박 동반 뇌우",
    99: "강한 우박 동반 뇌우",
}


def fetch_json(url: str) -> dict[str, Any]:
    request = Request(url, headers={"User-Agent": "Agent-Demo-Weather/1.0"})
    with urlopen(request, timeout=12) as response:
        return json.loads(response.read().decode("utf-8"))


def geocode_location(location: str) -> dict[str, Any]:
    params = urlencode({"name": location, "count": 1, "language": "ko", "format": "json"})
    data = fetch_json(f"https://geocoding-api.open-meteo.com/v1/search?{params}")
    results = data.get("results") or []
    if not results:
        raise ValueError("위치를 찾을 수 없습니다. 예: Seoul, Busan, Jeju")
    return results[0]


def build_weather_payload(location: str) -> dict[str, Any]:
    place = geocode_location(location)
    params = {
        "latitude": place["latitude"],
        "longitude": place["longitude"],
        "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m",
        "hourly": "temperature_2m,relative_humidity_2m,precipitation_probability,weather_code",
        "forecast_days": 1,
        "timezone": "auto",
    }
    forecast = fetch_json(f"https://api.open-meteo.com/v1/forecast?{urlencode(params)}")
    hourly = forecast.get("hourly", {})
    times = hourly.get("time", [])
    weather_codes = hourly.get("weather_code", [])

    current = forecast.get("current", {})
    current_code = current.get("weather_code")
    return {
        "location": {
            "name": place.get("name"),
            "country": place.get("country"),
            "admin1": place.get("admin1"),
            "latitude": place.get("latitude"),
            "longitude": place.get("longitude"),
            "timezone": forecast.get("timezone"),
        },
        "current": {
            **current,
            "weather_label": WEATHER_LABELS.get(current_code, "알 수 없음"),
        },
        "hourly": {
            "labels": [format_hour_label(value) for value in times],
            "time": times,
            "temperature": hourly.get("temperature_2m", []),
            "humidity": hourly.get("relative_humidity_2m", []),
            "precipitation_probability": hourly.get("precipitation_probability", []),
            "weather_labels": [WEATHER_LABELS.get(code, "알 수 없음") for code in weather_codes],
        },
        "units": {
            "temperature": forecast.get("current_units", {}).get("temperature_2m", "°C"),
            "humidity": forecast.get("current_units", {}).get("relative_humidity_2m", "%"),
            "precipitation_probability": "%",
            "wind_speed": forecast.get("current_units", {}).get("wind_speed_10m", "km/h"),
        },
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
    }


def format_hour_label(value: str) -> str:
    try:
        return datetime.fromisoformat(value).strftime("%H:%M")
    except ValueError:
        return value


class WeatherHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/weather":
            self.handle_weather(parsed.query)
            return

        path = "/index.html" if parsed.path == "/" else parsed.path
        self.serve_static(path)

    def handle_weather(self, query: str) -> None:
        location = (parse_qs(query).get("location") or [""])[0].strip()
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

    def serve_static(self, request_path: str) -> None:
        safe_path = quote(request_path).replace("%2F", "/")
        file_path = (STATIC_DIR / safe_path.lstrip("/")).resolve()
        if not str(file_path).startswith(str(STATIC_DIR.resolve())) or not file_path.is_file():
            self.send_error(404, "File not found")
            return

        content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        body = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        print(f"{self.address_string()} - {format % args}")


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    server = ThreadingHTTPServer(("127.0.0.1", port), WeatherHandler)
    print(f"Weather page: http://127.0.0.1:{port}")
    print("Press Ctrl+C to stop.")
    server.serve_forever()


if __name__ == "__main__":
    main()

