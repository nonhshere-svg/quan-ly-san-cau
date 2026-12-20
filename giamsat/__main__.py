"""Chạy hệ thống: python -m giamsat"""
import logging
import os
import socket
import webbrowser

from .cauhinh import CONFIG_PATH, DATA_DIR, Config
from .csdl import Database
from .phantich import Manager
from .telegram import TelegramBot
from .web import create_app


def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(),
                  logging.FileHandler(os.path.join(DATA_DIR, "nhat-ky.log"), encoding="utf-8")],
    )
    logging.getLogger("werkzeug").setLevel(logging.WARNING)

    config = Config()
    db = Database(os.path.join(DATA_DIR, "su-kien.db"))
    manager = Manager(config, db, lambda handler: TelegramBot(config, handler))
    app = create_app(config, manager, db)

    web = config.get()["web"]
    host, port = web["host"], int(web["port"])
    url = f"http://127.0.0.1:{port}"
    print("=" * 60)
    print(" GIÁM SÁT SÂN CẦU đang chạy")
    print(f" Trang cấu hình: {url}")
    if host == "0.0.0.0":
        try:
            ip = socket.gethostbyname(socket.gethostname())
            print(f" Từ điện thoại cùng wifi: http://{ip}:{port}")
        except OSError:
            pass
    print(f" File cấu hình: {CONFIG_PATH}")
    print(" Đóng cửa sổ này để dừng.")
    print("=" * 60)
    if os.environ.get("GIAMSAT_NO_BROWSER") != "1":
        try:
            webbrowser.open(url)
        except Exception:
            pass
    app.run(host=host, port=port, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()
