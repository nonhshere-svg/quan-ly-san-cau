"""Đọc / ghi file cấu hình cau-hinh.yaml (an toàn khi nhiều luồng cùng dùng)."""
import copy
import os
import re
import shutil
import threading

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.environ.get("GIAMSAT_CONFIG", os.path.join(ROOT, "cau-hinh.yaml"))
SAMPLE_PATH = os.path.join(ROOT, "cau-hinh.mau.yaml")
DATA_DIR = os.environ.get("GIAMSAT_DATA", os.path.join(ROOT, "du-lieu"))

# Tên loại vật thể (tiếng Việt) -> mã lớp COCO của YOLO
OBJECT_CLASSES = {"nguoi": 0, "xe_dap": 1, "o_to": 2, "xe_may": 3}
CLASS_NAMES = {v: k for k, v in OBJECT_CLASSES.items()}

DEFAULTS = {
    "telegram": {"token": "", "chat_ids": []},
    "ai": {"model": "yolov8n.pt", "confidence": 0.4, "imgsz": 640, "fps": 2},
    "web": {"host": "127.0.0.1", "port": 8080, "password": ""},
    "cameras": [],
}


def _merge(base, extra):
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def slugify(text):
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text or "").strip("-").lower()
    return text or "camera"


class Config:
    def __init__(self, path=CONFIG_PATH):
        self.path = path
        self.lock = threading.RLock()
        if not os.path.exists(path) and os.path.exists(SAMPLE_PATH):
            shutil.copy(SAMPLE_PATH, path)
        self.data = self._load()
        self.version = 0  # tăng mỗi lần lưu, để các luồng biết cấu hình đổi

    def _load(self):
        raw = {}
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                raw = yaml.safe_load(f) or {}
        data = _merge(DEFAULTS, raw)
        for cam in data["cameras"]:
            cam.setdefault("enabled", True)
            cam.setdefault("zones", [])
            cam.setdefault("lines", [])
            for z in cam["zones"]:
                z.setdefault("objects", ["nguoi"])
                z.setdefault("alert", True)
                z.setdefault("cooldown", 300)
                z.setdefault("schedule", {"from": "", "to": ""})
            for ln in cam["lines"]:
                ln.setdefault("objects", ["xe_may"])
        return data

    def get(self):
        with self.lock:
            return copy.deepcopy(self.data)

    def camera(self, cam_id):
        with self.lock:
            for cam in self.data["cameras"]:
                if cam["id"] == cam_id:
                    return copy.deepcopy(cam)
        return None

    def update(self, fn):
        """Gọi fn(data) để sửa cấu hình rồi lưu xuống file."""
        with self.lock:
            fn(self.data)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                yaml.safe_dump(self.data, f, allow_unicode=True, sort_keys=False)
            os.replace(tmp, self.path)
            self.data = self._load()
            self.version += 1
