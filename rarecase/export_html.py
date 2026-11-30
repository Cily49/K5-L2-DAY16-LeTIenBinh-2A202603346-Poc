"""Bước 6: xuất demo HTML tĩnh (mở offline, không cần server/Colab).

    python export_html.py --queries queries_vn.csv --index index_vn --metadata data_vn/metadata.csv \
        --out demo_vn --dedup 0.95

Tạo thư mục demo_vn/ gồm:
    index.html   trang demo: Chấm mù / So sánh 3 cách / Tổng kết P@K
    img/         ảnh thu nhỏ của mọi ảnh xuất hiện trong kết quả
    runs.csv     thứ hạng của từng cách (cùng định dạng eval_precision.py)

Kết quả chấm lưu trong trình duyệt (localStorage). Nút "Xuất judge.csv" tải file chấm,
đặt vào demo_vn/ rồi chạy:  python eval_precision.py score --out demo_vn
để có bảng P@K giống hệt trong trang.
Truy vấn mới không gõ được trong HTML vì cần CLIP để mã hoá câu; muốn thêm câu thì
thêm vào file queries rồi chạy lại script này.
"""
import argparse
import json
import random
from pathlib import Path

import pandas as pd
from PIL import Image

from search import Searcher

MODES = ["metadata", "clip", "hybrid"]
KS = [5, 10, 20]
REASONS = [
    "Sai vật thể (không có vật cần tìm)",
    "Có vật nhưng sai quan hệ/vị trí",
    "Sai điều kiện (thời tiết/thời điểm/cảnh)",
    "Vật quá nhỏ/mờ, không xác nhận được",
    "Chỉ chồng hình 2D, thực tế ở xa nhau",
    "Khác",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--queries", default="queries_vn.csv")
    ap.add_argument("--index", default="index_vn")
    ap.add_argument("--metadata", default="data_vn/metadata.csv")
    ap.add_argument("--out", default="demo_vn")
    ap.add_argument("--k", type=int, default=max(KS))
    ap.add_argument("--dedup", type=float, default=None, help="Ngưỡng cosine bỏ ảnh gần trùng, ví dụ 0.95")
    ap.add_argument("--core", action="store_true", help="Chỉ lấy truy vấn core=1")
    ap.add_argument("--ids", default="")
    ap.add_argument("--no-tiles", action="store_true")
    ap.add_argument("--thumb", type=int, default=480, help="Chiều rộng ảnh thu nhỏ (px)")
    ap.add_argument("--title", default="Rare-case Finder · Giao thông Việt Nam")
    args = ap.parse_args()

    S = Searcher(args.index, args.metadata)
    q = pd.read_csv(args.queries)
    if args.ids:
        q = q[q["id"].isin([s.strip() for s in args.ids.split(",")])]
    elif args.core:
        q = q[q["core"] == 1]

    out = Path(args.out)
    (out / "img").mkdir(parents=True, exist_ok=True)
    queries, runs, used = [], [], {}
    for row in q.itertuples():
        filters = json.loads(row.filters) if isinstance(row.filters, str) and row.filters.strip() else {}
        n_pass = int(S.mask(filters).sum())
        entry = {"id": row.id, "group": row.group, "core": int(row.core), "text_en": row.text_en,
                 "text_vi": row.text_vi, "definition": row.definition, "filters": filters,
                 "n_pass": n_pass, "runs": {}}
        pool = []
        for mode in MODES:
            res = S.search(row.text_en, mode=mode, filters=filters, k=args.k,
                           use_tiles=not args.no_tiles, dedup=args.dedup)
            entry["runs"][mode] = res["name"].tolist()
            for r in res.itertuples():
                runs.append({"query_id": row.id, "group": row.group, "mode": mode, "rank": r.rank,
                             "name": r.name, "score": r.score})
                used[r.name] = r.path
                if r.name not in pool:
                    pool.append(r.name)
        random.Random(row.id).shuffle(pool)  # trộn để chấm mù
        entry["pool"] = pool
        queries.append(entry)
        print(f"{row.id}: {n_pass} ảnh qua bộ lọc, {len(pool)} ảnh cần chấm")

    meta = S.df.set_index("name")
    images = {}
    for name, path in used.items():
        dst = out / "img" / name
        if not dst.exists():
            im = Image.open(path).convert("RGB")
            if im.width > args.thumb:
                im = im.resize((args.thumb, round(im.height * args.thumb / im.width)), Image.LANCZOS)
            im.save(dst, quality=82)
        m = meta.loc[name]
        images[name] = {"src": f"img/{name}", "path": path, "source": m.get("source", ""),
                        "tod": m.get("timeofday", ""), "weather": m.get("weather", "")}
    pd.DataFrame(runs).to_csv(out / "runs.csv", index=False)

    data = {"title": args.title, "modes": MODES, "ks": KS, "reasons": REASONS, "k": args.k,
            "dedup": args.dedup, "n_images": len(S.df), "index": S.info, "queries": queries,
            "images": images, "storage_key": f"rarecase:{Path(args.queries).stem}:{len(S.df)}"}
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE.replace("__DATA__", blob).replace("__TITLE__", args.title)
    (out / "index.html").write_text(html, encoding="utf-8")
    total = sum(len(e["pool"]) for e in queries)
    print(f"\nXong: {out / 'index.html'} · {len(queries)} truy vấn · {total} cặp cần chấm · {len(images)} ảnh")


TEMPLATE = r"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root{--bg:#f6f7f9;--panel:#fff;--ink:#1b2430;--muted:#5d6b7a;--line:#dfe3e8;--accent:#1f5fbf;
--ok:#1e8a4c;--bad:#c23b3b;--pend:#9aa5b1;--chip:#eef2f7}
@media (prefers-color-scheme:dark){:root{--bg:#14181d;--panel:#1c2229;--ink:#e6eaef;--muted:#9aa7b4;
--line:#2c343d;--accent:#6ea2ff;--ok:#3fbf75;--bad:#ef6b6b;--pend:#5f6b78;--chip:#252d36}}
*{box-sizing:border-box}
body{margin:0;font:14px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{display:flex;align-items:center;gap:16px;padding:12px 20px;border-bottom:1px solid var(--line);background:var(--panel);position:sticky;top:0;z-index:5}
header h1{font-size:16px;margin:0;font-weight:650}
nav{display:flex;gap:4px;margin-left:8px}
nav button{border:0;background:none;color:var(--muted);padding:6px 12px;border-radius:6px;font:inherit;cursor:pointer}
nav button.on{background:var(--chip);color:var(--ink);font-weight:600}
.tools{margin-left:auto;display:flex;gap:8px;align-items:center;color:var(--muted)}
.btn{border:1px solid var(--line);background:var(--panel);color:var(--ink);border-radius:6px;padding:5px 10px;font:inherit;cursor:pointer}
.btn:hover{border-color:var(--accent)}
.wrap{display:grid;grid-template-columns:270px 1fr;min-height:calc(100vh - 53px)}
aside{border-right:1px solid var(--line);background:var(--panel);overflow:auto;max-height:calc(100vh - 53px);position:sticky;top:53px}
aside .q{padding:9px 14px;border-bottom:1px solid var(--line);cursor:pointer}
aside .q.on{background:var(--chip)}
aside .q .t{font-weight:550}
aside .q .s{color:var(--muted);font-size:12px;display:flex;justify-content:space-between}
.tag{display:inline-block;font-size:11px;font-weight:650;padding:0 6px;border-radius:4px;background:var(--chip);color:var(--muted);margin-right:6px}
.tag.R{color:var(--accent)}
main{padding:18px 22px;min-width:0}
.qh h2{margin:0 0 4px;font-size:19px}
.qh .en{color:var(--muted)}
.def{margin:10px 0 14px;padding:10px 12px;border-left:3px solid var(--accent);background:var(--panel);border-radius:0 6px 6px 0}
.meta{color:var(--muted);font-size:12px;margin-bottom:12px}
.meta code{background:var(--chip);padding:1px 5px;border-radius:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px}
.card{background:var(--panel);border:2px solid var(--line);border-radius:8px;overflow:hidden}
.card.ok{border-color:var(--ok)}.card.bad{border-color:var(--bad)}
.card img{width:100%;aspect-ratio:16/9;object-fit:cover;display:block;cursor:zoom-in;background:#000}
.card .row{display:flex;gap:6px;padding:6px}
.card .row button{flex:1;border:1px solid var(--line);background:var(--panel);color:var(--ink);border-radius:5px;padding:4px;cursor:pointer;font:inherit}
.card.ok .y{background:var(--ok);color:#fff;border-color:var(--ok)}
.card.bad .n{background:var(--bad);color:#fff;border-color:var(--bad)}
.card select{width:calc(100% - 12px);margin:0 6px 6px;font:inherit;font-size:12px;padding:3px;background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:5px}
.cols{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.col h3{margin:0 0 4px;font-size:15px}
.col .pk{display:flex;gap:10px;color:var(--muted);font-size:12px;margin-bottom:8px;font-variant-numeric:tabular-nums}
.col .pk b{color:var(--ink)}
.mini{display:grid;grid-template-columns:repeat(2,1fr);gap:6px}
.mini .it{position:relative;border:3px solid var(--pend);border-radius:5px;overflow:hidden}
.mini .it.ok{border-color:var(--ok)}.mini .it.bad{border-color:var(--bad)}
.mini img{width:100%;aspect-ratio:16/9;object-fit:cover;display:block;cursor:zoom-in}
.mini .rk{position:absolute;left:0;top:0;background:rgba(0,0,0,.65);color:#fff;font-size:11px;padding:0 5px;border-bottom-right-radius:4px}
table{border-collapse:collapse;background:var(--panel);margin-bottom:18px;font-variant-numeric:tabular-nums}
th,td{border:1px solid var(--line);padding:6px 10px;text-align:right}
th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}
th{background:var(--chip);font-weight:600}
td.best{font-weight:700;color:var(--accent)}
.note{color:var(--muted);font-size:12.5px;max-width:880px}
.lb{position:fixed;inset:0;background:rgba(0,0,0,.85);display:none;align-items:center;justify-content:center;z-index:20;flex-direction:column;gap:8px;color:#ddd}
.lb.on{display:flex}.lb img{max-width:94vw;max-height:86vh}
.progress{height:4px;background:var(--line);border-radius:2px;overflow:hidden;margin-top:4px}
.progress i{display:block;height:100%;background:var(--accent)}
.hide{display:none}
.free form{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:14px;margin-bottom:16px}
.free .qline{display:flex;gap:8px}
.free .qline input{flex:1;font:inherit;font-size:16px;padding:9px 12px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink)}
.free .go{background:var(--accent);color:#fff;border:0;border-radius:6px;padding:0 20px;font:inherit;font-weight:600;cursor:pointer}
.free .go:disabled{opacity:.6;cursor:wait}
.free .ex{margin:8px 0 2px;display:flex;flex-wrap:wrap;gap:6px}
.free .ex button{border:1px solid var(--line);background:var(--chip);color:var(--muted);border-radius:12px;padding:2px 10px;font:inherit;font-size:12.5px;cursor:pointer}
.free details{margin-top:10px}
.free summary{cursor:pointer;color:var(--muted)}
.free .fl{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:8px 14px;margin-top:10px}
.free .fl label{display:flex;flex-direction:column;gap:3px;font-size:12px;color:var(--muted)}
.free .fl label.ck{flex-direction:row;align-items:center;gap:6px}
.free .fl select,.free .fl input[type=number]{font:inherit;padding:4px 6px;border:1px solid var(--line);border-radius:5px;background:var(--bg);color:var(--ink)}
.mini .sc{position:absolute;right:0;top:0;background:rgba(0,0,0,.65);color:#fff;font-size:11px;padding:0 5px;border-bottom-left-radius:4px}
.err{color:var(--bad)}
</style>
</head>
<body>
<header>
  <h1 id="title"></h1>
  <nav>
    <button data-v="judge" class="on">1 · Chấm mù</button>
    <button data-v="compare">2 · So sánh 3 cách</button>
    <button data-v="summary">3 · Tổng kết</button>
    <button data-v="free" id="navfree" class="hide">4 · Tìm tự do</button>
  </nav>
  <div class="tools">
    <span id="prog"></span>
    <button class="btn" id="exp">Xuất judge.csv</button>
    <label class="btn">Nhập CSV<input type="file" id="imp" accept=".csv" class="hide"></label>
    <button class="btn" id="rst">Xoá kết quả chấm</button>
  </div>
</header>
<div class="wrap">
  <aside id="qs"></aside>
  <main id="main"></main>
</div>
<div class="lb" id="lb"><img id="lbimg" alt=""><div id="lbcap"></div></div>
<script>
const D = __DATA__;
const MODE_VI = {metadata: "Metadata (lọc nhãn, xếp ngẫu nhiên)", clip: "Chỉ CLIP", hybrid: "Hybrid (lọc + CLIP)"};
let J = JSON.parse(localStorage.getItem(D.storage_key) || "{}");
let view = "judge", cur = D.queries[0].id;
const $ = s => document.querySelector(s);
const key = (q, n) => q + "|" + n;
const save = () => localStorage.setItem(D.storage_key, JSON.stringify(J));
const Q = id => D.queries.find(q => q.id === id);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fmt = x => x == null ? "–" : x.toFixed(2);

function pAt(q, mode, k) {
  const r = q.runs[mode].slice(0, k);
  return r.reduce((s, n) => s + ((J[key(q.id, n)] || {}).rel === 1 ? 1 : 0), 0) / k;
}
function judged(q) { return q.pool.filter(n => J[key(q.id, n)]).length; }

function renderSide() {
  $("#qs").innerHTML = D.queries.map(q => {
    const d = judged(q), t = q.pool.length;
    return `<div class="q ${q.id === cur ? "on" : ""}" data-id="${q.id}">
      <div class="t"><span class="tag ${q.group}">${q.id}</span>${esc(q.text_vi)}</div>
      <div class="s"><span>${q.core ? "core" : ""}</span><span>${d}/${t}</span></div>
      <div class="progress"><i style="width:${100 * d / t}%"></i></div></div>`;
  }).join("");
  const all = D.queries.reduce((a, q) => [a[0] + judged(q), a[1] + q.pool.length], [0, 0]);
  $("#prog").textContent = `Đã chấm ${all[0]}/${all[1]}`;
}

function header(q) {
  return `<div class="qh"><h2><span class="tag ${q.group}">${q.id}</span>${esc(q.text_vi)}</h2>
    <div class="en">Truy vấn CLIP: “${esc(q.text_en)}”</div></div>
    <div class="def"><b>Tiêu chí:</b> ${esc(q.definition)}</div>
    <div class="meta">Bộ lọc metadata: <code>${esc(JSON.stringify(q.filters))}</code> · ${q.n_pass.toLocaleString()} / ${D.n_images.toLocaleString()} ảnh qua lọc
    · top ${D.k}${D.dedup ? ` · bỏ ảnh gần trùng (cosine &gt; ${D.dedup})` : ""}</div>`;
}

function renderJudge(q) {
  const cards = q.pool.map(n => {
    const j = J[key(q.id, n)] || {};
    const cls = j.rel === 1 ? "ok" : j.rel === 0 ? "bad" : "";
    const sel = j.rel === 0 ? `<select data-n="${esc(n)}"><option value="">— lý do sai —</option>${
      D.reasons.map(r => `<option ${r === j.reason ? "selected" : ""}>${esc(r)}</option>`).join("")}</select>` : "";
    return `<div class="card ${cls}"><img loading="lazy" src="${D.images[n].src}" data-n="${esc(n)}" alt="">
      <div class="row"><button class="y" data-n="${esc(n)}" data-v="1">✓ Đúng</button>
      <button class="n" data-n="${esc(n)}" data-v="0">✗ Sai</button></div>${sel}</div>`;
  }).join("");
  return header(q) + `<p class="note">Ảnh của cả 3 cách được trộn lẫn và ẩn nguồn. Chấm theo đúng tiêu chí ở trên, chỉ dựa vào điều nhìn thấy trong ảnh. Bấm ảnh để phóng to.</p><div class="grid">${cards}</div>`;
}

function renderCompare(q) {
  const cols = D.modes.map(m => {
    const pk = D.ks.map(k => `P@${k} <b>${fmt(pAt(q, m, k))}</b>`).join("");
    const items = q.runs[m].map((n, i) => {
      const j = J[key(q.id, n)] || {};
      const cls = j.rel === 1 ? "ok" : j.rel === 0 ? "bad" : "";
      return `<div class="it ${cls}"><span class="rk">#${i + 1}</span><img loading="lazy" src="${D.images[n].src}" data-n="${esc(n)}" alt=""></div>`;
    }).join("");
    const short = q.runs[m].length < D.k ? `<div class="note">Chỉ trả về ${q.runs[m].length} ảnh; P@K vẫn chia cho K.</div>` : "";
    return `<div class="col"><h3>${MODE_VI[m]}</h3><div class="pk">${pk}</div>${short}<div class="mini">${items}</div></div>`;
  }).join("");
  return header(q) + `<p class="note">Viền xanh = đúng, đỏ = sai, xám = chưa chấm (tính là sai khi tính P@K).</p><div class="cols">${cols}</div>`;
}

function renderSummary() {
  const groups = [...new Set(D.queries.map(q => q.group))];
  const rows = [];
  for (const g of [...groups, "Tất cả"]) {
    const qs = D.queries.filter(q => g === "Tất cả" || q.group === g);
    const vals = D.modes.map(m => D.ks.map(k => qs.reduce((s, q) => s + pAt(q, m, k), 0) / qs.length));
    D.modes.forEach((m, mi) => rows.push({g, m, n: qs.length, v: vals[mi], best: D.ks.map((_, ki) => Math.max(...vals.map(v => v[ki])))}));
  }
  const tbl = `<table><tr><th>Nhóm</th><th>Cách tìm</th><th>Số câu</th>${D.ks.map(k => `<th>P@${k}</th>`).join("")}</tr>${
    rows.map(r => `<tr><td>${r.m === D.modes[0] ? r.g : ""}</td><td>${MODE_VI[r.m]}</td><td>${r.n}</td>${
      r.v.map((x, i) => `<td class="${x === r.best[i] && x > 0 ? "best" : ""}">${fmt(x)}</td>`).join("")}</tr>`).join("")}</table>`;
  const per = `<table><tr><th>Câu</th><th>Truy vấn</th>${D.modes.map(m => `<th>${m} P@${D.k}</th>`).join("")}<th>Đã chấm</th></tr>${
    D.queries.map(q => `<tr><td>${q.id}</td><td>${esc(q.text_vi)}</td>${D.modes.map(m => `<td>${fmt(pAt(q, m, D.k))}</td>`).join("")}<td>${judged(q)}/${q.pool.length}</td></tr>`).join("")}</table>`;
  const cnt = {};
  for (const q of D.queries) for (const m of D.modes) for (const n of q.runs[m]) {
    const j = J[key(q.id, n)]; if (!j || j.rel !== 0) continue;
    const r = j.reason || "(chưa ghi lý do)"; cnt[r] = cnt[r] || {}; cnt[r][m] = (cnt[r][m] || 0) + 1;
  }
  const err = Object.keys(cnt).length ? `<table><tr><th>Lý do sai</th><th></th>${D.modes.map(m => `<th>${m}</th>`).join("")}</tr>${
    Object.entries(cnt).map(([r, c]) => `<tr><td>${esc(r)}</td><td></td>${D.modes.map(m => `<td>${c[m] || 0}</td>`).join("")}</tr>`).join("")}</table>`
    : `<p class="note">Chưa có ảnh nào bị chấm Sai.</p>`;
  const all = D.queries.reduce((a, q) => [a[0] + judged(q), a[1] + q.pool.length], [0, 0]);
  return `<h2>Precision@K theo nhóm truy vấn</h2>
    <p class="note">Ảnh chưa chấm tính là sai (đã chấm ${all[0]}/${all[1]}). P@K chia cho K kể cả khi một cách trả về ít hơn K ảnh.
    Nhóm R: quan hệ giữa vật thể · A: metadata làm được · B: chỉ mô tả bằng lời · C: cần cả hai.
    Metadata thời tiết/thời điểm được suy ra từ tên nguồn video, không phải nhãn từng ảnh.</p>${tbl}
    <h2>Từng truy vấn</h2>${per}<h2>Phân tích lỗi (top ${D.k})</h2>${err}
    <p class="note">Index: ${esc(D.index.model)} / ${esc(D.index.pretrained)} · cắt ô: ${D.index.tiles ? "có" : "không"} · viền vuông: ${D.index.pad_square ? "có" : "không"} · ${D.n_images.toLocaleString()} ảnh.</p>`;
}

// ---- 4 · Tìm tự do: chỉ hiện khi trang được mở qua serve_demo.py (có /api) ----
let API = null;
const FREE = {q: "", k: 20, dedup: true, tiles: true, f: {}, res: null, err: "", busy: false};
const EXAMPLES = ["a person standing next to a car", "a cyclo rickshaw", "a woman wearing a conical hat",
  "a motorbike carrying a large load of goods", "a dog on the street", "a street vendor selling fruit",
  "a red car", "a bicycle carrying flowers", "a traffic police officer"];
const MIN_LABEL = {person: "Người đi bộ", car: "Ô tô", motorcyclist: "Người đi xe máy", motor: "Xe máy (đỗ/không người)",
  bike: "Xe đạp", cyclist: "Người đi xe đạp", bus: "Xe buýt", truck: "Xe tải", other_vehicle: "Phương tiện khác",
  traffic_light: "Đèn giao thông", traffic_sign: "Biển báo"};

function renderFree() {
  if (!API) return `<p class="note">Phần này cần chạy <code>python serve_demo.py</code> rồi mở trang qua http://localhost.</p>`;
  const f = FREE.f, opt = (k, lab) => `<label>${lab}<select data-f="${k}"><option value="">(tất cả)</option>${
    API.options[k].map(v => `<option ${f[k] === v ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></label>`;
  const mins = API.count_cols.filter(c => MIN_LABEL[c]).map(c =>
    `<label>${MIN_LABEL[c]} ≥<input type="number" min="0" max="20" data-f="min_${c}" value="${f["min_" + c] || 0}"></label>`).join("");
  const near = API.has_near ? `<label class="ck"><input type="checkbox" data-f="near_person_car" ${f.near_person_car ? "checked" : ""}>Người đứng cạnh ô tô (quy tắc box 2D)</label>` : "";
  let body = "";
  if (FREE.err) body = `<p class="err">${esc(FREE.err)}</p>`;
  else if (FREE.res) {
    const r = FREE.res;
    body = `<p class="note">“${esc(r.query)}” · ${r.n_pass.toLocaleString()} / ${r.n_images.toLocaleString()} ảnh qua bộ lọc · ${r.ms} ms</p><div class="cols">${
      D.modes.map(m => `<div class="col"><h3>${MODE_VI[m]}</h3>${r.runs[m].length < FREE.k ? `<div class="note">Trả về ${r.runs[m].length} ảnh.</div>` : ""}<div class="mini">${
        r.runs[m].map((x, i) => `<div class="it"><span class="rk">#${i + 1}</span>${x.score == null ? "" : `<span class="sc">${x.score.toFixed(3)}</span>`}<img loading="lazy" src="${D.images[x.name] ? D.images[x.name].src : "api/img/" + encodeURIComponent(x.name)}" data-n="${esc(x.name)}" data-cap="${esc([x.source, x.tod, x.weather].join(" · "))}" alt=""></div>`).join("")
      }</div></div>`).join("")}</div>`;
  }
  return `<div class="free"><h2>Tìm tự do</h2>
    <p class="note">Gõ câu mô tả bằng tiếng Anh. CLIP chạy ngay trên máy (${esc(API.model)}, ${API.n_images.toLocaleString()} ảnh). Phần này chỉ để trình diễn, không tính vào Precision@K.</p>
    <form id="ff"><div class="qline"><input id="fq" placeholder="ví dụ: a person standing next to a car" value="${esc(FREE.q)}" autocomplete="off">
      <button class="go" ${FREE.busy ? "disabled" : ""}>${FREE.busy ? "Đang tìm…" : "Tìm"}</button></div>
      <div class="ex">${EXAMPLES.map(x => `<button type="button" data-ex="${esc(x)}">${esc(x)}</button>`).join("")}</div>
      <details ${Object.values(f).some(v => v && v !== "0") ? "open" : ""}><summary>Bộ lọc metadata (dùng cho Metadata và Hybrid) · Top K · bỏ ảnh gần trùng</summary>
      <div class="fl">${opt("timeofday", "Thời điểm")}${opt("weather", "Thời tiết")}${opt("scene", "Nguồn / cảnh")}${mins}
        <label>Top K<select id="fk">${[10, 20, 40].map(k => `<option ${k === FREE.k ? "selected" : ""}>${k}</option>`).join("")}</select></label>
        <label class="ck"><input type="checkbox" id="fd" ${FREE.dedup ? "checked" : ""}>Bỏ ảnh gần trùng (cosine &gt; 0.95)</label>
        <label class="ck"><input type="checkbox" id="ft" ${FREE.tiles ? "checked" : ""} ${API.tiles ? "" : "disabled"}>Dùng điểm 4 ô</label>${near}</div></details>
    </form>${body}</div>`;
}

async function runFree() {
  FREE.q = $("#fq").value.trim(); FREE.k = +$("#fk").value; FREE.dedup = $("#fd").checked; FREE.tiles = $("#ft").checked;
  FREE.f = {};
  document.querySelectorAll("[data-f]").forEach(el => {
    const v = el.type === "checkbox" ? (el.checked ? "1" : "") : el.value;
    if (v && v !== "0") FREE.f[el.dataset.f] = v;
  });
  if (!FREE.q) { FREE.err = "Nhập câu truy vấn tiếng Anh."; FREE.res = null; return render(); }
  const filters = {};
  for (const [k, v] of Object.entries(FREE.f)) filters[k] = k.startsWith("min_") ? +v : k === "near_person_car" ? [1] : [v];
  FREE.busy = true; FREE.err = ""; render();
  try {
    const p = new URLSearchParams({q: FREE.q, k: FREE.k, dedup: FREE.dedup ? 0.95 : 0, tiles: FREE.tiles ? 1 : 0, filters: JSON.stringify(filters)});
    const r = await fetch("api/search?" + p);
    const x = await r.json();
    if (!r.ok) throw new Error(x.error || r.status);
    FREE.res = x;
  } catch (e) { FREE.err = "Lỗi khi tìm: " + e.message; FREE.res = null; }
  FREE.busy = false; render();
}

function render() {
  document.querySelectorAll("nav button").forEach(b => b.classList.toggle("on", b.dataset.v === view));
  const wide = view === "summary" || view === "free";
  $(".wrap").style.gridTemplateColumns = wide ? "1fr" : "270px 1fr";
  $("#qs").classList.toggle("hide", wide);
  const q = Q(cur);
  $("#main").innerHTML = view === "judge" ? renderJudge(q) : view === "compare" ? renderCompare(q)
    : view === "free" ? renderFree() : renderSummary();
  renderSide();
}
document.addEventListener("submit", e => { if (e.target.id === "ff") { e.preventDefault(); runFree(); } });

document.addEventListener("click", e => {
  const t = e.target;
  if (t.matches("nav button")) { view = t.dataset.v; render(); window.scrollTo(0, 0); }
  else if (t.closest("aside .q")) { cur = t.closest(".q").dataset.id; render(); window.scrollTo(0, 0); }
  else if (t.matches(".card .row button")) {
    const k = key(cur, t.dataset.n), v = +t.dataset.v, old = J[k] || {};
    J[k] = old.rel === v ? undefined : {rel: v, reason: v === 0 ? old.reason || "" : "", note: old.note || ""};
    if (!J[k]) delete J[k];
    save(); const y = scrollY; render(); scrollTo(0, y);
  }
  else if (t.matches("[data-ex]")) { $("#fq").value = t.dataset.ex; runFree(); }
  else if (t.matches("img[data-n]")) {
    const im = D.images[t.dataset.n];
    const full = API ? "api/img/" + encodeURIComponent(t.dataset.n) : t.getAttribute("src");
    $("#lbimg").src = full;
    $("#lbcap").textContent = `${t.dataset.n} · ${t.dataset.cap || (im ? [im.source, im.tod, im.weather].join(" · ") : "")}`;
    $("#lb").classList.add("on");
  }
  else if (t.closest("#lb")) $("#lb").classList.remove("on");
});
document.addEventListener("change", e => {
  if (e.target.matches(".card select")) { const k = key(cur, e.target.dataset.n); J[k].reason = e.target.value; save(); }
});
document.addEventListener("keydown", e => { if (e.key === "Escape") $("#lb").classList.remove("on"); });

const csvCell = s => { s = String(s ?? ""); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
$("#exp").onclick = () => {
  const head = ["query_id", "name", "path", "text_vi", "text_en", "definition", "relevant", "reason", "note"];
  const lines = [head.join(",")];
  for (const q of D.queries) for (const n of q.pool) {
    const j = J[key(q.id, n)] || {};
    lines.push([q.id, n, D.images[n].path, q.text_vi, q.text_en, q.definition, j.rel ?? "", j.reason || "", j.note || ""].map(csvCell).join(","));
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["﻿" + lines.join("\n")], {type: "text/csv"}));
  a.download = "judge.csv"; a.click();
};
function parseCSV(text) {
  const rows = []; let row = [], f = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) { if (c === '"' && text[i + 1] === '"') { f += '"'; i++; } else if (c === '"') q = false; else f += c; }
    else if (c === '"') q = true; else if (c === ",") { row.push(f); f = ""; }
    else if (c === "\n" || c === "\r") { if (c === "\r" && text[i + 1] === "\n") i++; row.push(f); rows.push(row); row = []; f = ""; }
    else f += c;
  }
  if (f || row.length) { row.push(f); rows.push(row); }
  return rows;
}
$("#imp").onchange = async e => {
  const rows = parseCSV((await e.target.files[0].text()).replace(/^﻿/, ""));
  const h = rows.shift(), ix = c => h.indexOf(c); let n = 0;
  for (const r of rows) {
    const rel = r[ix("relevant")];
    if (rel === "" || rel == null) continue;
    J[key(r[ix("query_id")], r[ix("name")])] = {rel: +rel, reason: r[ix("reason")] || "", note: r[ix("note")] || ""}; n++;
  }
  save(); render(); alert(`Đã nhập ${n} ảnh đã chấm.`);
};
$("#rst").onclick = () => { if (confirm("Xoá toàn bộ kết quả chấm lưu trong trình duyệt này?")) { J = {}; save(); render(); } };
$("#title").textContent = D.title;
render();
if (location.protocol.startsWith("http"))
  fetch("api/info").then(r => r.ok ? r.json() : null).then(x => { if (x) { API = x; $("#navfree").classList.remove("hide"); } }).catch(() => {});
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
