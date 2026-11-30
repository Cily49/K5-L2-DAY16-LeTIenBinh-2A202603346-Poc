# Rare-case Finder · N3-07B

Tìm ca hiếm trong BDD100K bằng câu mô tả (CLIP), kết hợp lọc theo metadata, và đo Precision@K của 3 cách tìm: **metadata**, **chỉ CLIP** và **kết hợp**.

## Các file

| File | Việc |
|---|---|
| `prepare_metadata.py` | Bước 1: đọc JSON nhãn BDD100K, tạo `metadata.csv` (thời điểm, thời tiết, loại cảnh, số vật thể mỗi class, cờ `near_person_car`) và in thống kê |
| `build_index.py` | Bước 2: embed ảnh bằng CLIP (thêm viền vuông, tuỳ chọn cắt thêm 4 ô 2x2), lưu `emb.npy` |
| `search.py` | Bước 3: bộ máy tìm kiếm, 3 chế độ `metadata` / `clip` / `hybrid` |
| `app.py` | Bước 4: app demo Gradio, có nút xuất CSV để chấm |
| `queries.csv` | 34 truy vấn, 4 nhóm: R (quan hệ giữa vật thể, trọng tâm), A (metadata làm được), B (chỉ CLIP), C (cần cả hai). Cột `definition` là tiêu chí ĐÚNG/SAI khi chấm, `core = 1` là bộ rút gọn 9 câu, `filters` là bộ lọc cho chế độ metadata và hybrid |
| `eval_precision.py` | Bước 5: xuất ảnh cần chấm, tính P@5/10/20, thống kê lý do sai, đo độ đồng thuận 2 người chấm |
| `judge_app.py` | Giao diện chấm Đúng/Sai từng ảnh, hiện tiêu chí, bắt chọn lý do khi chấm Sai, tự lưu |
| `prepare_metadata_yolo.py` | Bước 1 cho dữ liệu YOLO `data_v3_640` (giao thông Việt Nam), có `--frac` để lấy tập con |
| `export_html.py` | Xuất demo HTML tĩnh: chấm mù, so sánh 3 cách, tổng kết P@K, xuất/nhập `judge.csv` |
| `serve_demo.py` | Server nhỏ (chỉ thư viện chuẩn) phục vụ demo HTML và thêm tab "Tìm tự do": gõ câu bất kỳ, CLIP tìm ngay |
| `export_submission.py` | Chuyển kết quả chấm sang `evidence/selected.csv`, `data_manifest.csv`, `submission.json` của đề B |

## Chạy trên Colab (Runtime → GPU T4)

```bash
# 0. Cài thư viện
pip install -r requirements.txt

# 1. Dữ liệu: tải ảnh 100K và nhãn detection từ trang chính thức BDD100K (cần đăng ký),
#    giải nén vào thư mục bdd100k/. Nên bắt đầu với tập val (10K ảnh).
python prepare_metadata.py \
  --labels bdd100k/labels/det_20/det_val.json \
  --images bdd100k/images/100k/val \
  --out data/metadata.csv

# 2. Embed (ghi lại thời gian in ra cuối, đưa vào báo cáo).
#    Mặc định thêm viền cho ảnh thành hình vuông, để CLIP không cắt mất hai bên ảnh 16:9.
python build_index.py --metadata data/metadata.csv --out index --tiles

# 3. App demo
python app.py --index index --metadata data/metadata.csv --share

# 4. Đánh giá (buổi lab 120 phút: dùng --core, 9 câu, tối đa ~540 cặp cần chấm)
python eval_precision.py export --queries queries.csv --index index --metadata data/metadata.csv --core
python judge_app.py --file eval/judge.csv --share     # chấm Đúng/Sai, chọn lý do khi Sai
python eval_precision.py score                       # bảng P@K + lý do sai, lưu eval/results.csv, eval/errors.csv

# 5. (Tuỳ chọn) 2 người chấm độc lập trên 2 bản copy của judge.csv
python eval_precision.py agree eval/judge_A.csv eval/judge_B.csv
```

Nếu đã có `metadata.csv` và index cũ thì phải chạy lại bước 1 (để có cột `near_person_car`) và bước 2 (để có viền vuông).

Mẹo Colab: lưu `data/`, `index/`, `eval/` lên Google Drive để không mất khi session bị ngắt. Tên đường dẫn file nhãn có thể khác tuỳ bản BDD100K bạn tải; kiểm tra lại trước khi chạy.

## Chạy trên máy local với dữ liệu giao thông Việt Nam (data_v3_640), demo bằng HTML

Không cần Colab nếu máy có GPU (chạy được trên RTX 3050 4 GB). Để demo nhanh, `--frac 0.15` lấy 15% ảnh
mỗi nguồn (cố định seed) và giữ toàn bộ ảnh xích lô / ba gác / xe lam / container, còn khoảng 1.900 ảnh.

```bash
python prepare_metadata_yolo.py --data path/to/data_v3_640 --out data_vn/metadata.csv --frac 0.15
python build_index.py --metadata data_vn/metadata.csv --out index_vn --tiles --batch 32 --workers 0
python export_html.py --queries queries_vn.csv --index index_vn --metadata data_vn/metadata.csv --out demo_vn --dedup 0.95
# mở demo_vn/index.html: 1) chấm mù  2) so sánh 3 cách  3) tổng kết P@K  -> nút "Xuất judge.csv", lưu vào demo_vn/
# Muốn gõ câu tự do khi trình bày: chạy server rồi mở http://localhost:8765 -> thêm tab "4 · Tìm tự do"
python serve_demo.py --demo demo_vn --index index_vn --metadata data_vn/metadata.csv
python eval_precision.py score --out demo_vn          # (tuỳ chọn) đối chiếu P@K bằng Python
# Điền tệp nộp bài đề B ở thư mục gốc repo: evidence/selected.csv, data_manifest.csv, protocol trong submission.json
python export_submission.py --judge demo_vn/judge.csv --runs demo_vn/runs.csv --metadata data_vn/metadata.csv \
    --query R01 --baseline metadata --proposed hybrid --k 20
```

Nếu mạng chậm khi tải model CLIP (~605 MB), tải tay file `open_clip_model.safetensors` của
`laion/CLIP-ViT-B-32-laion2B-s34B-b79K` rồi truyền đường dẫn: `build_index.py --pretrained path/to/open_clip_model.safetensors`.

Khác biệt so với BDD100K, cần ghi trong báo cáo:
- Bộ này không có nhãn thời tiết/thời điểm theo ảnh. `timeofday`/`weather` suy ra từ tên nguồn video (ví dụ `yt_hn_night` → night, `yt_sg_rain` → rainy); nguồn không ghi thì `timeofday` ước lượng theo độ sáng, `weather` = undefined. Vì vậy lọc `rainy` gần như chỉ còn một video mưa ở Sài Gòn.
- 604 ảnh `_rep1/_rep2` trùng byte-by-byte với ảnh gốc (nhân bản để train) đã bị bỏ.
- Nhiều khung hình liên tiếp từ cùng video gần trùng nhau. `--dedup 0.95` bỏ ảnh có cosine CLIP > 0.95 với ảnh đã chọn, áp dụng như nhau cho cả 3 cách, để top K không toàn ảnh lặp.
- Lớp `Other vehicle` gom xích lô, ba gác, xe lam... nên các câu nhóm B (B01, B02, B04) là ca hiếm thật: metadata chỉ biết "phương tiện khác", CLIP phải phân biệt loại xe.

## Ghi chú

- **Câu truy vấn viết bằng tiếng Anh**, vì CLIP gốc chỉ hiểu tiếng Anh. Muốn gõ tiếng Việt: build lại index với model đa ngôn ngữ, ví dụ `--model xlm-roberta-base-ViT-B-32 --pretrained laion5b_s13b_b90k` (là một hướng mở rộng đáng làm để so sánh).
- **Chấm mù:** `judge.csv` trộn ảnh của cả 3 cách nên người chấm không biết ảnh đến từ cách nào. Nên cho 2 người chấm độc lập rồi so độ đồng thuận.
- **Định nghĩa trước khi chấm:** tiêu chí trong cột `definition` chỉ dùng điều nhìn thấy được trong một ảnh tĩnh. Không kết luận xe đang chạy hay đã đỗ, hay người đang chờ/đang qua đường. Nếu 2 người chấm lệch nhiều, sửa định nghĩa rồi chấm lại những ảnh trong `disagree.csv`.
- **Quy tắc "người cạnh ô tô"** (`near_person_car`) dùng box 2D: khoảng hở ngang nhỏ và chân người gần đáy xe. Ảnh không có độ sâu nên quy tắc vẫn nhận nhầm người ở xa chồng hình lên xe; lý do sai "Chỉ chồng hình 2D" dùng để đếm lỗi này. Ngưỡng nằm trong `person_near_car()`.
- **Baseline metadata dùng nhãn có sẵn của BDD100K** và bộ lọc viết tay cho từng câu, rồi xếp ngẫu nhiên trong số ảnh qua lọc (một seed, đổi bằng `--seed`). Câu có `filters = {}` thì baseline là ngẫu nhiên trên cả kho. Ghi rõ điều này trong báo cáo.
- **Hybrid có thể loại mất ảnh đúng:** ví dụ B04 (áo mưa) chỉ tìm trong ảnh có nhãn trời mưa, dù người mặc áo mưa có thể xuất hiện lúc không mưa.
- **P@K chia cho K** kể cả khi một cách trả về ít hơn K ảnh (ví dụ bộ lọc metadata quá hẹp). Ghi rõ quy ước này trong báo cáo.
- Một số cảnh trong nhóm A (`tunnel`, `parking lot`, `gas stations`) rất ít ảnh. Nếu subset của đội có quá ít, thay bằng truy vấn khác.
- Phần **thời gian tìm đủ N ca** chưa có script: bấm giờ thủ công khi dùng `app.py` ở chế độ `metadata` (baseline) và `hybrid` (công cụ).
- Tham số đáng thử khi viết báo cáo: có/không viền vuông (`--no-pad`), có/không cắt ô (`use_tiles`), trọng số `alpha` trong `Searcher.clip_scores`, prompt template trong `TEMPLATES`, model ViT-B-32 so với ViT-L-14.

Code đã được kiểm tra trên dữ liệu giả lập (luồng metadata → tìm kiếm → xuất chấm → tính điểm). Phần gọi CLIP thật (`build_index.py`, `encode_text`) cần chạy lần đầu trên Colab để xác nhận.
