"""Phân tích hình bằng AI: đếm người trong vùng, đếm xe qua vạch, gửi cảnh báo."""
import logging
import os
import threading
import time
import unicodedata
from datetime import datetime

import cv2

from . import hinhhoc
from .camera import FrameGrabber
from .cauhinh import CLASS_NAMES, DATA_DIR, OBJECT_CLASSES

log = logging.getLogger(__name__)

COLORS = {"nguoi": (0, 200, 255), "xe_may": (0, 255, 0), "o_to": (255, 160, 0), "xe_dap": (255, 0, 255)}
OBJECT_LABELS = {"nguoi": "người", "xe_may": "xe máy", "o_to": "ô tô", "xe_dap": "xe đạp"}
OFFLINE_ALERT_AFTER = 120  # giây mất hình thì báo
INFER_LOCK = threading.Lock()  # chạy AI lần lượt để không quá tải CPU


def ascii_text(text):
    """cv2.putText không vẽ được dấu tiếng Việt, nên bỏ dấu khi vẽ lên ảnh."""
    text = text.replace("đ", "d").replace("Đ", "D")
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


def in_schedule(schedule, now=None):
    """schedule = {"from": "22:00", "to": "06:00"}; để trống = luôn bật."""
    start, end = (schedule or {}).get("from") or "", (schedule or {}).get("to") or ""
    if not start or not end:
        return True
    now = (now or datetime.now()).strftime("%H:%M")
    if start <= end:
        return start <= now < end
    return now >= start or now < end  # qua nửa đêm


class CameraWorker:
    def __init__(self, cam_id, config, db, bot):
        self.cam_id = cam_id
        self.config = config
        self.db = db
        self.bot = bot
        self.cam = config.camera(cam_id)
        self.cfg_version = config.version
        self.grabber = FrameGrabber(self.cam["source"])
        self.model = None
        self.annotated = None  # ảnh đã vẽ khung, dùng cho web/Telegram
        self.zone_counts = {}  # tên vùng -> số đối tượng hiện tại
        self.zone_hits = {}  # tên vùng -> số lần liên tiếp thấy có đối tượng
        self.zone_last_alert = {}
        self.tracks = {}  # track_id -> (điểm cuối, thời điểm)
        self.counted = set()  # (track_id, tên vạch) đã đếm
        self.offline_notified = False
        self.last_error = ""
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self.thread = threading.Thread(target=self._run, daemon=True, name=f"cam-{cam_id}")
        self.thread.start()

    # ------------------------------------------------------------------
    def stop(self):
        self._stop.set()
        self.grabber.stop()

    def _load_model(self):
        from ultralytics import YOLO  # nạp chậm để web vẫn chạy khi đang tải mô hình

        ai = self.config.get()["ai"]
        name = ai["model"]
        path = name if os.path.isabs(name) else os.path.join(DATA_DIR, name)
        os.makedirs(DATA_DIR, exist_ok=True)
        if not os.path.exists(path):
            # Lần đầu: Ultralytics tự tải mô hình về thư mục hiện tại, rồi ta chuyển vào du-lieu/
            model = YOLO(name)
            if os.path.exists(name):
                os.replace(name, path)
            return model
        return YOLO(path)

    def _refresh_config(self):
        if self.config.version == self.cfg_version:
            return
        self.cfg_version = self.config.version
        new = self.config.camera(self.cam_id)
        if new is None:
            return
        if new["source"] != self.cam["source"]:
            self.grabber.stop()
            self.grabber = FrameGrabber(new["source"])
        self.cam = new
        self.zone_counts.clear()
        self.zone_hits.clear()

    def _run(self):
        while not self._stop.is_set():
            ai = self.config.get()["ai"]
            fps = float(self.cam.get("fps") or ai.get("fps") or 2)
            t0 = time.time()
            try:
                self._refresh_config()
                self._check_online()
                frame, ftime = self.grabber.latest()
                if frame is not None and time.time() - ftime < 10:
                    if self.model is None:
                        self.model = self._load_model()
                    self._process(frame, ai)
                    self.last_error = ""
            except Exception as e:
                self.last_error = str(e)
                log.exception("Lỗi phân tích camera %s", self.cam_id)
                self._stop.wait(5)
            self._stop.wait(max(0.0, 1.0 / fps - (time.time() - t0)))

    # ------------------------------------------------------------------
    def _check_online(self):
        name = self.cam.get("name") or self.cam_id
        down_for = time.time() - self.grabber.last_ok
        if not self.grabber.online and down_for > OFFLINE_ALERT_AFTER and not self.offline_notified:
            self.offline_notified = True
            self.bot.notify(f"📵 Camera {name} mất hình hơn {int(down_for // 60)} phút.")
        elif self.grabber.online and self.offline_notified:
            self.offline_notified = False
            self.bot.notify(f"✅ Camera {name} đã có hình trở lại.")

    def _needed_classes(self):
        names = set()
        for z in self.cam["zones"]:
            names.update(z["objects"])
        for ln in self.cam["lines"]:
            names.update(ln["objects"])
        return sorted(OBJECT_CLASSES[n] for n in names if n in OBJECT_CLASSES) or [0]

    def _detect(self, frame, ai):
        h, w = frame.shape[:2]
        with INFER_LOCK:
            res = self.model.track(
                frame, persist=True, tracker="bytetrack.yaml", verbose=False,
                classes=self._needed_classes(), conf=float(ai["confidence"]), imgsz=int(ai["imgsz"]),
            )[0]
        dets = []
        if res.boxes is None:
            return dets
        ids = res.boxes.id.int().tolist() if res.boxes.id is not None else [None] * len(res.boxes)
        for xyxy, cls, tid in zip(res.boxes.xyxy.tolist(), res.boxes.cls.int().tolist(), ids):
            x1, y1, x2, y2 = xyxy
            dets.append({
                "obj": CLASS_NAMES.get(cls, str(cls)), "id": tid,
                "box": (x1 / w, y1 / h, x2 / w, y2 / h),
                "foot": ((x1 + x2) / 2 / w, y2 / h),  # điểm chạm đất
                "center": ((x1 + x2) / 2 / w, (y1 + y2) / 2 / h),
            })
        return dets

    def _process(self, frame, ai):
        dets = self._detect(frame, ai)
        now = time.time()
        name = self.cam.get("name") or self.cam_id

        # ---- Vùng giám sát ----
        alerts = []
        counts = {}
        for z in self.cam["zones"]:
            n = sum(1 for d in dets if d["obj"] in z["objects"]
                    and hinhhoc.point_in_polygon(*d["foot"], z["points"]))
            counts[z["name"]] = n
            hits = self.zone_hits.get(z["name"], 0) + 1 if n else 0
            self.zone_hits[z["name"]] = hits
            if (z["alert"] and hits >= 2 and in_schedule(z["schedule"])
                    and now - self.zone_last_alert.get(z["name"], 0) >= float(z["cooldown"])):
                self.zone_last_alert[z["name"]] = now
                alerts.append((z, n))
        with self._lock:
            self.zone_counts = counts

        # ---- Vạch đếm xe ----
        for d in dets:
            tid = d["id"]
            if tid is None:
                continue
            prev = self.tracks.get(tid)
            self.tracks[tid] = (d["center"], now)
            if not prev:
                continue
            for ln in self.cam["lines"]:
                if d["obj"] not in ln["objects"] or (tid, ln["name"]) in self.counted:
                    continue
                direction = hinhhoc.crossing_direction(prev[0], d["center"], ln["points"])
                if direction:
                    self.counted.add((tid, ln["name"]))
                    self.db.add_crossing(self.cam_id, ln["name"], d["obj"], direction)
                    log.info("%s / %s: %s %s", name, ln["name"], d["obj"], direction)
        # Quên các xe đã đi khỏi khung hình quá 30 giây
        old = [t for t, (_, ts) in self.tracks.items() if now - ts > 30]
        for t in old:
            del self.tracks[t]
        self.counted = {c for c in self.counted if c[0] in self.tracks}

        annotated = self._draw(frame, dets, counts)
        with self._lock:
            self.annotated = annotated

        for z, n in alerts:
            self._send_alert(name, z, n, annotated)

    def _send_alert(self, cam_name, zone, n, image):
        ts = datetime.now()
        folder = os.path.join(DATA_DIR, "anh", ts.strftime("%Y-%m-%d"))
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, f"{ts:%H%M%S}-{self.cam_id}.jpg")
        cv2.imwrite(path, image)
        objs = ", ".join(OBJECT_LABELS.get(o, o) for o in zone["objects"])
        text = f"⚠️ {cam_name} – {zone['name']}: phát hiện {n} {objs} lúc {ts:%H:%M %d/%m}"
        self.db.add_alert(self.cam_id, zone["name"], n, os.path.relpath(path, DATA_DIR).replace(os.sep, "/"))
        self.bot.notify(text, cv2.imencode(".jpg", image)[1].tobytes())

    # ------------------------------------------------------------------
    def _draw(self, frame, dets, counts):
        img = frame.copy()
        h, w = img.shape[:2]
        px = lambda p: (int(p[0] * w), int(p[1] * h))  # noqa: E731
        for z in self.cam["zones"]:
            pts = [px(p) for p in z["points"]]
            color = (0, 0, 255) if counts.get(z["name"]) else (255, 200, 0)
            for i in range(len(pts)):
                cv2.line(img, pts[i], pts[(i + 1) % len(pts)], color, 2)
            if pts:
                label = f"{ascii_text(z['name'])}: {counts.get(z['name'], 0)}"
                cv2.putText(img, label, (pts[0][0] + 4, pts[0][1] + 22),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        totals = self.db.crossing_totals()
        for ln in self.cam["lines"]:
            a, b = px(ln["points"][0]), px(ln["points"][1])
            cv2.line(img, a, b, (0, 255, 255), 3)
            mid = ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)
            dx, dy = b[0] - a[0], b[1] - a[1]
            norm = max((dx * dx + dy * dy) ** 0.5, 1)
            tip = (int(mid[0] - dy / norm * 40), int(mid[1] + dx / norm * 40))
            cv2.arrowedLine(img, mid, tip, (0, 255, 255), 2, tipLength=0.4)
            t = totals.get((self.cam_id, ln["name"]), {"vao": 0, "ra": 0})
            cv2.putText(img, f"Vao {t['vao']} / Ra {t['ra']}", (a[0], max(a[1] - 10, 20)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        for d in dets:
            x1, y1, x2, y2 = d["box"]
            color = COLORS.get(d["obj"], (255, 255, 255))
            cv2.rectangle(img, px((x1, y1)), px((x2, y2)), color, 2)
            label = ascii_text(OBJECT_LABELS.get(d["obj"], d["obj"]))
            if d["id"] is not None:
                label += f" #{d['id']}"
            cv2.putText(img, label, (int(x1 * w), max(int(y1 * h) - 5, 12)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
        cv2.putText(img, datetime.now().strftime("%d/%m/%Y %H:%M:%S"), (10, h - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        return img

    # ------------------------------------------------------------------
    def snapshot(self, annotated=True):
        with self._lock:
            img = self.annotated if annotated else None
        if img is None:
            img, _ = self.grabber.latest()
        return img

    def status(self):
        with self._lock:
            counts = dict(self.zone_counts)
        return {
            "id": self.cam_id, "name": self.cam.get("name") or self.cam_id,
            "online": self.grabber.online, "ai_ready": self.model is not None,
            "zones": counts, "error": self.last_error,
        }


class Manager:
    """Quản lý các camera đang chạy, đồng bộ theo cấu hình."""

    def __init__(self, config, db, bot_factory):
        self.config = config
        self.db = db
        self.workers = {}
        self.lock = threading.Lock()
        self.bot = bot_factory(self.handle_command)
        self.sync()

    def sync(self):
        with self.lock:
            wanted = {c["id"] for c in self.config.get()["cameras"] if c.get("enabled", True)}
            for cid in list(self.workers):
                if cid not in wanted:
                    self.workers.pop(cid).stop()
            for cid in wanted:
                if cid not in self.workers:
                    self.workers[cid] = CameraWorker(cid, self.config, self.db, self.bot)

    def worker(self, cam_id):
        return self.workers.get(cam_id)

    def status(self):
        totals = self.db.crossing_totals()
        cams = [w.status() for w in self.workers.values()]
        lines = [{"camera": c, "line": ln, **v} for (c, ln), v in totals.items()]
        return {"cameras": cams, "lines": lines}

    # ---- Lệnh Telegram ----
    def handle_command(self, text):
        parts = text.split()
        cmd = parts[0].split("@")[0].lower()
        if cmd == "/xe":
            totals = self.db.crossing_totals()
            if not totals:
                return "Hôm nay chưa có xe nào qua vạch đếm.", None
            names = {c["id"]: c.get("name") or c["id"] for c in self.config.get()["cameras"]}
            lines = [f"🏍 Xe hôm nay ({datetime.now():%d/%m}):"]
            for (cam, ln), v in totals.items():
                lines.append(f"• {names.get(cam, cam)} – {ln}: vào {v['vao']}, ra {v['ra']}, "
                             f"còn trong bãi {max(v['vao'] - v['ra'], 0)}")
            return "\n".join(lines), None
        if cmd == "/trangthai":
            out = ["📋 Trạng thái:"]
            for s in self.status()["cameras"]:
                icon = "🟢" if s["online"] else "🔴"
                zones = ", ".join(f"{z}: {n}" for z, n in s["zones"].items()) or "chưa có vùng"
                out.append(f"{icon} {s['name']} – {zones}")
            return "\n".join(out), None
        if cmd == "/anh":
            key = " ".join(parts[1:]).lower()
            cams = self.config.get()["cameras"]
            if not key:
                return ("Gõ /anh <tên camera>, ví dụ: /anh " + (cams[0]["id"] if cams else "cong")
                        + "\nCamera: " + ", ".join(c["id"] for c in cams)), None
            for c in cams:
                if key in (c["id"].lower(), (c.get("name") or "").lower()):
                    w = self.worker(c["id"])
                    img = w.snapshot() if w else None
                    if img is None:
                        return f"Camera {c.get('name')} chưa có hình.", None
                    return f"📷 {c.get('name')} lúc {datetime.now():%H:%M}", cv2.imencode(".jpg", img)[1].tobytes()
            return "Không tìm thấy camera này.", None
        return ("Các lệnh:\n/trangthai – số người trong từng vùng\n/xe – số xe vào/ra hôm nay\n"
                "/anh <camera> – chụp ảnh camera\n/id – xem mã chat"), None
