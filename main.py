import subprocess
import sys
from http.server import HTTPServer, SimpleHTTPRequestHandler
from threading import Event, Thread

HTTP_PORT = 8000


def start_http_server(started_event: Event):
    httpd = HTTPServer(("", HTTP_PORT), SimpleHTTPRequestHandler)
    print(f"🌐 HTTP Server running at http://localhost:{HTTP_PORT}")
    started_event.set()  # 通知主线程服务器已启动
    httpd.serve_forever()


if __name__ == "__main__":
    process = None
    http_started = Event()

    try:
        # 启动 HTTP 服务器线程
        Thread(target=start_http_server, args=(http_started,), daemon=True).start()
        http_started.wait()  # 等待 HTTP 服务器启动

        # 启动 Opus WebSocket 服务器
        print("🎵 Starting Opus WebSocket Server...")
        process = subprocess.Popen([sys.executable, "opus_server.py"])
        process.wait()

    except KeyboardInterrupt:
        print("\n👋 Shutting down servers...")
        if process is not None:
            process.terminate()
