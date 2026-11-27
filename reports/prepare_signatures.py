"""
prepare_signatures.py -- turn photos of pen signatures into clean, cropped, transparent PNGs.

Keeps only blue/violet ink pixels (drops white paper, grey shadows and the black ruled lines),
crops to the ink and writes reports/private/sig_<name>.png. reports/private/ is git-ignored:
signatures are personal data and must not go to GitHub.

usage:
  python reports/prepare_signatures.py devansh=PATH anamika=PATH abhinav=PATH
"""

import os
import sys

import numpy as np
from PIL import Image, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "private")


def clean(path):
    rgb = np.asarray(Image.open(path).convert("RGB")).astype(int)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    # ink = clearly bluer than red/green and darker than the paper
    blueness = b - np.maximum(r, g)
    mask = (blueness > 18) & ((r + g + b) / 3 < 200)
    # crop to rows/columns that contain a few ink pixels (ignores single noisy dots)
    rows = np.where(mask.sum(axis=1) > 2)[0]
    cols = np.where(mask.sum(axis=0) > 2)[0]
    if len(rows) == 0 or len(cols) == 0:
        raise SystemExit(f"no ink found in {path}")
    pad = 12
    y0, y1 = max(rows[0] - pad, 0), min(rows[-1] + pad, mask.shape[0])
    x0, x1 = max(cols[0] - pad, 0), min(cols[-1] + pad, mask.shape[1])
    strength = np.clip((blueness[y0:y1, x0:x1] - 10) * 14, 0, 255)
    strength[~mask[y0:y1, x0:x1]] = 0
    out = np.zeros((y1 - y0, x1 - x0, 4), dtype=np.uint8)
    out[..., 0], out[..., 1], out[..., 2] = 20, 30, 140  # dark blue ink
    # thin ballpoint strokes: thicken by one pixel so they stay visible when scaled down
    alpha = Image.fromarray(strength.astype(np.uint8), "L").filter(ImageFilter.MaxFilter(3))
    out[..., 3] = np.asarray(alpha)
    return Image.fromarray(out, "RGBA")


def main(args):
    os.makedirs(OUT, exist_ok=True)
    for a in args:
        name, path = a.split("=", 1)
        img = clean(path)
        dst = os.path.join(OUT, f"sig_{name}.png")
        img.save(dst)
        print("wrote", dst, img.size)


if __name__ == "__main__":
    main(sys.argv[1:])
