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


def _mark_layer(font_px: int) -> Image.Image:
    """The letters alone, cropped tight to their ink, on a transparent layer."""
    font = ImageFont.truetype(str(FONT_PATH), font_px, layout_engine=ImageFont.Layout.RAQM)
    pad = font_px
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    x0, y0, x1, y1 = probe.textbbox((0, 0), MARK_TEXT, font=font)
    layer = Image.new("RGBA", (x1 - x0 + 2 * pad, y1 - y0 + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((pad - x0, pad - y0), MARK_TEXT, font=font, fill=MARK_GOLD + (255,))
    return layer.crop(layer.getchannel("A").getbbox())


def add_mark(img: Image.Image, shown_width: float, visible_box=None, only_cropped: bool = False) -> Image.Image:
    """Draw the mark at the bottom right, the same distance from the bottom edge
    as from the right edge.

    shown_width: how many CSS pixels wide the photo is where it is shown, so the
        letters come out at half the site's 18px mark size there.
    visible_box: (left, top, right, bottom) of the part of the photo a cropped
        card shows. The mark is kept inside it, and the two gaps are measured
        from the photo's own edges, so they are equal in the full photo.
    only_cropped: the photo is never shown whole (craft and service cards), so
        the two gaps are made equal inside the visible part instead.
    """
    img = img.convert("RGB")
    w, h = img.size
    font_px = max(10, round(SITE_MARK_FONT_PX * MARK_SCALE * w / shown_width))
    mark = _mark_layer(font_px)

    base_gap = font_px * 0.75
    left, top, right, bottom = visible_box or (0, 0, w, h)
    if only_cropped:
        gap = round(base_gap)
        img.paste(mark, (round(right) - gap - mark.width, round(bottom) - gap - mark.height), mark)
        return img

    # Keep clear of what a card crops off the bottom. A side crop (landscape
    # photos in portrait cards) is ignored, so the mark never floats mid-photo.
    hidden_bottom = h - bottom
    gap = round(max(base_gap, hidden_bottom + font_px * 0.5))
    img.paste(mark, (w - gap - mark.width, h - gap - mark.height), mark)
    return img


def cover_visible_box(w: int, h: int, box_w: float, box_h: float):
    """Part of a w x h photo that object-fit: cover shows in a box_w x box_h frame."""
    scale = max(box_w / w, box_h / h)
    vis_w, vis_h = box_w / scale, box_h / scale
    left, top = (w - vis_w) / 2, (h - vis_h) / 2
    return (left, top, left + vis_w, top + vis_h), w * scale
