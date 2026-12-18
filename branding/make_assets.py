#!/usr/bin/env python3
"""Generate DocSort brand assets (PNG, ICO) with Pillow.

Run with Pillow available:
    py branding/make_assets.py
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent / "assets"
OUT.mkdir(parents=True, exist_ok=True)

BG = "#2B2159"
BG_DARK = "#1A1438"
ACCENT = "#2EC4B6"
PAPER = "#FFFFFF"
PAPER_BACK = "#2EC4B6"
LINE = "#64748B"
LINE_SOFT = "#CBD5E1"


def _draw_mark(size: int, *, maskable: bool = False, full_bleed: bool = False) -> Image.Image:
    """Draw the DocSort mark: stacked document sheets plus an turquoise check badge."""
    scale = 4
    w = size * scale
    img = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    if full_bleed:
        d.rectangle([0, 0, w, w], fill=BG)
        bg = BG
    else:
        d.rounded_rectangle([0, 0, w - 1, w - 1], radius=int(w * 0.23), fill=BG)
        bg = BG

    # Subtle inner glow circle
    glow = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse(
        [int(w * 0.08), int(w * 0.06), int(w * 0.92), int(w * 0.90)],
        fill=(255, 255, 255, 12),
    )
    img.alpha_composite(glow)
    d = ImageDraw.Draw(img)

    # Design is authored on a 512 grid; maskable keeps a safe margin.
    factor = 0.72 if maskable else 1.0
    s = (w / 512.0) * factor
    ox = (w - 512 * s) / 2.0
    oy = (w - 512 * s) / 2.0

    def p(x: float, y: float) -> tuple[int, int]:
        return (int(round(ox + x * s)), int(round(oy + y * s)))

    def rr(x0: float, y0: float, x1: float, y1: float, r: float, fill: str) -> None:
        d.rounded_rectangle([*p(x0, y0), *p(x1, y1)], radius=int(r * s), fill=fill)

    # Back sheet (amber) peeking to the upper right
    rr(176, 86, 386, 376, 22, PAPER_BACK)
    # Front sheet
    rr(116, 106, 354, 424, 24, PAPER)
    # Folded top-right corner of the front sheet
    fold = [p(310, 106), p(354, 106), p(354, 150)]
    d.polygon(fold, fill="#E2E8F0")
    d.line(fold + [fold[0]], fill="#CBD5E1", width=max(1, int(3 * s)))

    # Text lines
    rr(154, 176, 302, 190, 7, LINE)
    rr(154, 218, 316, 232, 7, LINE)
    rr(154, 260, 280, 274, 7, LINE)
    rr(154, 302, 246, 316, 7, LINE_SOFT)

    # Amber check badge
    cx, cy, rad = 382, 382, 86
    d.ellipse(
        [*p(cx - rad, cy - rad), *p(cx + rad, cy + rad)],
        fill=ACCENT,
        outline=BG,
        width=max(1, int(14 * s)),
    )
    check = [p(342, 384), p(371, 413), p(427, 347)]
    d.line(check, fill=BG_DARK, width=max(2, int(22 * s)), joint="curve")
    for pt in (check[0], check[-1]):
        r = max(1, int(11 * s))
        d.ellipse([pt[0] - r, pt[1] - r, pt[0] + r, pt[1] + r], fill=BG_DARK)

    return img.resize((size, size), Image.Resampling.LANCZOS)


def save_png(name: str, size: int, **kwargs) -> None:
    _draw_mark(size, **kwargs).save(OUT / name, "PNG", optimize=True)


def main() -> None:
    # Navbar / login logo: crisp square mark.
    save_png("logo.png", 512)

    # PWA icons.
    save_png("icon-192.png", 192)
    save_png("icon-512.png", 512)
    save_png("icon-512-maskable.png", 512, maskable=True, full_bleed=True)
    save_png("apple-touch-icon.png", 180, maskable=True, full_bleed=True)

    # Multi-resolution favicon.
    ico = _draw_mark(256)
    ico.save(OUT / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])

    for f in sorted(OUT.iterdir()):
        print(f"{f.name}: {f.stat().st_size} bytes")


if __name__ == "__main__":
    main()
