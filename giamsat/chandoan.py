"""Chẩn đoán kết nối camera và quét tìm camera trong mạng nội bộ."""
import hashlib
import re
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote, urlparse

import cv2

RTSP_PORT = 554


def _rtsp_request(host, port, method, uri, cseq, auth=None, timeout=4):
    lines = [f"{method} {uri} RTSP/1.0", f"CSeq: {cseq}", "User-Agent: giamsat"]
    if method == "DESCRIBE":
        lines.append("Accept: application/sdp")
    if auth:
        lines.append(f"Authorization: {auth}")
    data = ("\r\n".join(lines) + "\r\n\r\n").encode()
    with socket.create_connection((host, port), timeout=timeout) as s:
        s.settimeout(timeout)
        s.sendall(data)
        buf = b""
        while b"\r\n\r\n" not in buf and len(buf) < 65536:
            chunk = s.recv(4096)
            if not chunk:
                break
            buf += chunk
    head = buf.split(b"\r\n\r\n", 1)[0].decode(errors="replace")
    status = re.match(r"RTSP/1\.\d (\d{3})", head)
    headers = {}
    for line in head.split("\r\n")[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            headers.setdefault(k.strip().lower(), v.strip())
    return (int(status.group(1)) if status else 0), headers


def _auth_header(challenge, user, password, method, uri):
    if challenge.lower().startswith("digest"):
        params = dict(re.findall(r'(\w+)="?([^",]*)"?', challenge))
        realm, nonce = params.get("realm", ""), params.get("nonce", "")
        ha1 = hashlib.md5(f"{user}:{realm}:{password}".encode()).hexdigest()
        ha2 = hashlib.md5(f"{method}:{uri}".encode()).hexdigest()
        resp = hashlib.md5(f"{ha1}:{nonce}:{ha2}".encode()).hexdigest()
        return (f'Digest username="{user}", realm="{realm}", nonce="{nonce}", '
                f'uri="{uri}", response="{resp}"')
    import base64
    return "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()


def diagnose(source):
    """Trả về danh sách bước kiểm tra [{ok, text}] và kết luận."""
    steps = []

    def add(ok, text):
        steps.append({"ok": ok, "text": text})

    u = urlparse(source.strip())
    if u.scheme.lower() != "rtsp" or not u.hostname:
        add(False, "Địa chỉ phải có dạng rtsp://admin:MAXACMINH@IP:554/h264/ch1/main/av_stream")
        return {"steps": steps, "ok": False}
    host, port = u.hostname, u.port or RTSP_PORT
    user, password = unquote(u.username or ""), unquote(u.password or "")
    uri = f"rtsp://{host}:{port}{u.path or '/'}"

    # 1. Mạng
    try:
        t = time.time()
        socket.create_connection((host, port), timeout=3).close()
        add(True, f"Kết nối được tới {host}:{port} ({int((time.time() - t) * 1000)} ms)")
    except socket.timeout:
        add(False, f"Không thấy thiết bị nào ở {host}. Sai IP, camera đang tắt, "
                   "hoặc máy tính này không cùng mạng với camera. Thử nút \"Tìm camera trong mạng\".")
        return {"steps": steps, "ok": False}
    except ConnectionRefusedError:
        add(False, f"Có thiết bị ở {host} nhưng cổng {port} đóng: camera chưa bật RTSP "
                   "(hoặc IP này không phải camera).")
        return {"steps": steps, "ok": False}
    except OSError as e:
        add(False, f"Không kết nối được {host}:{port} ({e}).")
        return {"steps": steps, "ok": False}

    # 2. Mật khẩu (mã xác minh)
    try:
        code, hdr = _rtsp_request(host, port, "DESCRIBE", uri, 1)
        if code == 401 and "www-authenticate" in hdr:
            auth = _auth_header(hdr["www-authenticate"], user, password, "DESCRIBE", uri)
            code, hdr = _rtsp_request(host, port, "DESCRIBE", uri, 2, auth)
        if code == 200:
            add(True, "Đăng nhập RTSP thành công (mã xác minh đúng).")
        elif code == 401:
            add(False, "Sai tên đăng nhập hoặc mã xác minh. Tên phải là admin, mật khẩu là "
                       "6 chữ IN HOA trên tem dưới đáy camera.")
            return {"steps": steps, "ok": False}
        elif code == 404:
            add(False, "Camera không có đường dẫn này. Thử đuôi /h264/ch1/sub/av_stream hoặc /H.264")
            return {"steps": steps, "ok": False}
        else:
            add(False, f"Camera trả lời mã {code or 'lạ'} – có thể không phải camera RTSP.")
            return {"steps": steps, "ok": False}
    except OSError as e:
        add(False, f"Camera không trả lời yêu cầu RTSP ({e}).")
        return {"steps": steps, "ok": False}

    # 3. Giải mã hình
    cap = cv2.VideoCapture(source)
    frame_ok = False
    t = time.time()
    while cap.isOpened() and time.time() - t < 8:
        ok, frame = cap.read()
        if ok and frame is not None and frame.size:
            frame_ok = True
            break
    cap.release()
    if frame_ok:
        h, w = frame.shape[:2]
        add(True, f"Nhận được hình {w}x{h}. Camera dùng được!")
    else:
        add(False, "Đăng nhập được nhưng không giải mã được hình. Gần như chắc chắn do "
                   "\"Mã hoá hình ảnh\" đang BẬT – nhờ chủ tài khoản EZVIZ tắt đi.")
    return {"steps": steps, "ok": frame_ok}


# ----------------------------------------------------------------------
def local_ipv4s():
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))  # không gửi gì, chỉ để biết card mạng chính
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            ips.add(ip)
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith(("127.", "169.254.")))


def _probe(ip):
    try:
        socket.create_connection((ip, RTSP_PORT), timeout=0.6).close()
    except OSError:
        return None
    server = ""
    try:
        _, hdr = _rtsp_request(ip, RTSP_PORT, "OPTIONS", f"rtsp://{ip}/", 1, timeout=2)
        server = hdr.get("server", "")
    except OSError:
        pass
    return {"ip": ip, "server": server}


def scan():
    """Quét các mạng /24 của máy này, tìm thiết bị mở cổng RTSP 554."""
    mine = local_ipv4s()
    targets = []
    for ip in mine:
        prefix = ip.rsplit(".", 1)[0]
        targets += [f"{prefix}.{i}" for i in range(1, 255) if f"{prefix}.{i}" != ip]
    with ThreadPoolExecutor(max_workers=128) as ex:
        found = [r for r in ex.map(_probe, targets) if r]
    return {"my_ips": mine, "cameras": found}
