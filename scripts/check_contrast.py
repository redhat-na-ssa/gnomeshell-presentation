"""Colour-vision check: build contact sheets of slide PNGs as seen with
normal vision, grayscale, protanopia, deuteranopia and tritanopia.

Usage: check_contrast.py PAGE [PAGE ...]
Reads dist/png/s.NNN.png (make png), writes dist/cvd/s.NNN.png.
CVD matrices: Machado, Oliveira & Fernandes (2009), severity 1.0, linear RGB.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "dist" / "png", ROOT / "dist" / "cvd"

MATRICES = {
    "protanopia": [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
    "deuteranopia": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
    "tritanopia": [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]],
}


def to_linear(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def to_srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)


def simulate(img, name):
    a = np.asarray(img.convert("RGB"), dtype=float) / 255
    lin = to_linear(a)
    if name == "grayscale":
        y = lin @ np.array([0.2126, 0.7152, 0.0722])
        lin = np.stack([y, y, y], axis=-1)
    elif name != "normal":
        lin = lin @ np.array(MATRICES[name]).T
    return Image.fromarray((to_srgb(lin) * 255 + 0.5).astype("uint8"))


def main(pages):
    OUT.mkdir(parents=True, exist_ok=True)
    names = ["normal", "grayscale", "protanopia", "deuteranopia", "tritanopia"]
    for n in pages:
        src = SRC / f"s.{int(n):03d}.png"
        img = Image.open(src).convert("RGB")
        w, h = img.size
        cols, pad = 2, 10
        rows = (len(names) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * w + (cols + 1) * pad, rows * (h + 30) + pad), "#444")
        draw = ImageDraw.Draw(sheet)
        for i, name in enumerate(names):
            x, y = pad + (i % cols) * (w + pad), pad + (i // cols) * (h + 30)
            draw.text((x, y + 4), name, fill="white")
            sheet.paste(simulate(img, name), (x, y + 22))
        dest = OUT / f"s.{int(n):03d}.png"
        sheet.save(dest)
        print(dest)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
