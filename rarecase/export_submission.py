"""Bước 7: chuyển kết quả chấm sang các tệp nộp bài đề B (ở thư mục gốc repo).

    python export_submission.py --judge demo_vn/judge.csv --runs demo_vn/runs.csv \
        --metadata data_vn/metadata.csv --queries queries_vn.csv --query R01 \
        --baseline metadata --proposed hybrid --k 20

- evidence/selected.csv : method (baseline/proposed), rank, sample_id, verified, reference.
  Chỉ ghi các dòng ĐÃ chấm; dòng chưa chấm bị bỏ và được báo ra để ghi vào báo cáo.
- data_manifest.csv     : một dòng cho mỗi mẫu trong selected.csv. Các cột quyền sử dụng
  (license_ref, source_url, rights_checked_...) để trống / "review" cho nhóm tự điền.
- submission.json       : điền mục protocol từ cấu hình đã chạy. Không đổi group_id, status.
In ra precision@K (tử số / mẫu số), số nhóm cảnh và một ví dụ sai.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

import pandas as pd

MODE_NAME = {"metadata": "Lọc theo nhãn có sẵn (metadata), xếp ngẫu nhiên trong ảnh qua lọc",
             "clip": "Chỉ CLIP: xếp hạng toàn kho theo độ giống câu mô tả",
             "hybrid": "Lọc metadata + xếp hạng bằng CLIP (cắt ô 2x2, viền vuông)"}
VIDEO_SOURCES = {"saigon_rain", "hanoi_rush_hour", "hanoi_day", "hanoi_night", "hcm_night", "sunset",
                 "thaibinh", "dienbienphu", "tanphu"}


def scene_group(row):
    """Mã cảnh/chuyến để gom mẫu liên quan: video nguồn; ảnh đơn lẻ -> unknown."""
    if row["source"] in VIDEO_SOURCES:
        return row["source"]
    m = re.match(r"ulhn_(TD-HD-\d+)_", row["name"])
    return f"ulhn_{m.group(1)}" if m else "unknown"


def md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge", required=True, help="judge.csv xuất từ demo HTML hoặc judge_app.py")
    ap.add_argument("--runs", required=True)
    ap.add_argument("--metadata", required=True)
    ap.add_argument("--queries", default="queries_vn.csv")
    ap.add_argument("--query", required=True, help="id truy vấn dùng làm tình huống nộp bài, ví dụ R01")
    ap.add_argument("--baseline", default="metadata")
    ap.add_argument("--proposed", default="hybrid")
    ap.add_argument("--k", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0, help="seed của baseline metadata khi xuất kết quả")
    ap.add_argument("--repo", default="..", help="Thư mục gốc repo nộp bài")
    ap.add_argument("--source-name", default="data_v3_640")
    ap.add_argument("--pool-name", default="")
    ap.add_argument("--rights-status", default="review", choices=["allowed", "review", "blocked"])
    ap.add_argument("--license-ref", default="")
    ap.add_argument("--rights-checked-on", default="")
    ap.add_argument("--rights-checked-by", default="")
    ap.add_argument("--group-id", default="", help="Mã nhóm học viên, ghi vào submission.json nếu có")
    ap.add_argument("--status", default="", choices=["", "draft", "partial", "completed"])
    ap.add_argument("--split-rule", default="", help="Ghi đè mô tả cách chốt kho trong submission.json")
    args = ap.parse_args()

    repo = Path(args.repo)
    q = pd.read_csv(args.queries).set_index("id").loc[args.query]
    runs = pd.read_csv(args.runs)
    runs = runs[(runs["query_id"] == args.query) & (runs["rank"] <= args.k)]
    judge = pd.read_csv(args.judge)
    judge = judge[judge["query_id"] == args.query].dropna(subset=["relevant"])
    rel = dict(zip(judge["name"], judge["relevant"].astype(int)))
    reasons = judge["reason"] if "reason" in judge.columns else pd.Series("", index=judge.index)
    reason = dict(zip(judge["name"], reasons.astype("string").fillna("")))
    meta = pd.read_csv(args.metadata).set_index("name")

    sel_rows, report, missing, names = [], {}, {}, []
    for method, mode in (("baseline", args.baseline), ("proposed", args.proposed)):
        r = runs[runs["mode"] == mode].sort_values("rank")
        if r.empty:
            raise SystemExit(f"Không có kết quả của cách '{mode}' cho {args.query} trong {args.runs}")
        tp, wrong, groups = 0, None, set()
        missing[method] = 0
        for x in r.itertuples():
            if x.name not in rel:
                missing[method] += 1
                continue
            v = rel[x.name]
            tp += v
            m = meta.loc[x.name]
            groups.add(scene_group({"source": m["source"], "name": x.name}))
            if not v and wrong is None:
                wrong = (x.rank, x.name, reason.get(x.name, ""))
            sel_rows.append({"method": method, "rank": int(x.rank), "name": x.name,
                             "verified": "true" if v else "false", "reference": "README.md#đối-chứng-và-kết-quả"})
            names.append(x.name)
        report[method] = (mode, tp, len(r), groups, wrong)

    ids = {n: "img_" + md5(meta.loc[n, "path"])[:12] for n in dict.fromkeys(names)}
    sel = pd.DataFrame(sel_rows)
    sel.insert(2, "sample_id", sel.pop("name").map(ids))
    (repo / "evidence").mkdir(exist_ok=True)
    sel.to_csv(repo / "evidence" / "selected.csv", index=False, encoding="utf-8")

    man = []
    for n, sid in ids.items():
        m = meta.loc[n]
        man.append({"sample_id": sid, "source_name": args.source_name, "source_url": "",
                    "source_version": "data_v3_640", "source_item_id": n, "access_date": "",
                    "license_ref": args.license_ref, "rights_status": args.rights_status, "approved_use": "lab",
                    "rights_checked_on": args.rights_checked_on, "rights_checked_by": args.rights_checked_by,
                    "share_allowed": "no",
                    "transformations": "none", "checksum": "md5:" + md5(m["path"]), "role": "pool",
                    "group_id": scene_group({"source": m["source"], "name": n})})
    pd.DataFrame(man).to_csv(repo / "data_manifest.csv", index=False, encoding="utf-8")

    sub_path = repo / "submission.json"
    sub = json.loads(sub_path.read_text(encoding="utf-8"))
    n_pool = len(meta)
    sub["protocol"].update({
        "pool": args.pool_name or f"{args.source_name}-subset-{n_pool}",
        "evaluation_unit": "image",
        "baseline": {"name": MODE_NAME[args.baseline], "seed": args.seed if args.baseline == "metadata" else None},
        "proposed": {"name": MODE_NAME[args.proposed], "seed": args.seed if args.proposed == "metadata" else None},
        "split_rule": args.split_rule or (
            f"Chốt kho {n_pool} ảnh trước khi tìm (bỏ ảnh trùng byte-by-byte; nếu dùng --frac thì lấy tỉ lệ đó mỗi "
            "nguồn với seed cố định và giữ hết ảnh xích lô/ba gác/xe lam/container). Cả hai cách tìm trên cùng kho, "
            "cùng K, cùng ngưỡng bỏ ảnh gần trùng (cosine > 0.95)."),
        "verification_rule": q["definition"],
        "k": args.k,
        "scenario": f"{q['text_vi']} (truy vấn: \"{q['text_en']}\")",
    })
    if args.group_id:
        sub["group_id"] = args.group_id
    if args.status:
        sub["status"] = args.status
    sub_path.write_text(json.dumps(sub, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Tình huống {args.query}: {q['text_vi']}\n")
    for method, (mode, tp, n_ret, groups, wrong) in report.items():
        print(f"{method:<9} ({mode}): precision@{args.k} = {tp}/{args.k} = {tp / args.k:.0%}"
              f" · trả về {n_ret} ảnh · {len(groups)} nhóm cảnh · chưa chấm {missing[method]}")
        if wrong:
            print(f"   ví dụ sai: hạng {wrong[0]}, {wrong[1]} ({wrong[2] or 'chưa ghi lý do'})")
    print(f"\nĐã ghi {repo / 'evidence/selected.csv'} ({len(sel)} dòng), {repo / 'data_manifest.csv'} "
          f"({len(man)} mẫu), cập nhật protocol trong {sub_path}.")
    print("Còn phải tự điền: group_id và status trong submission.json; source_url, license_ref, access_date, "
          "rights_checked_on/by trong data_manifest.csv; phần báo cáo trong README.md.")


if __name__ == "__main__":
    main()
