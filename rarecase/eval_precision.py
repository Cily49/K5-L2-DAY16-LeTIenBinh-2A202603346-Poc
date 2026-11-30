"""Bước 5: đánh giá Precision@K cho 3 cách tìm.

1) Xuất danh sách ảnh cần chấm (trộn kết quả của 3 cách, chấm "mù" không biết ảnh từ cách nào):
    python eval_precision.py export --queries queries.csv --index index --metadata data/metadata.csv --core

   --core chỉ lấy các truy vấn có core=1 trong queries.csv (bộ rút gọn cho buổi lab 120 phút).
   --ids R01,R02 chọn đúng các truy vấn muốn chạy.
   Tạo ra eval/runs.csv (thứ hạng của từng cách) và eval/judge.csv (mỗi cặp truy vấn-ảnh một dòng,
   kèm định nghĩa ĐÚNG/SAI, cột relevant để trống).

2) Chấm: dùng judge_app.py (có chọn lý do sai), hoặc điền tay cột relevant/reason trong eval/judge.csv.

3) Tính điểm:
    python eval_precision.py score
   In bảng P@5 / P@10 / P@20 theo nhóm truy vấn và cách tìm, số truy vấn trả về ít hơn K ảnh,
   và thống kê lý do sai theo từng cách. Lưu eval/results.csv, eval/errors.csv.

4) (Tuỳ chọn) Độ đồng thuận giữa 2 người chấm:
    python eval_precision.py agree eval/judge_A.csv eval/judge_B.csv
"""
import argparse
import json
from pathlib import Path

import pandas as pd

MODES = ["metadata", "clip", "hybrid"]
KS = [5, 10, 20]


def show(df):
    try:
        print(df.to_markdown())
    except ImportError:  # thiếu gói tabulate
        print(df.to_string())


def select_queries(q, args):
    if args.ids:
        ids = [s.strip() for s in args.ids.split(",") if s.strip()]
        q = q[q["id"].isin(ids)]
    elif args.core:
        q = q[q["core"] == 1]
    if q.empty:
        raise SystemExit("Không có truy vấn nào được chọn.")
    return q


def export(args):
    from search import Searcher
    S = Searcher(args.index, args.metadata)
    q = select_queries(pd.read_csv(args.queries), args)
    runs = []
    for row in q.itertuples():
        filters = json.loads(row.filters) if isinstance(row.filters, str) and row.filters.strip() else {}
        for mode in MODES:
            res = S.search(row.text_en, mode=mode, filters=filters, k=max(KS),
                           use_tiles=not args.no_tiles, seed=args.seed, dedup=args.dedup)
            for r in res.itertuples():
                runs.append({"query_id": row.id, "group": row.group, "mode": mode,
                             "rank": r.rank, "name": r.name, "path": r.path, "score": r.score})
    runs = pd.DataFrame(runs)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    runs.drop(columns="path").to_csv(out / "runs.csv", index=False)

    judge = (runs[["query_id", "name", "path"]].drop_duplicates()
             .merge(q[["id", "text_vi", "text_en", "definition"]], left_on="query_id", right_on="id")
             .drop(columns="id"))
    judge = judge.sample(frac=1, random_state=0).sort_values("query_id", kind="stable")  # trộn để chấm mù
    judge["relevant"] = ""
    judge["reason"] = ""
    judge["note"] = ""
    judge.to_csv(out / "judge.csv", index=False)
    print(f"{len(q)} truy vấn x {len(MODES)} cách -> {len(judge)} cặp truy vấn-ảnh cần chấm, lưu ở {out}/")
    short = runs.groupby(["query_id", "mode"]).size()
    short = short[short < max(KS)]
    if len(short):
        print("Các truy vấn trả về ít hơn K ảnh (thường do bộ lọc quá hẹp):")
        print(short.to_string())


def score(args):
    out = Path(args.out)
    runs = pd.read_csv(out / "runs.csv")
    judge = pd.read_csv(out / args.judge)
    if "reason" not in judge.columns:
        judge["reason"] = ""
    todo = judge["relevant"].isna().sum()
    if todo:
        print(f"Cảnh báo: còn {todo} ảnh chưa chấm, tạm tính là sai (0).")
    judge["relevant"] = judge["relevant"].fillna(0).astype(int)
    m = runs.merge(judge[["query_id", "name", "relevant", "reason"]], on=["query_id", "name"], how="left")

    rows = []
    for (qid, grp, mode), g in m.groupby(["query_id", "group", "mode"]):
        g = g.sort_values("rank")
        rec = {"query_id": qid, "group": grp, "mode": mode, "n_returned": len(g)}
        for k in KS:
            rec[f"P@{k}"] = g["relevant"].head(k).sum() / k  # chia cho k kể cả khi trả về ít hơn k ảnh
        rows.append(rec)
    per_q = pd.DataFrame(rows)
    per_q.to_csv(out / "results_per_query.csv", index=False)

    cols = [f"P@{k}" for k in KS]
    summary = per_q.groupby(["group", "mode"])[cols].mean().round(3)
    overall = per_q.groupby("mode")[cols].mean().round(3)
    overall.index = pd.MultiIndex.from_product([["Tất cả"], overall.index], names=["group", "mode"])
    table = pd.concat([summary, overall])
    table.to_csv(out / "results.csv")
    show(table)

    short = per_q[per_q["n_returned"] < max(KS)]
    if len(short):
        print(f"\nTruy vấn trả về ít hơn {max(KS)} ảnh (P@K vẫn chia cho K):")
        print(short[["query_id", "mode", "n_returned"]].to_string(index=False))

    # Phân tích lỗi: lý do sai trong top-K lớn nhất của từng cách
    wrong = m[(m["relevant"] == 0) & (m["rank"] <= max(KS))].copy()
    wrong["reason"] = wrong["reason"].fillna("").replace("", "(chưa ghi lý do)")
    errors = wrong.groupby(["mode", "reason"]).size().unstack("mode", fill_value=0)
    errors.to_csv(out / "errors.csv")
    print(f"\nLý do sai trong top {max(KS)} theo cách tìm:")
    show(errors)


def agree(args):
    key = ["query_id", "name"]
    a = pd.read_csv(args.a).dropna(subset=["relevant"])
    b = pd.read_csv(args.b).dropna(subset=["relevant"])
    m = a[key + ["relevant"]].merge(b[key + ["relevant"]], on=key, suffixes=("_a", "_b"))
    if m.empty:
        raise SystemExit("Hai file không có ảnh nào cùng được chấm.")
    x, y = m["relevant_a"].astype(int), m["relevant_b"].astype(int)
    po = (x == y).mean()
    pe = x.mean() * y.mean() + (1 - x.mean()) * (1 - y.mean())
    kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0
    print(f"{len(m)} ảnh chấm chung · đồng ý {po:.1%} · Cohen's kappa {kappa:.3f}")
    diff = m[x != y]
    if len(diff):
        diff.to_csv(Path(args.a).with_name("disagree.csv"), index=False)
        print(f"{len(diff)} ảnh lệch, lưu ở disagree.csv để thảo luận lại định nghĩa.")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("--queries", default="queries.csv")
    e.add_argument("--index", default="index")
    e.add_argument("--metadata", default="data/metadata.csv")
    e.add_argument("--out", default="eval")
    e.add_argument("--no-tiles", action="store_true")
    e.add_argument("--core", action="store_true", help="Chỉ chạy truy vấn có core=1")
    e.add_argument("--ids", default="", help="Danh sách id, ví dụ R01,R02,B04")
    e.add_argument("--seed", type=int, default=0, help="Seed xếp ngẫu nhiên của baseline metadata")
    e.add_argument("--dedup", type=float, default=None,
                   help="Bỏ ảnh gần trùng có cosine > ngưỡng này (ví dụ 0.95), áp dụng cho cả 3 cách")
    s = sub.add_parser("score")
    s.add_argument("--out", default="eval")
    s.add_argument("--judge", default="judge.csv", help="Tên file chấm trong thư mục --out")
    g = sub.add_parser("agree")
    g.add_argument("a")
    g.add_argument("b")
    args = ap.parse_args()
    {"export": export, "score": score, "agree": agree}[args.cmd](args)


if __name__ == "__main__":
    main()
