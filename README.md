# Day 16 · Đề B · Tìm tình huống hiếm từ mô tả

Biến mô tả tình huống thành tiêu chí để kiểm từng kết quả tìm kiếm. So sánh hai cách tìm trên cùng kho. Đây là bài làm theo nhóm.

## Nộp bài theo 4 bước

1. Sao chép cả thư mục mẫu của đề B. Giữ nguyên tên tệp và tiêu đề cột CSV.
2. Mở `submission.json`. Điền mã nhóm vào `group_id` và cấu hình thử nghiệm vào mục `protocol`. Giữ nguyên `schema` và `track`. Đổi `status` thành `completed` nếu đã hoàn thành, hoặc `partial` nếu nộp phần đã làm. Với bài chạy lỗi, ghi bước lỗi, log và hướng sửa trong báo cáo.
3. Điền `data_manifest.csv` và các bảng trong `evidence/` rồi lưu CSV dạng UTF-8. Hoàn thành phần **Khung báo cáo nộp bài** bên dưới.
4. Chuẩn bị một link repo hoặc notebook mà người chấm có quyền xem. Đặt README, JSON và CSV cùng bài nộp. Nếu dùng notebook, đính kèm hoặc liên kết tới các tệp minh chứng từ notebook. Xem thông báo của Lab Coach về kênh nộp, thời hạn và ai cần gửi link.

## Cách làm và ghi kết quả

- Viết tình huống trong `protocol.scenario` và cách xác nhận một kết quả đúng trong `protocol.verification_rule`. Chọn `image` hoặc `clip` cho `evaluation_unit`. Dùng clip nếu tiêu chí đòi bằng chứng theo thời gian.
- Điền `evidence/selected.csv` với `method=baseline` cho cách tìm đơn giản và `method=proposed` cho cách của nhóm. Dùng cùng kho và cùng `K` (số kết quả cần kiểm mỗi cách). Đánh `rank` từ 1 đến `K` cho mỗi cách.
- Kiểm thủ công từng kết quả. Điền `verified=true` nếu đúng tình huống và `false` nếu đã kiểm và kết quả sai. Một mẫu xuất hiện ở cả hai danh sách dùng cùng kết quả xác minh.
- Tính **precision@K = số kết quả đúng trong K kết quả đầu ÷ K**. Ghi tử số, mẫu số, số nhóm cảnh và một ví dụ sai. Nếu chưa xác minh đủ K, nộp các dòng đã kiểm và ghi rõ phần còn thiếu.

## Các cột dễ nhầm

| Trường | Cách điền |
| --- | --- |
| `group_id` | Trong `submission.json` là mã **nhóm học viên**. Trong `data_manifest.csv` là mã **cảnh, chuyến, phiên thu hoặc người tham gia** dùng để gom mẫu liên quan. Dùng `unknown` khi chưa xác định. |
| `sample_id`, `source_item_id` | `sample_id` là mã nhóm đặt để nối manifest với các bảng minh chứng. `source_item_id` là mã mẫu tại nguồn. |
| `role` | `train` = huấn luyện, `dev` = phát triển, `pool` = kho ứng viên hoặc nguồn đang phân tích, `test` = kiểm tra độc lập, `excluded` = loại khỏi thử nghiệm. Mẫu trong danh sách đã chọn phải thuộc `pool`. Tách các nhóm mẫu liên quan khi chúng thuộc những tập cần độc lập. |
| Quyền sử dụng | Ghi nguồn, URL, giấy phép hoặc điều khoản dùng, mục đích dùng, ngày và người kiểm quyền. `rights_status` dùng `allowed`, `review` hoặc `blocked`. `share_allowed` dùng `yes`, `no` hoặc `review`. Đưa mẫu chưa rõ quyền dùng vào `excluded`. Chỉ chia sẻ tư liệu gốc khi có quyền chia sẻ. |
| `seed`, `reference` | `seed` là số nguyên để có thể lặp lại lựa chọn ngẫu nhiên. Dùng `null` cho cách chạy tất định. `reference` ghi vị trí bằng chứng đã kiểm trong báo cáo hoặc tệp được phép chia sẻ. Các cờ trong CSV dùng `true` hoặc `false`. |

## Ví dụ điền mẫu

Các ID, số liệu và nguồn dưới đây là dữ liệu giả lập. Khi nộp, thay bằng dữ liệu của nhóm.

`submission.json`

```json
{
  "schema": "day16-codex-v1",
  "group_id": "NHOM-DEMO",
  "track": "B",
  "status": "completed",
  "protocol": {
    "pool": "kho-demo-v1",
    "evaluation_unit": "clip",
    "baseline": {
      "name": "Lọc theo metadata",
      "seed": null
    },
    "proposed": {
      "name": "Tìm theo mô tả",
      "seed": null
    },
    "split_rule": "Chốt kho clip trước khi tìm.",
    "verification_rule": "Xem từng clip và xác minh người đi bộ di chuyển từ bên này sang bên kia đường.",
    "k": 2,
    "scenario": "Một người đi bộ băng qua đường."
  }
}
```

`data_manifest.csv` minh họa một dòng. Thêm một dòng cho mỗi mẫu dùng trong các bảng minh chứng.

```csv
sample_id,source_name,source_url,source_version,source_item_id,access_date,license_ref,rights_status,approved_use,rights_checked_on,rights_checked_by,share_allowed,transformations,checksum,role,group_id
clip-01,DuLieuDemo,https://example.org/day16-demo,v1,goc-01,2026-11-29,Giay-phep-demo,allowed,lab,2026-11-29,Nguoi-kiem-demo,no,none,,pool,scene-01
```

`evidence/selected.csv`

```csv
method,rank,sample_id,verified,reference
baseline,1,clip-02,false,README.md
baseline,2,clip-03,true,README.md
proposed,1,clip-01,true,README.md
proposed,2,clip-03,true,README.md
```

Kết quả ví dụ: precision@2 của đối chứng là **1/2 (50%)** và của cách nhóm đề xuất là **2/2 (100%)**.

## Khung báo cáo nộp bài

> **Trạng thái: bản nháp.** Pipeline, công cụ và demo đã chạy xong. **Chưa có kết quả chấm tay**, nên mọi ô
> precision@K bên dưới đang để `…` và `submission.json` vẫn là `draft`. Các con số khác trong báo cáo là số đo
> thật từ lần chạy ngày 2026-11-30. Không điền precision bằng điểm số của model.

Đề tài của nhóm: **N3-07B · Tìm ca hiếm bằng truy vấn văn bản (CLIP)**, khối "Tạo và tìm dữ liệu".
Code nằm trong [`rarecase/`](rarecase/); hướng dẫn chạy chi tiết ở [`rarecase/README.md`](rarecase/README.md).

### Vấn đề và nghiên cứu

**Phạm vi.** Kho có hàng nghìn ảnh camera hành trình. Nhóm nghiệp vụ cần lấy ra các ca hiếm được mô tả bằng lời,
ví dụ "người đứng cạnh ô tô" hoặc "xe ba gác chở hàng". Nhãn có sẵn chỉ cho biết ảnh có loại vật thể nào và bao nhiêu
cái, không cho biết **quan hệ** giữa vật thể (đứng *cạnh*) hay **loại con** (xích lô, ba gác và xe lam đều chung
lớp `Other vehicle`).

**Tình huống chính để nộp (R01):** *một người đi bộ đứng cạnh ô tô*. Chọn tình huống quan hệ vì đây là câu hỏi
nghiên cứu cốt lõi của đề B: tìm theo nhãn có đủ không, và có tìm đúng quan hệ giữa các vật thể không.

**Giả thuyết.**
1. Lọc metadata rồi xếp hạng bằng CLIP (pilot) cho precision@20 cao hơn lọc metadata rồi lấy ngẫu nhiên (baseline,
   tương đương "lọc tay").
2. Với các ca mà nhãn không phân biệt được (ba gác, xích lô), CLIP tạo khác biệt lớn. Với ca quan hệ (R01), CLIP
   giúp ít hơn, vì CLIP nhận ra vật thể tốt hơn hiểu quan hệ không gian.

**Tài liệu đã đọc.**
- Radford et al., *Learning Transferable Visual Models From Natural Language Supervision* (CLIP), ICML 2021:
  ảnh và câu được đưa vào cùng một không gian vector, nên có thể tìm ảnh bằng câu mô tả mà không cần huấn luyện thêm.
- Schuhmann et al., *LAION-5B: An open large-scale dataset for training next generation image-text models*,
  NeurIPS 2022, cùng thư viện OpenCLIP (Ilharco et al.): nguồn của trọng số `ViT-B-32 / laion2b_s34b_b79k` mà nhóm dùng.

**Lý do chọn phương pháp.** CLIP zero-shot không cần gán nhãn thêm, embed 1.938 ảnh chỉ mất khoảng 40 giây trên
GPU laptop, và tìm một câu mất khoảng 10–130 ms. Kết hợp với lọc metadata thì bộ lọc thu hẹp kho theo điều kiện
nhãn làm được, còn CLIP xếp hạng phần mô tả mà nhãn không có.

### Dữ liệu và quyền sử dụng

**Dữ liệu.** Đề gợi ý dùng BDD100K. Nhóm dùng `data_v3_640`, bộ ảnh giao thông Việt Nam có nhãn YOLO segmentation
với 11 lớp (Car, Bus, Truck, Other vehicle, Motorcycle, Motorcyclist, Bicycle, Cyclist, Pedestrian, Sign,
Traffic light). Lý do: bộ này có sẵn trên máy, sát bối cảnh Việt Nam và có ca hiếm thật (xích lô, ba gác, xe lam,
container). Nhóm cần xác nhận với Lab Coach rằng việc đổi dữ liệu được chấp nhận. Code đọc BDD100K vẫn còn
(`rarecase/prepare_metadata.py`).

**Kho thử nghiệm (pool).** Kho gốc có 11.805 ảnh. Nhóm bỏ 604 bản sao trùng byte-by-byte (các ảnh `_rep1` và `_rep2`
được nhân bản để train), còn 11.201 ảnh. Từ đó lấy tập con cố định bằng `--frac 0.15 --seed 0`: 15% ảnh mỗi nguồn,
giữ toàn bộ ảnh xích lô, ba gác, xe lam và container. Kết quả là **1.938 ảnh**, chốt trước khi tìm. Cả hai cách
tìm dùng đúng kho này. Không huấn luyện gì nên không cần tách train/test; cột `role` trong manifest đều là `pool`.

| Nguồn (suy từ tên file) | Ảnh trong kho | Ghi chú |
|---|---|---|
| `vst` | 675 | Ảnh đơn lẻ; phần lớn là đường phố nước ngoài, không phải Việt Nam |
| `sgn` | 225 | Ảnh đơn lẻ |
| `saigon_rain`, `hanoi_rush_hour`, `hanoi_day`, `hanoi_night`, `hcm_night`, `sunset`, `thaibinh`, `dienbienphu`, `tanphu` | 702 | Khung hình từ 9 video; ảnh cùng video là một nhóm cảnh |
| `xich_lo`, `ba_gac`, `xe_lam`, `container` | 301 | Ảnh ca hiếm, giữ hết |
| `ulhn` | 35 | Khung hình từ nhiều video ngắn `TD-HD-*` |

**Giới hạn của dữ liệu.**
- Không có nhãn thời tiết hay thời điểm theo từng ảnh. `timeofday` và `weather` được suy từ tên nguồn video
  (225 ảnh) hoặc ước lượng theo độ sáng (1.713 ảnh), nên lọc `rainy` gần như chỉ còn video mưa ở Sài Gòn.
- Nhiều khung hình liên tiếp trong cùng video gần trùng nhau. Mọi cách tìm đều bỏ ảnh có cosine CLIP > 0,95 so với
  ảnh đã chọn, để top K không lặp.
- Nhãn có nhiễu: có ảnh qua bộ lọc "có người và có ô tô" nhưng nhìn không thấy rõ ô tô (xem phần phân tích lỗi).

**Quyền sử dụng.** Nguồn gốc và giấy phép của từng nhóm ảnh **chưa được xác minh**. Các ảnh `yt_*` là khung hình
trích từ video YouTube, các nhóm khác chưa rõ nguồn. Vì vậy `rights_status = review` và `share_allowed = no` cho mọi
mẫu. Repo không chứa ảnh, index hay metadata (đã chặn bằng `.gitignore`); minh chứng chỉ ghi tên file và checksum.
Model: trọng số OpenCLIP `laion/CLIP-ViT-B-32-laion2B-s34B-b79K`, giấy phép MIT theo trang model. Nhóm chỉ dùng
cho mục đích lab.

### Cài đặt và chạy lại

**Môi trường đã chạy:** Python 3.15.0, torch 2.14.1+cu130, open_clip_torch 4.2.2, pandas 3.1.1, numpy 2.5.4,
Pillow 13.0.0, GPU NVIDIA RTX 3050 Laptop 4 GB. Không cần Colab.

**Cấu hình:** CLIP `ViT-B-32`, trọng số `laion2b_s34b_b79k`. Mỗi ảnh được thêm viền thành hình vuông trước khi đưa
vào CLIP, vì preprocess mặc định có `CenterCrop` và sẽ cắt mất khoảng 44% chiều ngang ảnh 16:9. Mỗi ảnh được embed
thêm 4 ô 2×2; điểm cuối = 0,5 × điểm cả ảnh + 0,5 × điểm ô giống nhất. Câu truy vấn được trung bình qua 3 mẫu câu
(`a dashcam photo of {}.` …). K = 20, bỏ ảnh gần trùng ở cosine > 0,95. Baseline dùng seed = 0.

**Các lệnh** (chạy trong `rarecase/`):

```bash
python prepare_metadata_yolo.py --data path/to/data_v3_640 --out data_vn/metadata.csv --frac 0.15
python build_index.py --metadata data_vn/metadata.csv --out index_vn --tiles --batch 32 --workers 0   # 39,7 s, 48,8 ảnh/s
python export_html.py --queries queries_vn.csv --index index_vn --metadata data_vn/metadata.csv --out demo_vn --dedup 0.95
python serve_demo.py --demo demo_vn --index index_vn --metadata data_vn/metadata.csv                   # http://localhost:8765
# chấm trong demo -> "Xuất judge.csv" vào demo_vn/, rồi:
python export_submission.py --judge demo_vn/judge.csv --runs demo_vn/runs.csv --metadata data_vn/metadata.csv \
    --query R01 --baseline metadata --proposed hybrid --k 20
```

**Bước chạy lại khi demo:** mở phần "4 · Tìm tự do", gõ `a person standing next to a car`, rồi so ba cột
Metadata / CLIP / Hybrid. Mỗi lần tìm mất khoảng 10–130 ms.

### Đối chứng và kết quả

**Điều kiện so sánh.** Cùng kho 1.938 ảnh, cùng K = 20, cùng ngưỡng bỏ ảnh gần trùng. Đơn vị đếm là **ảnh**.

| | Baseline | Proposed (pilot) |
|---|---|---|
| Cách tìm | Lọc metadata `min_person ≥ 1`, `min_car ≥ 1`, `near_person_car = 1`, rồi xếp **ngẫu nhiên** (seed 0) | Cùng bộ lọc, rồi xếp hạng bằng CLIP theo câu `a person standing next to a car` |
| Số ảnh qua bộ lọc | 93 | 93 |

`near_person_car` là quy tắc trên box 2D: người cao ít nhất 30 px, khoảng hở ngang tới xe không quá 0,5 lần chiều
cao người, chân người và đáy xe lệch nhau không quá 0,3 lần chiều cao xe. Ngưỡng 30 px được nâng từ 10 px **sau khi
xem top kết quả của R01 và trước khi chấm**: ở 10 px, một nửa trong 170 ảnh được gắn cờ có người chỉ cao
26 px trở xuống, quá xa để xác nhận.

**Tiêu chí xác minh** (`verification_rule`): ĐÚNG khi có ít nhất một người đi bộ ở ngoài xe, đứng hoặc đi sát cạnh
một ô tô (cùng độ sâu, cách dưới khoảng 1 m). SAI khi người ngồi trên xe máy, hoặc người ở xa chỉ chồng hình lên xe.
Chấm mù: ảnh của các cách được trộn chung và ẩn nguồn (55 ảnh khác nhau cho R01).

**Kết quả R01** (chưa chấm, cần điền sau khi chấm):

| Cách | Đúng / K | precision@20 | Số nhóm cảnh trong top 20 | Bằng chứng |
|---|---|---|---|---|
| Baseline (metadata, ngẫu nhiên) | … / 20 | … | … | [`evidence/selected.csv`](evidence/selected.csv) |
| Proposed (metadata + CLIP) | … / 20 | … | … | [`evidence/selected.csv`](evidence/selected.csv) |
| Tham khảo: chỉ CLIP, không lọc | … / 20 | … | … | `rarecase/demo_vn/runs.csv` |

`export_submission.py` in sẵn tử số, mẫu số, số nhóm cảnh và một ví dụ sai để chép vào bảng này.

**Dấu hiệu phụ, không phải kết quả xác minh.** Với 4 câu về loại xe hiếm, nhóm đếm số ảnh trong top 20 lấy từ đúng
nguồn ảnh của loại xe đó. Đây chỉ là chỉ số thay thế, vì ảnh từ nguồn khác vẫn có thể đúng và ảnh đúng nguồn vẫn có
thể sai.

| Truy vấn | Metadata (`Other vehicle` hoặc `Truck`, ngẫu nhiên) | Chỉ CLIP | Metadata + CLIP |
|---|---|---|---|
| B01 xích lô | 7/20 | 12/20 | 12/20 |
| B02 ba gác | 0/20 | 14/20 | 14/20 |
| B03 container | 0/20 | 14/20 | 13/20 |
| B04 xe lam | 1/20 | 10/20 | 11/20 |

**Chỉ số thứ hai của đề, thời gian tìm đủ N ca so với lọc tay: chưa đo.** Kế hoạch: với R01 và N = 10, bấm giờ
lượt lướt ảnh theo thứ tự baseline và lượt theo thứ tự pilot cho tới khi đủ 10 ảnh đúng; ghi số giây và số ảnh đã xem.

### Phân tích lỗi và bước tiếp theo

Các ca dưới đây được quan sát khi xem top 12 trước lúc chấm chính thức, nên cần xác nhận lại khi chấm.

1. **Nhãn nhiễu làm baseline sai.** `ov_ba_gac_020.jpg` (baseline hạng 4) qua được bộ lọc "có người, có ô tô, đứng
   cạnh", nhưng trong ảnh chủ yếu là người bán hàng bên xe ba gác chở bánh mì và không thấy rõ ô tô. Hai khung hình
   mưa `…Traffic_Ambience_0026070.jpg` và `…0101580.jpg` (hạng 2 và 9) bị nhòe nước đến mức không xác nhận được người
   đứng cạnh xe. Lọc theo nhãn chỉ tốt bằng chất lượng nhãn.
2. **CLIP hiểu vật thể nhưng yếu về quan hệ.** `vst_wxu3K3XvzzVGI7BFtWiMgw.jpg` (pilot hạng 1, điểm 0,276) có người
   đi bộ và ô tô nhưng ô tô ở xa phía sau. CLIP xếp cao vì ảnh "có người và có xe", không phải vì họ ở cạnh nhau.
   Ngược lại, `vst_pK_re7-FvQuLL3lBt3GDAA.jpg` (hạng 4) và khung hình đêm Hà Nội `…YouTube_0068100.jpg` (hạng 5) có
   người đứng sát ô tô.
3. **Ảnh 2D không có độ sâu.** Quy tắc box không phân biệt được người đứng cạnh xe với người ở xa nhưng chồng hình lên
   xe. Ngưỡng 30 px giảm được lỗi này nhưng không loại hết.
4. **Lệch phân bố dữ liệu.** Pilot lấy 12/20 ảnh từ nhóm `vst` (đường phố nước ngoài). Kết quả có thể không phản
   ánh đúng giao thông Việt Nam đông xe máy.

**Bước tiếp theo.**
- Chấm R01 (55 ảnh) để có precision@20 thật, đo thời gian tìm đủ 10 ca, rồi chạy `export_submission.py`.
- Thêm ước lượng độ sâu (ví dụ Depth Anything V2 Small): chỉ tính "cạnh nhau" khi độ sâu ở chân người và ở đáy xe
  lệch nhau không quá khoảng 15%. So với quy tắc 2D trên cùng R01, cùng K.
- Nhờ người thứ hai chấm độc lập (`eval_precision.py agree`) để đo độ đồng thuận của tiêu chí.

### Demo và đóng góp

**Bước demo** (`python serve_demo.py`, mở http://localhost:8765):
1. Phần "4 · Tìm tự do": gõ `a person standing next to a car`, so ba cột. Gõ thêm `a three-wheeled cargo cart` để
   thấy CLIP tìm được ba gác, trong khi metadata chỉ biết "phương tiện khác".
2. Phần "2 · So sánh 3 cách" của R01: viền xanh là đúng, đỏ là sai; đọc P@5/10/20 ở đầu mỗi cột.
3. Giải thích một ca sai: `vst_wxu3K3XvzzVGI7BFtWiMgw.jpg`, CLIP thấy người và xe nhưng không hiểu "cạnh".

**Đóng góp thành viên:** *(nhóm điền: ai chấm ảnh, ai đo thời gian, ai viết báo cáo, ai trình bày)*

| Thành viên | Việc |
|---|---|
| … | … |
