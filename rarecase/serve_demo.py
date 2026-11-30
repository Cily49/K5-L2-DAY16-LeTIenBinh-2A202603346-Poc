"""Chạy demo HTML kèm ô "Tìm tự do": gõ câu tiếng Anh bất kỳ, CLIP tìm ngay trên máy (GPU nếu có).

    python serve_demo.py --demo demo_vn --index index_vn --metadata data_vn/metadata.csv
    # mở http://localhost:8765

Chỉ dùng thư viện chuẩn của Python cho phần server (không cần Gradio). Chỉ nghe ở 127.0.0.1.
API:
    GET /api/info                      các giá trị lọc có thể chọn
    GET /api/search?q=...&k=20&dedup=0.95&tiles=1&filters={json}
                                       kết quả của cả 3 cách metadata / clip / hybrid
    GET /api/img/<tên ảnh>             ảnh gốc của một ảnh có trong metadata
Kết quả tìm tự do chỉ để trình diễn, không đưa vào phần chấm Precision@K.
"""
import argparse
import json
import mimetypes
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from queue import Queue
from threading import Event, Thread
from urllib.parse import parse_qs, unquote, urlparse

import numpy as np

from search import Searcher

MODES = ["metadata", "clip", "hybrid"]
FILTER_KEYS = ["timeofday", "weather", "scene"]


# Gọi tokenizer/model của open_clip từ luồng phụ bị crash (access violation) với torch 2.14
# trên Windows, nên mọi lệnh tìm được đưa qua hàng đợi để luồng chính xử lý.
JOBS = Queue()


def run_search(S, q, filters, k, tiles, dedup):
    t0 = time.time()
    out = {"query": q, "n_pass": int(S.mask(filters).sum()), "n_images": len(S.df), "runs": {}}
    for mode in MODES:
        res = S.search(q, mode=mode, filters=filters, k=k, use_tiles=tiles, dedup=dedup)
        out["runs"][mode] = [{
            "name": r.name, "score": None if np.isnan(r.score) else float(r.score),
            "source": str(getattr(r, "source", "")), "tod": str(r.timeofday), "weather": str(r.weather),
        } for r in res.itertuples()]
    out["ms"] = round((time.time() - t0) * 1000)
    return out


class Handler(SimpleHTTPRequestHandler):
    S = None

    def log_message(self, fmt, *args):  # gọn log: chỉ in lệnh API
        if self.path.startswith("/api/search"):
            print(f"[search] {unquote(self.path)[:160]}")

    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/info":
            return self.info()
        if url.path == "/api/search":
            return self.search(parse_qs(url.query))
        if url.path.startswith("/api/img/"):
            return self.image(unquote(url.path[len("/api/img/"):]))
        return super().do_GET()

    def info(self):
        S = self.S
        count_cols = [c[2:] for c in S.df.columns if c.startswith("n_")]
        self.send_json({
            "n_images": len(S.df),
            "options": {k: sorted(S.df[k].dropna().astype(str).unique().tolist()) for k in FILTER_KEYS},
            "count_cols": count_cols,
            "has_near": "near_person_car" in S.df.columns,
            "tiles": bool(S.info.get("tiles")),
            "model": f"{S.info.get('model')} / {Path(str(S.info.get('pretrained'))).name}",
        })

    def search(self, qs):
        S = self.S
        q = (qs.get("q") or [""])[0].strip()
        try:
            k = max(1, min(int((qs.get("k") or ["20"])[0]), 100))
            dedup = float((qs.get("dedup") or ["0"])[0]) or None
            tiles = (qs.get("tiles") or ["1"])[0] == "1"
            filters = json.loads((qs.get("filters") or ["{}"])[0])
            assert isinstance(filters, dict)
            filters = {key: v for key, v in filters.items()
                       if key in FILTER_KEYS or key == "near_person_car"
                       or (key.startswith("min_") and f"n_{key[4:]}" in S.df.columns)}
        except (ValueError, AssertionError):
            return self.send_json({"error": "Tham số không hợp lệ"}, 400)
        if not q:
            return self.send_json({"error": "Nhập câu truy vấn tiếng Anh"}, 400)
        job = {"args": (q, filters, k, tiles, dedup), "done": Event()}
        JOBS.put(job)  # model chạy ở luồng chính (xem main), luồng HTTP chỉ chờ kết quả
        job["done"].wait()
        if "error" in job:
            return self.send_json({"error": job["error"]}, 500)
        self.send_json(job["out"])

    def image(self, name):
        S = self.S
        if name not in S.path_of:  # chỉ trả ảnh có trong metadata, không đọc đường dẫn tuỳ ý
            return self.send_error(404)
        data = Path(S.path_of[name]).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(name)[0] or "image/jpeg")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "max-age=86400")
        self.end_headers()
        self.wfile.write(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", default="demo_vn", help="Thư mục chứa index.html do export_html.py tạo")
    ap.add_argument("--index", default="index_vn")
    ap.add_argument("--metadata", default="data_vn/metadata.csv")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()

    S = Searcher(args.index, args.metadata)
    S.path_of = dict(zip(S.df["name"], S.df["path"]))
    t0 = time.time()
    S.encode_text("warm up")  # nạp model trước để lần tìm đầu không chậm
    print(f"Đã nạp {len(S.df)} ảnh và model CLIP trên {S.device} trong {time.time() - t0:.0f}s")

    Handler.S = S
    server = ThreadingHTTPServer(("127.0.0.1", args.port), partial(Handler, directory=args.demo))
    Thread(target=server.serve_forever, daemon=True).start()
    print(f"Mở http://localhost:{args.port}  (Ctrl+C để dừng)", flush=True)
    try:
        while True:
            job = JOBS.get()
            try:
                job["out"] = run_search(S, *job["args"])
            except Exception as e:  # trả lỗi cho trình duyệt thay vì làm chết server
                job["error"] = f"{type(e).__name__}: {e}"
            job["done"].set()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
