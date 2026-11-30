"""Bước 2: embed toàn bộ ảnh bằng CLIP và lưu ra đĩa.

Ví dụ (Colab, GPU):
    python build_index.py --metadata data/metadata.csv --out index/ --tiles

Kết quả trong thư mục index/:
    emb.npy      mảng float16, shape (N, T, D). T = 1 (cả ảnh) hoặc 5 (cả ảnh + 4 ô 2x2)
    names.txt    tên ảnh theo đúng thứ tự hàng của emb.npy
    info.json    tên model, pretrained, có cắt ô hay không, thời gian chạy
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import open_clip
from PIL import Image
from torch.utils.data import DataLoader, Dataset


def pad_square(img, fill=(124, 116, 104)):
    """Thêm viền thành ảnh vuông. Preprocess mặc định của CLIP cắt vuông ở giữa,
    với ảnh 16:9 của BDD100K sẽ mất ~44% chiều ngang (người ở lề đường bị cắt)."""
    w, h = img.size
    s = max(w, h)
    canvas = Image.new("RGB", (s, s), fill)
    canvas.paste(img, ((s - w) // 2, (s - h) // 2))
    return canvas


class ImageDS(Dataset):
    def __init__(self, paths, preprocess, tiles, pad=True):
        self.paths, self.pre, self.tiles, self.pad = paths, preprocess, tiles, pad

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, i):
        img = Image.open(self.paths[i]).convert("RGB")
        crops = [img]
        if self.tiles:
            # Cắt 4 ô 2x2 để CLIP "nhìn gần" hơn, giúp tìm vật nhỏ (người, xe đạp)
            w, h = img.size
            crops += [img.crop((x, y, x + w // 2, y + h // 2))
                      for y in (0, h // 2) for x in (0, w // 2)]
        if self.pad:
            crops = [pad_square(c) for c in crops]
        return torch.stack([self.pre(c) for c in crops])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--metadata", default="data/metadata.csv")
    ap.add_argument("--out", default="index")
    ap.add_argument("--model", default="ViT-B-32")
    ap.add_argument("--pretrained", default="laion2b_s34b_b79k")
    ap.add_argument("--tiles", action="store_true", help="Embed thêm 4 ô 2x2 cho mỗi ảnh")
    ap.add_argument("--no-pad", action="store_true",
                    help="Không thêm viền vuông (để so sánh với cách cắt giữa mặc định)")
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model, _, preprocess = open_clip.create_model_and_transforms(args.model, pretrained=args.pretrained)
    model = model.to(device).eval()
    print("Preprocess của model (kiểm tra có CenterCrop không):\n", preprocess)

    df = pd.read_csv(args.metadata)
    ds = ImageDS(df["path"].tolist(), preprocess, args.tiles, pad=not args.no_pad)
    dl = DataLoader(ds, batch_size=args.batch, num_workers=args.workers)

    t0, chunks = time.time(), []
    with torch.no_grad(), torch.autocast(device_type=device, enabled=(device == "cuda")):
        for bi, x in enumerate(dl):
            b, t = x.shape[:2]
            feats = model.encode_image(x.view(b * t, *x.shape[2:]).to(device))
            feats = feats / feats.norm(dim=-1, keepdim=True)
            chunks.append(feats.view(b, t, -1).float().cpu().numpy().astype(np.float16))
            if bi % 20 == 0:
                done = min((bi + 1) * args.batch, len(ds))
                print(f"{done}/{len(ds)} ảnh, {time.time() - t0:.0f}s")
    emb = np.concatenate(chunks)
    secs = time.time() - t0

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    np.save(out / "emb.npy", emb)
    (out / "names.txt").write_text("\n".join(df["name"]), encoding="utf-8")
    info = {"model": args.model, "pretrained": args.pretrained, "tiles": args.tiles,
            "pad_square": not args.no_pad, "n_images": len(df), "shape": list(emb.shape), "seconds": round(secs, 1),
            "device": device}
    (out / "info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(f"Xong: {emb.shape} trong {secs:.0f}s ({len(df) / secs:.1f} ảnh/s) trên {device}")


if __name__ == "__main__":
    main()
