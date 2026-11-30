"""Công cụ chấm nhanh: hiện từng ảnh kèm câu truy vấn và định nghĩa ĐÚNG/SAI,
bấm Đúng / Sai, tự lưu vào eval/judge.csv. Khi bấm Sai thì chọn lý do sai để phân tích lỗi.

    python judge_app.py --file eval/judge.csv [--share]

Có thể chia file cho 2 người chấm độc lập (copy thành judge_A.csv, judge_B.csv)
rồi so độ đồng thuận bằng: python eval_precision.py agree eval/judge_A.csv eval/judge_B.csv
"""
import argparse

import gradio as gr
import pandas as pd

REASONS = [
    "Sai vật thể (không có vật cần tìm)",
    "Có vật nhưng sai quan hệ/vị trí",
    "Sai điều kiện (thời tiết/thời điểm/cảnh)",
    "Vật quá nhỏ/mờ, không xác nhận được",
    "Chỉ chồng hình 2D, thực tế ở xa nhau",
    "Khác",
]

ap = argparse.ArgumentParser()
ap.add_argument("--file", default="eval/judge.csv")
ap.add_argument("--share", action="store_true")
args = ap.parse_args()

df = pd.read_csv(args.file, dtype={"relevant": "Int64"})
for col in ("reason", "note"):
    if col not in df.columns:
        df[col] = ""
    df[col] = df[col].fillna("").astype(str)
if "definition" not in df.columns:
    df["definition"] = ""


def next_todo(start=0):
    todo = df.index[df["relevant"].isna() & (df.index >= start)]
    if len(todo) == 0:
        todo = df.index[df["relevant"].isna()]
    return int(todo[0]) if len(todo) else None


def view(i):
    done = int(df["relevant"].notna().sum())
    prog = f"Đã chấm {done}/{len(df)}"
    if i is None:
        return None, "### Xong! Đã chấm hết.", prog, i
    r = df.loc[i]
    text = f"### {r['text_vi']}\n*{r['text_en']}* · ảnh `{r['name']}`"
    if str(r["definition"]).strip():
        text += f"\n\n**Tiêu chí:** {r['definition']}"
    return r["path"], text, prog, i


def mark(i, v, reason="", note=""):
    if i is not None:
        df.loc[i, "relevant"] = v
        df.loc[i, "reason"] = reason if v == 0 else ""
        df.loc[i, "note"] = note or ""
        df.to_csv(args.file, index=False)
    return view(next_todo(0 if i is None else i + 1))


def mark_wrong(i, reason, note):
    if not reason:
        raise gr.Error("Chọn lý do sai trước khi bấm Sai.")
    return mark(i, 0, reason, note)


with gr.Blocks(title="Chấm Precision@K") as demo:
    cur = gr.State(next_todo())
    prog = gr.Markdown()
    title = gr.Markdown()
    img = gr.Image(type="filepath", height=480, interactive=False, show_label=False)
    with gr.Row():
        reason = gr.Dropdown(REASONS, label="Lý do sai (bắt buộc khi bấm Sai)", scale=2)
        note = gr.Textbox(label="Ghi chú (tuỳ chọn, dùng làm ví dụ trong báo cáo)", scale=3)
    with gr.Row():
        yes = gr.Button("Đúng (1)", variant="primary")
        no = gr.Button("Sai (0)", variant="stop")
        skip = gr.Button("Bỏ qua")
    outs = [img, title, prog, cur]
    clear = lambda: (None, "")  # noqa: E731
    yes.click(lambda i, n: mark(i, 1, "", n), [cur, note], outs).success(clear, None, [reason, note])
    no.click(mark_wrong, [cur, reason, note], outs).success(clear, None, [reason, note])
    skip.click(lambda i: view(next_todo(0 if i is None else i + 1)), cur, outs)
    demo.load(view, cur, outs)

demo.launch(share=args.share)
