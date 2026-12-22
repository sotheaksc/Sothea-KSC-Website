"""Prepare website photos: even brightness for new shoots, golden សធ mark on every photo.

Usage (from the repo root):
    python3 tools/photos/build.py --new "path/to/Photos 21-Dec-26" --edit-out "path/to/Photos 21-Dec-26/edit"

What it does:
  1. New shoot: each photo listed in catalog.json gets match_brightness (unless
     the product sets "keepExposure": true), the mark, and is saved to
     website/images/p/<short-name>.jpg.
  2. Photos already on the website get the mark once. Files that already have
     it are listed in marked.txt, so running the script again never adds a
     second mark.
  3. Adds the new products and categories to the website's built-in list
     (used when Sanity cannot be reached).
"""
import argparse
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).parent))
from imaging import add_mark, cover_visible_box, match_brightness  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "website"
IMAGES = SITE / "images"
HERE = Path(__file__).parent
MARKED = HERE / "marked.txt"

# Where each kind of photo is shown on the site: (frame width, frame height) in
# CSS pixels, measured on a desktop screen. The mark is sized and placed for it.
PRODUCT_CARD = (269, 336)
CRAFT_CARD = (364, 364)
SERVICE_CARD = (367, 230)
SIGN_WIDTH = 466
PROCESS_FIGURE_WIDTH = 760

# Service card photos made from a new-shoot photo: file -> (source photo, crop box).
SERVICE_PHOTOS = {
    "services-chrome.jpg": ("handbag chrome gold 2.jpg", (0, 437, 960, 1037)),
}
FORM_FIGURE_WIDTH = 520


def load_marked() -> set:
    if not MARKED.exists():
        return set()
    return {line.strip() for line in MARKED.read_text(encoding="utf-8").splitlines() if line.strip()}


def save(img: Image.Image, path: Path, quality: int = 88) -> None:
    img.save(path, "JPEG", quality=quality, optimize=True, progressive=True)


def mark_in_frame(img: Image.Image, frame, only_cropped: bool = False) -> Image.Image:
    box, shown_w = cover_visible_box(*img.size, *frame)
    return add_mark(img, shown_w, box, only_cropped)


def mark_full(img: Image.Image, shown_width: float) -> Image.Image:
    return add_mark(img, shown_width)


def process_new(folder: Path, catalog: dict, marked: set, edit_out: Path = None) -> list:
    """Edit each new photo listed in catalog.json (by its file name in folder)."""
    written = []
    if edit_out:
        edit_out.mkdir(parents=True, exist_ok=True)
    for product in catalog["newProducts"]:
        for source_name, name in product["photos"]:
            img = ImageOps.exif_transpose(Image.open(folder / source_name)).convert("RGB")
            if not product.get("keepExposure"):
                img = match_brightness(img)
            img = mark_in_frame(img, PRODUCT_CARD)
            rel = f"p/{name}.jpg"
            save(img, IMAGES / rel)
            if edit_out:
                save(img, edit_out / source_name, quality=92)
            marked.add(rel)
            written.append(rel)
    for target, (source_name, box) in SERVICE_PHOTOS.items():
        img = ImageOps.exif_transpose(Image.open(folder / source_name)).convert("RGB")
        img = mark_in_frame(match_brightness(img).crop(box), SERVICE_CARD, only_cropped=True)
        save(img, IMAGES / target)
        marked.add(target)
        written.append(target)
    return written


def mark_existing(marked: set) -> list:
    jobs = []
    for f in sorted((IMAGES / "p").glob("*.jpg")):
        jobs.append((f, lambda im: mark_in_frame(im, PRODUCT_CARD)))
    for name in ("a1.jpg", "b34.jpg", "b14.jpg"):          # craft photos in Sanity
        jobs.append((IMAGES / name, lambda im: mark_in_frame(im, CRAFT_CARD, only_cropped=True)))
    jobs.append((IMAGES / "sign.jpg", lambda im: mark_full(im, SIGN_WIDTH)))

    process = IMAGES / "process"
    for f in sorted(process.glob("*.jpg")):
        big_width = 1400 if f.name.startswith("form-") else 2000
        figure = FORM_FIGURE_WIDTH if f.name.startswith("form-") else PROCESS_FIGURE_WIDTH
        if f.name == "process-in-order.jpg":
            big_width = Image.open(f).size[0]
        # Small copies share the big photo's look: same mark size relative to width.
        shown = figure * Image.open(f).size[0] / big_width
        jobs.append((f, lambda im, s=shown: mark_full(im, s)))

    done = []
    for path, apply in jobs:
        rel = path.relative_to(IMAGES).as_posix()
        if rel in marked:
            continue
        img = Image.open(path).convert("RGB")
        save(apply(img), path, quality=90)
        marked.add(rel)
        done.append(rel)
    return done


def js_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def update_fallback(catalog: dict) -> None:
    """Add new categories and products to the built-in list in index.html."""
    html_path = SITE / "index.html"
    html = html_path.read_text(encoding="utf-8")

    for cat in catalog["newCategories"]:
        if f'"{cat["key"]}": {{' in html:
            continue
        anchor = re.search(r'\n(    "' + re.escape(cat["after"]) + r'": \{[^\n]*\})(,?)\n', html)
        line = f'    "{cat["key"]}": {{ km: {js_str(cat["km"])}, en: {js_str(cat["en"])} }}'
        html = html[:anchor.start(1)] + anchor.group(1) + ",\n" + line + anchor.group(2) + html[anchor.end(2):]

    category_after = {c["key"]: c["after"] for c in catalog["newCategories"]}
    entry_re = re.compile(r'    \{ cat: "([\w-]+)".*?\] \}', re.S)

    start = html.index("  let ITEMS = [")
    end = html.index("\n  ];", start)
    block = html[start:end]
    for product in sorted(catalog["newProducts"], key=lambda p: p["order"]):
        if f'"p/{product["photos"][0][1]}"' in block:
            continue
        imgs = ", ".join(f'"p/{name}"' for _, name in product["photos"])
        entry = (
            f'    {{ cat: "{product["cat"]}", imgs: [{imgs}],\n'
            f'      km: [{js_str(product["km"][0])}, {js_str(product["km"][1])}],\n'
            f'      en: [{js_str(product["en"][0])}, {js_str(product["en"][1])}] }}'
        )
        # Place it after the last piece of its category (or of the category
        # a new category follows), so the built-in list keeps the page order.
        cat = product["cat"]
        matches = [m for m in entry_re.finditer(block) if m.group(1) == cat]
        while not matches and cat in category_after:
            cat = category_after[cat]
            matches = [m for m in entry_re.finditer(block) if m.group(1) == cat]
        at = matches[-1].end() if matches else len(block.rstrip())
        block = block[:at] + ",\n" + entry + block[at:]
    html = html[:start] + block + html[end:]
    html_path.write_text(html, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--new", type=Path, help="folder with the new photos, named as in catalog.json")
    parser.add_argument("--edit-out", type=Path, help="also save the edited new photos here, with their own names")
    args = parser.parse_args()

    catalog = json.loads((HERE / "catalog.json").read_text(encoding="utf-8"))
    marked = load_marked()

    existing = mark_existing(marked)
    new = process_new(args.new, catalog, marked, args.edit_out) if args.new else []
    update_fallback(catalog)

    MARKED.write_text("\n".join(sorted(marked)) + "\n", encoding="utf-8")
    print(f"marked {len(existing)} existing photos, prepared {len(new)} new photos")


if __name__ == "__main__":
    main()
