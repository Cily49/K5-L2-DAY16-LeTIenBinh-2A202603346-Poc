"""Bước 1 (bản cho dữ liệu YOLO data_v3_640): đọc nhãn YOLO segmentation và tạo metadata.csv
cùng định dạng với prepare_metadata.py, để search.py / app.py / eval_precision.py dùng lại được.

    python prepare_metadata_yolo.py --data path/to/data_v3_640 --out data/metadata.csv

Khác với BDD100K, bộ này KHÔNG có nhãn thời tiết / thời điểm cho từng ảnh. Script suy ra:
- `source`: video/nguồn thu, lấy từ tên file (dùng như cột `scene` để lọc).
- `timeofday`, `weather`: suy ra từ tên nguồn (ví dụ yt_hn_night -> night, yt_sg_rain -> rainy).
  Nguồn không ghi rõ thì timeofday ước lượng theo độ sáng trung bình, weather = "undefined".
  Đây là nhãn thô theo nguồn, không phải nhãn kiểm tra từng ảnh; ghi rõ trong báo cáo.
- Ảnh trùng byte-by-byte (các bản `_rep1`, `_rep2` nhân bản để train) chỉ giữ 1 bản.
"""
import argparse
import csv
import hashlib
import re
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

from prepare_metadata import person_near_car

# id lớp trong data.yaml -> tên cột đếm
CLASSES = {0: "car", 1: "bus", 2: "truck", 3: "other_vehicle", 4: "motor", 5: "motorcyclist",
           6: "bike", 7: "cyclist", 8: "person", 9: "traffic_sign", 10: "traffic_light"}
COUNT_COLS = list(CLASSES.values())

# (mẫu tên file, nhãn nguồn, timeofday, weather)
SOURCES = [
    (r"^yt_sg_rain", "saigon_rain", None, "rainy"),
    (r"^yt_hn_rush", "hanoi_rush_hour", None, "undefined"),
    (r"^yt_hn_day", "hanoi_day", "daytime", "clear"),
    (r"^yt_hn_night", "hanoi_night", "night", "undefined"),
    (r"^mem_night_hcm", "hcm_night", "night", "undefined"),
    (r"^mem_sunset", "sunset", "dawn/dusk", "undefined"),
    (r"^mem_thaibinh", "thaibinh", None, "undefined"),
    (r"^mem_dbp", "dienbienphu", None, "undefined"),
    (r"^mem_tanphu", "tanphu", None, "undefined"),
    (r"^sgn_", "sgn", None, "undefined"),
    (r"^cyclo", "xich_lo", None, "undefined"),
    (r"^ov_ba_gac", "ba_gac", None, "undefined"),
    (r"^ov_container", "container", None, "undefined"),
    (r"^ov_xe_lam", "xe_lam", None, "undefined"),
    (r"^ulhn_", "ulhn", None, "undefined"),
    (r"^vst_", "vst", None, "undefined"),  # ảnh đơn lẻ, không phải khung hình video liên tiếp
]
KEEP_ALL = {"xich_lo", "ba_gac", "xe_lam", "container"}  # nguồn hiếm, không lấy mẫu khi --frac < 1
NIGHT_LUMA = 55  # độ sáng trung bình (0-255) dưới ngưỡng này coi là ban đêm, chỉ dùng khi nguồn không ghi


def source_of(name):
    for pat, src, tod, wea in SOURCES:
        if re.search(pat, name):
            return src, tod, wea
    return "other", None, "undefined"


def read_boxes(txt, w, h):
    """Trả về list (lớp, box2d pixel) từ file YOLO polygon hoặc YOLO box."""
    out = []
    if not txt.exists():
        return out
    for line in txt.read_text().splitlines():
        p = line.split()
        if len(p) < 5:
            continue
        cls, v = int(p[0]), np.array(p[1:], dtype=float)
        if len(v) == 4:  # cx cy bw bh
            cx, cy, bw, bh = v
            x1, x2, y1, y2 = cx - bw / 2, cx + bw / 2, cy - bh / 2, cy + bh / 2
        else:  # polygon x1 y1 x2 y2 ...
            xs, ys = v[0::2], v[1::2]
            x1, x2, y1, y2 = xs.min(), xs.max(), ys.min(), ys.max()
        out.append((cls, {"x1": x1 * w, "y1": y1 * h, "x2": x2 * w, "y2": y2 * h}))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="Thư mục data_v3_640 (có images/ và labels/)")
    ap.add_argument("--out", default="data/metadata.csv")
    ap.add_argument("--min-person-h", type=float, default=30,
                    help="Chiều cao người tối thiểu (px) cho quy tắc người cạnh ô tô; ảnh ở đây cao 360 px. "
                         "Ban đầu đặt 10 px; sau khi xem top 12 của R01 thấy một nửa ảnh được gắn cờ có người "
                         "cao <= 26 px (quá xa để xác nhận), nên nâng lên 30 px trước khi chấm.")
    ap.add_argument("--frac", type=float, default=1.0,
                    help="Lấy tập con: tỉ lệ ảnh mỗi nguồn (ví dụ 0.15) để demo nhanh; nguồn hiếm giữ hết")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    root = Path(args.data)

    rows, seen, dup = [], set(), 0
    for img_path in sorted(root.glob("images/*/*.jpg")):
        digest = hashlib.md5(img_path.read_bytes()).hexdigest()
        if digest in seen:
            dup += 1
            continue
        seen.add(digest)
        split = img_path.parent.name
        img = Image.open(img_path)
        w, h = img.size
        luma = float(np.asarray(img.convert("L").resize((64, 36))).mean())
        boxes = read_boxes(root / "labels" / split / (img_path.stem + ".txt"), w, h)
        counts = Counter(CLASSES.get(c) for c, _ in boxes)
        persons = [b for c, b in boxes if CLASSES.get(c) == "person"]
        cars = [b for c, b in boxes if CLASSES.get(c) == "car"]

        src, tod, wea = source_of(img_path.name)
        row = {"name": img_path.name, "path": str(img_path.resolve()), "split": split, "source": src,
               "timeofday": tod or ("night" if luma < NIGHT_LUMA else "daytime"),
               "timeofday_from": "source" if tod else "brightness",
               "weather": wea, "scene": src, "brightness": round(luma, 1)}
        row.update({f"n_{c}": counts.get(c, 0) for c in COUNT_COLS})
        row["near_person_car"] = int(any(person_near_car(p, c, min_h=args.min_person_h)
                                         for p in persons for c in cars))
        rows.append(row)

    if args.frac < 1:
        import pandas as pd
        df = pd.DataFrame(rows)
        parts = [g if s in KEEP_ALL else g.sample(frac=args.frac, random_state=args.seed)
                 for s, g in df.groupby("source")]
        rows = pd.concat(parts).sort_values("name").to_dict("records")
        print(f"Lấy tập con: {args.frac:.0%} mỗi nguồn, giữ hết {sorted(KEEP_ALL)}")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)

    n = len(rows)
    print(f"Đã ghi {n} ảnh vào {out} (bỏ {dup} ảnh trùng byte-by-byte)")
    for col in ["source", "timeofday", "weather"]:
        print(f"\n{col}:")
        for k, v in Counter(r[col] for r in rows).most_common():
            print(f"  {k:<18} {v:>6}  ({v / n:6.1%})")
    print("\nTỉ lệ ảnh có ít nhất 1 vật thể:")
    for c in COUNT_COLS:
        k = sum(1 for r in rows if r[f"n_{c}"] > 0)
        print(f"  {c:<18} {k:>6}  ({k / n:6.1%})")
    k = sum(r["near_person_car"] for r in rows)
    print(f"\nẢnh có người cạnh ô tô (quy tắc 2D): {k} ({k / n:.1%})")


if __name__ == "__main__":
    main()
