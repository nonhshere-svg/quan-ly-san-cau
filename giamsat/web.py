"""Trang web cấu hình: thêm camera, vẽ vùng, kẻ vạch đếm xe, xem thống kê."""
import functools
import os

import cv2
from flask import Flask, Response, abort, jsonify, render_template, request, send_from_directory

from . import chandoan
from .cauhinh import DATA_DIR, OBJECT_CLASSES, slugify


def create_app(config, manager, db):
    app = Flask(__name__)

    def auth(fn):
        @functools.wraps(fn)
        def wrapper(*a, **kw):
            pw = config.get()["web"].get("password") or ""
            if pw:
                a_ = request.authorization
                if not a_ or a_.password != pw:
                    return Response("Cần mật khẩu", 401,
                                    {"WWW-Authenticate": 'Basic realm="Giam sat san cau"'})
            return fn(*a, **kw)
        return wrapper

    @app.get("/")
    @auth
    def index():
        return render_template("index.html")

    @app.get("/api/config")
    @auth
    def get_config():
        data = config.get()
        data["object_types"] = list(OBJECT_CLASSES)
        return jsonify(data)

    @app.put("/api/settings")
    @auth
    def save_settings():
        body = request.get_json(force=True)

        def fn(d):
            tg = body.get("telegram") or {}
            d["telegram"]["token"] = (tg.get("token") or "").strip()
            ids = tg.get("chat_ids") or []
            if isinstance(ids, str):
                ids = [x.strip() for x in ids.replace(";", ",").split(",")]
            d["telegram"]["chat_ids"] = [x for x in ids if x]
            for k in ("confidence", "fps", "imgsz"):
                if k in (body.get("ai") or {}):
                    d["ai"][k] = float(body["ai"][k]) if k != "imgsz" else int(body["ai"][k])
        config.update(fn)
        return jsonify(ok=True)

    @app.post("/api/cameras")
    @auth
    def save_camera():
        body = request.get_json(force=True)
        name = (body.get("name") or "").strip()
        source = (body.get("source") or "").strip()
        if not name or not source:
            abort(400, "Thiếu tên hoặc nguồn hình")
        cam_id = body.get("id") or slugify(name)

        def fn(d):
            for cam in d["cameras"]:
                if cam["id"] == cam_id:
                    cam.update(name=name, source=source, fps=body.get("fps") or None,
                               enabled=bool(body.get("enabled", True)))
                    return
            ids = {c["id"] for c in d["cameras"]}
            new_id, i = cam_id, 2
            while new_id in ids:
                new_id, i = f"{cam_id}-{i}", i + 1
            d["cameras"].append({"id": new_id, "name": name, "source": source,
                                 "fps": body.get("fps") or None, "enabled": True,
                                 "zones": [], "lines": []})
        config.update(fn)
        manager.sync()
        return jsonify(ok=True)

    @app.delete("/api/cameras/<cam_id>")
    @auth
    def delete_camera(cam_id):
        config.update(lambda d: d.__setitem__(
            "cameras", [c for c in d["cameras"] if c["id"] != cam_id]))
        manager.sync()
        return jsonify(ok=True)

    @app.put("/api/cameras/<cam_id>/geometry")
    @auth
    def save_geometry(cam_id):
        body = request.get_json(force=True)

        def fn(d):
            for cam in d["cameras"]:
                if cam["id"] == cam_id:
                    cam["zones"] = body.get("zones", [])
                    cam["lines"] = body.get("lines", [])
                    return
            abort(404)
        config.update(fn)
        return jsonify(ok=True)

    @app.get("/api/cameras/<cam_id>/snapshot.jpg")
    @auth
    def snapshot(cam_id):
        w = manager.worker(cam_id)
        img = w.snapshot(annotated=request.args.get("ve") == "1") if w else None
        if img is None:
            abort(404, "Chưa có hình")
        return Response(cv2.imencode(".jpg", img)[1].tobytes(), mimetype="image/jpeg",
                        headers={"Cache-Control": "no-store"})

    @app.get("/api/status")
    @auth
    def status():
        return jsonify(manager.status())

    @app.get("/api/stats")
    @auth
    def stats():
        day = request.args.get("ngay") or None
        return jsonify(hourly=db.crossing_hourly(day), alerts=db.recent_alerts())

    @app.post("/api/kiemtra")
    @auth
    def check_source():
        source = (request.get_json(force=True).get("source") or "").strip()
        return jsonify(chandoan.diagnose(source))

    @app.post("/api/quet")
    @auth
    def scan_network():
        return jsonify(chandoan.scan())

    @app.get("/anh/<path:path>")
    @auth
    def alert_image(path):
        return send_from_directory(os.path.join(DATA_DIR, "anh"), path)

    return app
