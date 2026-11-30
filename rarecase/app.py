"""Bước 4: app demo bằng Gradio.

    python app.py --index index --metadata data/metadata.csv
Trên Colab, thêm --share để có link công khai tạm thời.
"""
import argparse
import tempfile

import gradio as gr

from search import Searcher

ap = argparse.ArgumentParser()
ap.add_argument("--index", default="index")
ap.add_argument("--metadata", default="data/metadata.csv")
ap.add_argument("--share", action="store_true")
args = ap.parse_args()

S = Searcher(args.index, args.metadata)
opts = {c: sorted(S.df[c].dropna().unique().tolist()) for c in ["timeofday", "weather", "scene"]}
HAS_NEAR = "near_person_car" in S.df.columns  # metadata cũ (trước khi thêm quy tắc) không có cột này
SHOW = ["rank", "score", "name", "timeofday", "weather", "scene", "n_person", "n_bike", "n_car"]
if HAS_NEAR:
    SHOW.append("near_person_car")


def run(query, mode, timeofday, weather, scene, min_person, min_car, min_bike, min_motor,
        min_truck, min_bus, near_person_car, use_tiles, k):
    if mode != "metadata" and not query.strip():
        raise gr.Error("Nhập câu truy vấn (tiếng Anh) trước khi tìm bằng CLIP.")
    filters = {"timeofday": timeofday, "weather": weather, "scene": scene,
               "min_person": min_person, "min_car": min_car, "min_bike": min_bike,
               "min_motor": min_motor, "min_truck": min_truck, "min_bus": min_bus}
    if near_person_car and HAS_NEAR:
        filters["near_person_car"] = [1]
    df = S.search(query, mode=mode, filters=filters, k=int(k), use_tiles=use_tiles)
    gallery = [(r.path, f"#{r.rank} · {r.score if r.score == r.score else '-'} · {r.timeofday}/{r.weather}")
               for r in df.itertuples()]
    # File CSV để đội điền cột relevant (1 = đúng, 0 = sai) khi chấm Precision@K
    exp = df[SHOW].copy()
    exp.insert(0, "query", query)
    exp.insert(1, "mode", mode)
    exp["relevant"] = ""
    tmp = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
    exp.to_csv(tmp.name, index=False)
    n_pass = int(S.mask(filters).sum()) if mode != "clip" else len(S.df)
    info = f"{n_pass} / {len(S.df)} ảnh qua bộ lọc · hiển thị top {len(df)}"
    return gallery, df[SHOW], tmp.name, info


with gr.Blocks(title="Rare-case Finder") as demo:
    gr.Markdown("## Rare-case Finder · BDD100K\nTìm ca hiếm bằng câu mô tả (CLIP) kết hợp lọc metadata.")
    with gr.Row():
        query = gr.Textbox(label="Câu truy vấn (tiếng Anh)", placeholder="a cyclist at night in the rain", scale=4)
        btn = gr.Button("Tìm", variant="primary", scale=1)
    gr.Examples(["a flooded road", "road construction with traffic cones", "a truck overloaded with cargo",
                 "a person wearing a raincoat", "strong headlight glare at night",
                 "a cyclist at night in the rain"], inputs=query)
    with gr.Row():
        with gr.Column(scale=1):
            mode = gr.Radio(["metadata", "clip", "hybrid"], value="hybrid", label="Cách tìm")
            timeofday = gr.Dropdown(opts["timeofday"], multiselect=True, label="Thời điểm")
            weather = gr.Dropdown(opts["weather"], multiselect=True, label="Thời tiết")
            scene = gr.Dropdown(opts["scene"], multiselect=True, label="Loại cảnh")
            min_person = gr.Slider(0, 10, 0, step=1, label="Số người đi bộ tối thiểu")
            min_car = gr.Slider(0, 10, 0, step=1, label="Số ô tô tối thiểu")
            min_bike = gr.Slider(0, 5, 0, step=1, label="Số xe đạp tối thiểu")
            min_motor = gr.Slider(0, 5, 0, step=1, label="Số xe máy tối thiểu")
            min_truck = gr.Slider(0, 5, 0, step=1, label="Số xe tải tối thiểu")
            min_bus = gr.Slider(0, 5, 0, step=1, label="Số xe buýt tối thiểu")
            near_person_car = gr.Checkbox(False, label="Có người đứng cạnh ô tô (quy tắc box 2D)",
                                          interactive=HAS_NEAR)
            use_tiles = gr.Checkbox(S.info.get("tiles", False), label="Dùng điểm của 4 ô (nếu index có cắt ô)",
                                    interactive=S.info.get("tiles", False))
            k = gr.Slider(5, 100, 20, step=5, label="Top K")
            info = gr.Markdown()
        with gr.Column(scale=3):
            gallery = gr.Gallery(label="Kết quả", columns=4, height=620, object_fit="cover")
            table = gr.Dataframe(label="Chi tiết", interactive=False)
            file = gr.File(label="CSV để chấm (điền cột relevant)")
    inputs = [query, mode, timeofday, weather, scene, min_person, min_car, min_bike, min_motor,
              min_truck, min_bus, near_person_car, use_tiles, k]
    outputs = [gallery, table, file, info]
    btn.click(run, inputs, outputs)
    query.submit(run, inputs, outputs)

demo.launch(share=args.share)
