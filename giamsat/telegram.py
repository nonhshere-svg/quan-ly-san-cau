"""Gửi cảnh báo và trả lời lệnh qua Telegram Bot (miễn phí)."""
import logging
import queue
import threading
import time

import requests

log = logging.getLogger(__name__)
API = "https://api.telegram.org/bot{token}/{method}"


class TelegramBot:
    def __init__(self, config, command_handler):
        self.config = config
        self.handle_command = command_handler  # fn(text) -> (text, jpeg_bytes|None)
        self.outbox = queue.Queue(maxsize=200)
        self._stop = threading.Event()
        threading.Thread(target=self._send_loop, daemon=True).start()
        threading.Thread(target=self._poll_loop, daemon=True).start()

    # ---- gửi ----
    def _settings(self):
        tg = self.config.get()["telegram"]
        ids = [str(i).strip() for i in (tg.get("chat_ids") or []) if str(i).strip()]
        return (tg.get("token") or "").strip(), ids

    def notify(self, text, jpeg=None):
        """Gửi tới tất cả chat_id đã cấu hình (không chặn luồng gọi)."""
        try:
            self.outbox.put_nowait((None, text, jpeg))
        except queue.Full:
            log.warning("Hàng đợi Telegram đầy, bỏ qua tin: %s", text)

    def reply(self, chat_id, text, jpeg=None):
        self.outbox.put((chat_id, text, jpeg))

    def _call(self, token, method, **kwargs):
        r = requests.post(API.format(token=token, method=method), timeout=30, **kwargs)
        r.raise_for_status()
        return r.json()

    def _send_one(self, token, chat_id, text, jpeg):
        if jpeg:
            self._call(token, "sendPhoto", data={"chat_id": chat_id, "caption": text[:1000]},
                       files={"photo": ("anh.jpg", jpeg, "image/jpeg")})
        else:
            self._call(token, "sendMessage", data={"chat_id": chat_id, "text": text})

    def _send_loop(self):
        while not self._stop.is_set():
            chat_id, text, jpeg = self.outbox.get()
            token, ids = self._settings()
            if not token:
                log.info("[Telegram chưa cấu hình] %s", text)
                continue
            for cid in ([chat_id] if chat_id else ids):
                for attempt in range(3):
                    try:
                        self._send_one(token, cid, text, jpeg)
                        break
                    except Exception as e:  # mạng chập chờn: thử lại
                        log.warning("Gửi Telegram lỗi (%s), thử lại", e)
                        time.sleep(3 * (attempt + 1))

    # ---- nhận lệnh ----
    def _poll_loop(self):
        offset = None
        while not self._stop.is_set():
            token, ids = self._settings()
            if not token:
                time.sleep(5)
                continue
            try:
                res = self._call(token, "getUpdates",
                                 data={"timeout": 25, "offset": offset or ""})
            except Exception as e:
                log.debug("getUpdates lỗi: %s", e)
                time.sleep(5)
                continue
            for upd in res.get("result", []):
                offset = upd["update_id"] + 1
                msg = upd.get("message") or {}
                text = (msg.get("text") or "").strip()
                chat_id = str((msg.get("chat") or {}).get("id", ""))
                if not text or not chat_id:
                    continue
                cmd = text.split()[0].split("@")[0].lower()
                if cmd in ("/id", "/start") and chat_id not in ids:
                    self.reply(chat_id, f"Mã chat của bạn: {chat_id}\n"
                                        "Hãy thêm mã này vào trang cấu hình để nhận cảnh báo.")
                    continue
                if chat_id not in ids:
                    continue  # người lạ: không trả lời
                try:
                    answer, jpeg = self.handle_command(text)
                except Exception as e:
                    log.exception("Lỗi xử lý lệnh")
                    answer, jpeg = f"Lỗi: {e}", None
                self.reply(chat_id, answer, jpeg)
