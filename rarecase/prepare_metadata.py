"""Bước 1: đọc file nhãn detection của BDD100K (JSON) và tạo metadata.csv.

Ví dụ:
    python prepare_metadata.py \
        --labels bdd100k/labels/det_20/det_val.json \
        --images bdd100k/images/100k/val \
        --out data/metadata.csv --limit 10000

File nhãn BDD100K là một list các frame, mỗi frame có dạng:
    {"name": "b1c66a42-6f7d68ca.jpg",
     "attributes": {"weather": "rainy", "timeofday": "night", "scene": "city street"},
     "labels": [{"category": "pedestrian", "box2d": {...}}, ...]}
"""
import argparse
import csv
import json
import random
from collections import Counter
from pathlib import Path

# Gộp tên class của bản 2018 và bản 2020 về một bộ tên chung
CAT_MAP = {
    "pedestrian": "person", "person": "person",
    "rider": "rider",
    "car": "car", "truck": "truck", "bus": "bus", "train": "train",
    "motorcycle": "motor", "motor": "motor",
    "bicycle": "bike", "bike": "bike",
    "traffic light": "traffic_light", "traffic sign": "traffic_sign",
}
COUNT_COLS = ["person", "rider", "car", "truck", "bus", "train", "motor", "bike",
              "traffic_light", "traffic_sign"]
ATTR_COLS = ["timeofday", "weather", "scene"]


def person_near_car(p, c, min_h=20, max_gap=0.5, max_foot=0.3):
    """Quy tắc không gian 2D cho "người ở cạnh ô tô" (p, c là box2d x1,y1,x2,y2).

    - Người đủ lớn (cao >= min_h px) để chấm được.
    - Khoảng hở ngang giữa 2 box <= max_gap x chiều cao người.
    - Chân người và đáy xe gần cùng một đường ngang (lệch <= max_foot x chiều cao xe),
      dùng như ước lượng thô "cùng độ sâu". Ảnh không có độ sâu thật nên quy tắc
      vẫn có thể nhận nhầm người ở xa nhưng chồng hình lên xe.
    """
    ph = p["y2"] - p["y1"]
    ch = c["y2"] - c["y1"]
    if ph < min_h or ch <= 0:
        return False
    gap = max(c["x1"] - p["x2"], p["x1"] - c["x2"], 0)
    return gap <= max_gap * ph and abs(p["y2"] - c["y2"]) <= max_foot * ch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", required=True, help="File JSON nhãn detection của BDD100K")
    ap.add_argument("--images", required=True, help="Thư mục chứa ảnh .jpg tương ứng")
    ap.add_argument("--out", default="data/metadata.csv")
    ap.add_argument("--limit", type=int, default=0, help="Lấy ngẫu nhiên N ảnh (0 = lấy hết)")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    with open(args.labels, encoding="utf-8") as f:
        frames = json.load(f)
    img_dir = Path(args.images)

    rows, missing = [], 0
    for fr in frames:
        path = img_dir / fr["name"]
        if not path.exists():
            missing += 1
            continue
        attrs = fr.get("attributes") or {}
        counts = Counter()
        boxes = {"person": [], "car": []}
        for lab in fr.get("labels") or []:
            cat = CAT_MAP.get(lab.get("category"))
            if cat and "box2d" in lab:
                counts[cat] += 1
                if cat in boxes:
                    boxes[cat].append(lab["box2d"])
        row = {"name": fr["name"], "path": str(path.resolve())}
        row.update({c: attrs.get(c, "undefined") for c in ATTR_COLS})
        row.update({f"n_{c}": counts.get(c, 0) for c in COUNT_COLS})
        row["near_person_car"] = int(any(person_near_car(p, c)
                                         for p in boxes["person"] for c in boxes["car"]))
        rows.append(row)

    if args.limit and args.limit < len(rows):
        random.Random(args.seed).shuffle(rows)
        rows = rows[: args.limit]
    rows.sort(key=lambda r: r["name"])

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print(f"Đã ghi {len(rows)} ảnh vào {out} (bỏ qua {missing} frame không tìm thấy ảnh)")
    n = len(rows)
    for col in ATTR_COLS:
        c = Counter(r[col] for r in rows)
        print(f"\n{col}:")
        for k, v in c.most_common():
            print(f"  {k:<15} {v:>6}  ({v / n:6.1%})")
    print("\nTỉ lệ ảnh có ít nhất 1 vật thể:")
    for col in COUNT_COLS:
        k = sum(1 for r in rows if r[f"n_{col}"] > 0)
        print(f"  {col:<15} {k:>6}  ({k / n:6.1%})")
    k = sum(r["near_person_car"] for r in rows)
    print(f"\nẢnh có người ở cạnh ô tô (quy tắc 2D): {k} ({k / n:.1%})")


if __name__ == "__main__":
    main()
