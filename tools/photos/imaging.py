"""Shared photo helpers for the Sothea website.

match_brightness: evens out exposure so new photos sit with the existing set.
    It only scales how light or dark each pixel is (same factor on R, G and B),
    so the colour of the silver, gold or copper never shifts.
add_mark: draws the golden សធ letters at the bottom right, at half the size of the
    សធ mark on the website where the photo is shown.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

MARK_TEXT = "សធ"
MARK_GOLD = (214, 179, 102)        # the site's gold on dark backgrounds (#d6b366)
SITE_MARK_FONT_PX = 18             # .stamp font-size on the website
MARK_SCALE = 0.5                   # photos carry the mark at half the website mark size
MARK_WIDTH_PER_FONT_PX = 36.3 / 18 # measured width of the letters on the site

# Targets taken from the 75 photos already on the website.
TARGET_BACKGROUND = 9.0            # median brightness (0-255) of the dark cloth
TARGET_HIGHLIGHT = 190.0           # 99th percentile: the brightest silver
MAX_GAIN, MIN_GAIN = 1.20, 0.85    # never push a photo too far either way

FONT_PATH = Path(__file__).with_name("moul-khmer.ttf")


def _luma(rgb: np.ndarray) -> np.ndarray:
    return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114


def match_brightness(img: Image.Image) -> Image.Image:
    rgb = np.asarray(img.convert("RGB"), dtype=np.float32)
    y = _luma(rgb)
    p50, p99 = np.percentile(y, [50, 99])

    # Black point: pull the background down to the target, never below 0.
    black = max(0.0, min(p50 - TARGET_BACKGROUND, 14.0))
    gain = float(np.clip(TARGET_HIGHLIGHT / max(p99 - black, 1.0), MIN_GAIN, MAX_GAIN))

    new_y = np.clip((y - black) * gain, 0, 255)
    ratio = np.where(y > 0.5, new_y / np.maximum(y, 0.5), 0.0)[..., None]
    out = np.clip(rgb * ratio, 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGB")


def add_mark(img: Image.Image, shown_width: float, visible_box=None) -> Image.Image:
    """Draw the mark.

    shown_width: how many CSS pixels wide the photo is where it is shown, so the
        letters come out at the site's 18px mark size there.
    visible_box: (left, top, right, bottom) of the part of the photo a cropped
        card shows, so the mark stays inside it. Defaults to the whole photo.
    """
    img = img.convert("RGB")
    w, h = img.size
    font_px = max(10, round(SITE_MARK_FONT_PX * MARK_SCALE * w / shown_width))
    font = ImageFont.truetype(str(FONT_PATH), font_px, layout_engine=ImageFont.Layout.RAQM)

    left, top, right, bottom = visible_box or (0, 0, w, h)
    margin = round(font_px * 0.75)
    draw = ImageDraw.Draw(img)
    x0, y0, x1, y1 = draw.textbbox((0, 0), MARK_TEXT, font=font)
    x = right - margin - (x1 - x0) - x0
    y = bottom - margin - (y1 - y0) - y0
    draw.text((x, y), MARK_TEXT, font=font, fill=MARK_GOLD)
    return img


def cover_visible_box(w: int, h: int, box_w: float, box_h: float):
    """Part of a w x h photo that object-fit: cover shows in a box_w x box_h frame."""
    scale = max(box_w / w, box_h / h)
    vis_w, vis_h = box_w / scale, box_h / scale
    left, top = (w - vis_w) / 2, (h - vis_h) / 2
    return (left, top, left + vis_w, top + vis_h), w * scale
