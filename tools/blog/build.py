"""
Builds the blog list page (website/blog/index.html) from posts.json.

    python tools/blog/build.py

Each post is a card that links to its own page (for example website/process/).
To add a post: make its page, then add it to the top of "posts" in posts.json and run this script.
Both languages are written into the HTML; CSS shows the one that matches <html lang>.
"""

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WEBSITE = ROOT / "website"
DATA = json.loads((Path(__file__).parent / "posts.json").read_text(encoding="utf-8"))
SITE_URL = "https://sotheasilver.com"


def esc(text):
    return html.escape(text, quote=True)


def bi(pair, tag="span"):
    return (
        f'<{tag} class="t-en" lang="en">{esc(pair["en"])}</{tag}>'
        f'<{tag} class="t-km" lang="km">{esc(pair["km"])}</{tag}>'
    )


def card(post):
    return (
        '<li class="bl-card">'
        f'<a href="../{esc(post["url"])}">'
        f'<span class="bl-photo"><img src="../{esc(post["image"])}" alt="{esc(post["imageAlt"])}" loading="lazy" width="720" height="480"></span>'
        '<span class="bl-body">'
        f'<span class="bl-title">{bi(post["title"])}</span>'
        f'<span class="bl-excerpt">{bi(post["excerpt"])}</span>'
        f'<span class="bl-read">{bi(DATA["ui"]["read"])} <span aria-hidden="true">→</span></span>'
        "</span></a></li>"
    )


def page():
    p = DATA["page"]
    ui = DATA["ui"]
    listing = {
        "@context": "https://schema.org",
        "@type": "Blog",
        "name": "Sothea Khmer Silver Handicrafts Blog",
        "url": f"{SITE_URL}/blog/",
        "inLanguage": ["en", "km"],
        "blogPost": [
            {"@type": "BlogPosting", "headline": post["title"]["en"], "url": f"{SITE_URL}/{post['url']}",
             "image": f"{SITE_URL}/{post['image']}"}
            for post in DATA["posts"]
        ],
    }
    title = "Blog | Sothea Khmer Silver Handicrafts"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="{esc(p["metaDescription"])}">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="canonical" href="{SITE_URL}/blog/">
<link rel="icon" type="image/png" href="../images/logo.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Sothea Khmer Silver Handicrafts">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{esc(p["metaDescription"])}">
<meta property="og:url" content="{SITE_URL}/blog/">
<meta property="og:image" content="{SITE_URL}/{DATA["posts"][0]["image"].replace("-sm.jpg", ".jpg")}">
<script>
  // Apply the saved language and theme before the page paints, so it never flashes.
  try {{
    var l = localStorage.getItem("sothea-lang"); if (l === "km") document.documentElement.lang = "km";
    var t = localStorage.getItem("sothea-theme"); if (t === "dark" || t === "light") document.documentElement.dataset.theme = t;
  }} catch (e) {{}}
</script>
<script type="application/ld+json">{json.dumps(listing, ensure_ascii=False)}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Marcellus&amp;family=Hanken+Grotesk:wght@400;500;600&amp;family=Moul&amp;family=Kantumruy+Pro:wght@400;500;600&amp;display=swap">
<link rel="stylesheet" href="../css/process-tokens.css">
<link rel="stylesheet" href="../css/process-page.css">
<link rel="stylesheet" href="../css/process-section.css">
<link rel="stylesheet" href="../css/blog.css">
</head>
<body>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="../">
      <img src="../images/logo.png" alt="Sothea Khmer Silver Handicrafts logo" width="300" height="375">
      <span class="brand-names">
        <span class="brand-km">សុទ្ធា សិប្បកម្មប្រាក់ខ្មែរ</span>
        <span class="brand-en">Sothea Khmer Silver Handicrafts</span>
      </span>
    </a>
    <div class="header-right">
      <a class="back" href="../">{bi(ui["back"])}</a>
      <div class="toggles">
        <button class="theme" id="theme-toggle" type="button" aria-label="Switch theme"></button>
        <button class="lang" id="lang-toggle" type="button" aria-label="ប្តូរទៅភាសាខ្មែរ"><span class="km-label">ខ្មែរ</span></button>
      </div>
    </div>
  </div>
</header>

<main>
  <header class="pb-hero">
    <div class="wrap">
      <h1>{bi(p["title"])}</h1>
      <p class="pb-intro">{bi(p["intro"])}</p>
    </div>
  </header>
  <div class="wrap bl-wrap">
    <ul class="bl-list">
      {"".join(card(post) for post in DATA["posts"])}
    </ul>
  </div>
</main>

<footer class="site-footer">
  <div class="wrap">
    <span>© 2026 Sothea Khmer Silver Handicrafts</span>
    <span class="km-name">សុទ្ធា សិប្បកម្មប្រាក់ខ្មែរ</span>
  </div>
</footer>
<script src="../js/process-page.js" defer></script>
</body>
</html>
"""


def update_sitemap():
    path = WEBSITE / "sitemap.xml"
    xml = path.read_text(encoding="utf-8")
    xml = re.sub(r"\s*<url>\s*<loc>https://sotheasilver.com/blog/</loc>.*?</url>", "", xml, flags=re.S)
    entry = (f"\n  <url>\n    <loc>{SITE_URL}/blog/</loc>\n    <changefreq>monthly</changefreq>\n"
             "    <priority>0.7</priority>\n  </url>")
    xml = xml.replace("\n</urlset>", entry + "\n</urlset>")
    path.write_text(xml, encoding="utf-8")


def main():
    (WEBSITE / "blog").mkdir(exist_ok=True)
    (WEBSITE / "blog" / "index.html").write_text(page(), encoding="utf-8")
    update_sitemap()
    print(f"Built website/blog/index.html with {len(DATA['posts'])} post(s).")


if __name__ == "__main__":
    main()
