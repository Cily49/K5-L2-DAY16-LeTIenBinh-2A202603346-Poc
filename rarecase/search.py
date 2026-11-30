"""Bước 3: bộ máy tìm kiếm, dùng chung cho app demo và script đánh giá.

    from search import Searcher
    s = Searcher("index", "data/metadata.csv")
    s.search("a cyclist at night in the rain", mode="hybrid",
             filters={"timeofday": ["night"], "weather": ["rainy"]}, k=20)

Ba chế độ, tương ứng ba cột trong bảng kết quả của báo cáo:
    metadata : chỉ lọc theo thuộc tính, xếp ngẫu nhiên (baseline "lọc tay")
    clip     : xếp hạng toàn bộ kho theo độ giống giữa câu và ảnh
    hybrid   : lọc theo thuộc tính trước, rồi xếp hạng bằng CLIP
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

TEMPLATES = ["a dashcam photo of {}.", "a photo of {}, seen from a car.", "{}"]


class Searcher:
    def __init__(self, index_dir, metadata_csv, device=None):
        index_dir = Path(index_dir)
        self.info = json.loads((index_dir / "info.json").read_text(encoding="utf-8"))
        self.emb = np.load(index_dir / "emb.npy").astype(np.float32)  # (N, T, D)
        names = (index_dir / "names.txt").read_text(encoding="utf-8").splitlines()
        df = pd.read_csv(metadata_csv).set_index("name")
        self.df = df.loc[names].reset_index()  # cùng thứ tự với emb
        self.device = device
        self._model = None
        self._cache = {}

    # Model chỉ load khi cần, để chế độ metadata chạy được mà không cần torch
    def _load(self):
        if self._model is None:
            import torch
            import open_clip
            self.device = self.device or ("cuda" if torch.cuda.is_available() else "cpu")
            model, _, _ = open_clip.create_model_and_transforms(
                self.info["model"], pretrained=self.info["pretrained"])
            self._model = model.to(self.device).eval()
            self._tok = open_clip.get_tokenizer(self.info["model"])
        return self._model

    def encode_text(self, query, templates=TEMPLATES):
        key = (query, tuple(templates))
        if key not in self._cache:
            import torch
            model = self._load()
            toks = self._tok([t.format(query) for t in templates]).to(self.device)
            with torch.no_grad():
                f = model.encode_text(toks).float()
            f = f / f.norm(dim=-1, keepdim=True)
            v = f.mean(0)
            self._cache[key] = (v / v.norm()).cpu().numpy()
        return self._cache[key]

    def mask(self, filters=None):
        """filters: {"timeofday": [...], "weather": [...], "scene": [...], "min_person": 1, ...}"""
        m = np.ones(len(self.df), dtype=bool)
        for key, val in (filters or {}).items():
            if val in (None, "", [], 0):
                continue
            if key.startswith("min_"):
                m &= self.df[f"n_{key[4:]}"].to_numpy() >= int(val)
            else:
                m &= self.df[key].isin(val if isinstance(val, list) else [val]).to_numpy()
        return m

    def clip_scores(self, query, use_tiles=True, alpha=0.5):
        q = self.encode_text(query)
        sims = self.emb @ q  # (N, T)
        if use_tiles and sims.shape[1] > 1:
            # Trộn điểm cả ảnh và điểm của ô giống nhất
            return alpha * sims[:, 0] + (1 - alpha) * sims[:, 1:].max(1)
        return sims[:, 0]

    def dedup(self, order, k, thresh):
        """Đi theo thứ tự xếp hạng, bỏ ảnh có cosine (cả ảnh) > thresh với một ảnh đã chọn.
        Dùng cho kho có nhiều khung hình liên tiếp gần trùng từ cùng video."""
        full = self.emb[:, 0]
        keep = []
        for i in order:
            if keep and (full[keep] @ full[i]).max() > thresh:
                continue
            keep.append(i)
            if len(keep) == k:
                break
        return np.array(keep, dtype=int)

    def search(self, query, mode="hybrid", filters=None, k=20, use_tiles=True, seed=0, dedup=None):
        """dedup: ngưỡng cosine để bỏ ảnh gần trùng (ví dụ 0.95), None = không lọc.
        Áp dụng giống nhau cho cả 3 cách để so sánh công bằng."""
        if mode == "metadata":
            idx = np.flatnonzero(self.mask(filters))
            np.random.default_rng(seed).shuffle(idx)
            idx = self.dedup(idx, k, dedup) if dedup else idx[:k]
            score = np.full(len(idx), np.nan)
        else:
            s = self.clip_scores(query, use_tiles)
            if mode == "hybrid":
                s = np.where(self.mask(filters), s, -np.inf)
            order = np.argsort(-s)
            order = order[np.isfinite(s[order])]
            idx = self.dedup(order, k, dedup) if dedup else order[:k]
            score = s[idx]
        out = self.df.iloc[idx].copy()
        out.insert(0, "rank", np.arange(1, len(out) + 1))
        out.insert(1, "score", np.round(score, 4))
        return out.reset_index(drop=True)
