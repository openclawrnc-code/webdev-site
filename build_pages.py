#!/usr/bin/env python3
"""build_pages.py — RNC274 ওয়েব নোটবুক জেনারেটর।

ডেটা: data/content.json · থিম: theme/theme.css, theme/app.js · আউটপুট: dist/
বাজেট: প্রতি রানে সর্বোচ্চ --limit পেজ (ডিফল্ট ৫০)। PROGRESS.md ও .build-state.json আপডেট করে।
"""
from __future__ import annotations

import argparse
import html
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "docs"
STATE = ROOT / ".build-state.json"
PROGRESS = ROOT / "PROGRESS.md"


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def page(site: dict, base: str, *, title: str, desc: str, body: str, canonical: str = "",
         active: str = "", extra_head: str = "") -> str:
    lang = site.get("lang", "bn")
    canon = f'\n  <link rel="canonical" href="{esc(site["url"] + canonical)}">' if canonical else ""
    nav_items = [
        ("/", "হোম"), ("/sections/", "বিষয়"), ("/search/", "সার্চ"), ("/about/", "সম্পর্কে"),
    ]
    nav = "".join(
        f'<a href="{base}{p}"{" aria-current=\"page\"" if active == p else ""}>{esc(t)}</a>'
        for p, t in nav_items
    )
    return f"""<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)} — {esc(site["name"])}</title>
  <meta name="description" content="{esc(desc)}">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(desc)}">
  <meta property="og:type" content="website">
  <meta name="color-scheme" content="light dark">
  <link rel="stylesheet" href="{base}/assets/theme.css">{canon}{extra_head}
</head>
<body data-base="{base}">
  <a class="skip" href="#main">মূল অংশে যান</a>
  <header class="site-header">
    <div class="wrap">
      <a class="brand" href="{base}/">{esc(site["name"].split(" ")[0])}<span>{esc(" " + " ".join(site["name"].split(" ")[1:]))}</span></a>
      <nav class="nav" aria-label="প্রধান মেনু">{nav}</nav>
      <button class="theme-btn" data-theme-toggle type="button" aria-label="থিম বদলান">☾ গাঢ়</button>
    </div>
  </header>
  <main id="main">
    <div class="wrap">
{body}
    </div>
  </main>
  <footer class="site-footer">
    <div class="wrap">
      <span>{esc(site["name"])} · {esc(site.get("built", ""))}</span>
      <span><a href="{base}/sitemap.xml">sitemap</a> · <a href="{base}/search/">সার্চ</a></span>
    </div>
  </footer>
  <script type="module" src="{base}/assets/app.js"></script>
</body>
</html>
"""


def article_body(page_data: dict, site: dict, base: str, sections: dict, prev, nxt) -> str:
    sec = sections[page_data["section"]]
    parts = [
        f'<nav class="crumbs" aria-label="পথ"><a href="{base}/">হোম</a> › '
        f'<a href="{base}/{sec["slug"]}/">{esc(sec["title"])}</a></nav>',
        f'<article><h1>{esc(page_data["title"])}</h1>',
        f'<p class="lead">{esc(page_data["summary"])}</p>',
        '<div class="prose">',
    ]
    for s in page_data["sections"]:
        parts.append(f'<h2>{esc(s["h"])}</h2><p>{esc(s["p"])}</p>')
    if page_data.get("code"):
        parts.append(f'<pre><code>{esc(page_data["code"])}</code></pre>')
    tags = "".join(f'<span class="tag">{esc(t)}</span>' for t in page_data.get("tags", []))
    if tags:
        parts.append(f'<p>{tags}</p>')
    parts.append("</div>")
    if prev or nxt:
        p = f'<a class="prev" href="{base}/{sections[prev["section"]]["slug"]}/{prev["slug"]}/">← {esc(prev["title"])}</a>' if prev else "<span></span>"
        n = f'<a class="next" href="{base}/{sections[nxt["section"]]["slug"]}/{nxt["slug"]}/">{esc(nxt["title"])} →</a>' if nxt else "<span></span>"
        parts.append(f'<nav class="pager" aria-label="পূর্ববর্তী/পরবর্তী">{p}{n}</nav>')
    parts.append("</article>")
    return "\n".join(parts)


def card(item: dict, site: dict, base: str) -> str:
    tags = "".join(f'<span class="tag">{esc(t)}</span>' for t in item.get("tags", [])[:3])
    return (f'<div class="card"><h3><a class="stretch" href="{base}/{item["section"]}/{item["slug"]}/">'
            f'{esc(item["title"])}</a></h3><p>{esc(item["summary"])}</p>{tags}</div>')


def write(path: str, text: str, built: list) -> None:
    p = DIST / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    built.append(path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=50, help="এই রানে সর্বোচ্চ কত পেজ (বাজেট)")
    ap.add_argument("--base", default=None, help="সাব-পাথ; ডিফল্ট site.url থেকে")
    ap.add_argument("--clean", action="store_true", help="dist/ মুছে নতুন করে")
    args = ap.parse_args()

    data = json.loads((ROOT / "data" / "content.json").read_text(encoding="utf-8"))
    site = data["site"]
    sections = {s["slug"]: s for s in data["sections"]}
    pages = data["pages"]

    base = args.base
    if base is None:
        from urllib.parse import urlparse
        base = urlparse(site["url"]).path.rstrip("/")
    base = base or ""
    if base and not base.startswith("/"):
        base = "/" + base

    if args.clean and DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(exist_ok=True)

    built: list[str] = []
    # assets
    (DIST / "assets").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "theme" / "theme.css", DIST / "assets" / "theme.css")
    shutil.copy(ROOT / "theme" / "app.js", DIST / "assets" / "app.js")
    (DIST / ".nojekyll").write_text("", encoding="utf-8")

    remaining = args.limit

    # 1. home
    latest = pages[:6]
    sec_cards = "".join(
        f'<div class="card"><h3><a class="stretch" href="{base}/{s["slug"]}/">{esc(s["title"])}</a></h3>'
        f'<p>{esc(s["desc"])}</p><span class="tag">{sum(1 for p in pages if p["section"] == s["slug"])}টি পাঠ</span></div>'
        for s in data["sections"]
    )
    home_body = f"""<section class="hero">
  <h1>{esc(site["tagline"])}</h1>
  <p>{esc(site["description"])}</p>
  <p><a href="{base}/sections/">সব বিষয় দেখুন →</a></p>
</section>
<section aria-labelledby="topics"><h2 id="topics">বিষয়ভিত্তিক</h2><div class="grid">{sec_cards}</div></section>
<section aria-labelledby="latest" style="margin-top:2.5rem"><h2 id="latest">সাম্প্রতিক পাঠ</h2>
<ul class="plain">{"".join(f'<li><a href="{base}/{p["section"]}/{p["slug"]}/">{esc(p["title"])}</a><small>{esc(p["summary"])}</small></li>' for p in latest)}</ul></section>"""
    write("index.html", page(site, base, title=site["name"], desc=site["description"],
          body=home_body, canonical="/", active="/"), built)
    remaining -= 1

    # 2. sections index
    sec_list = "".join(
        f'<li><a href="{base}/{s["slug"]}/">{esc(s["title"])}</a><small>{esc(s["desc"])}</small></li>'
        for s in data["sections"]
    )
    write("sections/index.html", page(site, base, title="সব বিষয়", desc="সাইটের পাঁচটি বিষয়ভাগ",
          body=f'<h1>সব বিষয়</h1><ul class="plain">{sec_list}</ul>', canonical="/sections/", active="/sections/"), built)
    remaining -= 1

    # 3. section hubs
    for s in data["sections"]:
        if remaining <= 0:
            break
        items = [p for p in pages if p["section"] == s["slug"]]
        body = (f'<nav class="crumbs" aria-label="পথ"><a href="{base}/">হোম</a> ›</nav>'
                f'<h1>{esc(s["title"])}</h1><p class="lead">{esc(s["desc"])}</p>'
                f'<div class="grid">{"".join(card(p, site, base) for p in items)}</div>')
        write(f'{s["slug"]}/index.html', page(site, base, title=s["title"], desc=s["desc"],
              body=body, canonical=f'/{s["slug"]}/', active="/sections/"), built)
        remaining -= 1

    # 4. article pages
    for i, p in enumerate(pages):
        if remaining <= 0:
            print(f"BUILD_BUDGET_HIT: {remaining} left, {len(pages) - i} pages pending", file=sys.stderr)
            break
        body = article_body(p, site, base, sections,
                            pages[i - 1] if i else None,
                            pages[i + 1] if i + 1 < len(pages) else None)
        write(f'{p["section"]}/{p["slug"]}/index.html',
              page(site, base, title=p["title"], desc=p["summary"], body=body,
                   canonical=f'/{p["section"]}/{p["slug"]}/', active="/sections/"), built)
        remaining -= 1

    # 5. search, about, 404
    search_body = f"""<h1>সার্চ</h1>
<div class="search">
  <label class="skip" for="q">খোঁজার শব্দ</label>
  <input id="q" type="search" placeholder="যেমন: ফর্ম, ক্যাশ, grid…" autocomplete="off">
</div>
<p id="status" aria-live="polite"></p>
<ul class="plain" id="results"></ul>"""
    write("search/index.html", page(site, base, title="সার্চ", desc="সাইটের সব পাঠে খুঁজুন",
          body=search_body, canonical="/search/", active="/search/"), built)

    about_body = f"""<h1>সম্পর্কে</h1>
<div class="prose">
  <p>এই সাইটটি {esc(site["name"])} — ওয়েব ডেভেলপমেন্টের ছোট ছোট পাঠের সংগ্রহ। প্রতিটি পেজ ডেটা থেকে তৈরি,
  একটাই টেমপ্লেট আর একটাই থিম। কোনোটিই হাতে লেখা HTML নয়।</p>
  <p>সাইটটি স্ট্যাটিক: জাভাস্ক্রিপ্ট ছাড়াও পড়া যায়, সার্ভার খরচ নেই, GitHub Pages-এ হোস্ট করা।</p>
  <h2>কীভাবে বানানো</h2>
  <p>পাঁচ ধাপ: ডেটা (<code>content.json</code>) → ডিজাইন টোকেন → জেনারেটর (এই বিল্ড) → সার্চ/API → যাচাই।
  একই ছাঁচে ৩০০+ পেজ পর্যন্ত বাড়ানো যাবে, কারণ পেজের সংখ্যা ডেটার সংখ্যার সমান।</p>
  <p>রচনা ও নির্মাণ: {esc(site.get("author", ""))} · আপডেট: {esc(site.get("built", ""))}</p>
</div>"""
    write("about/index.html", page(site, base, title="সম্পর্কে", desc="সাইটটি কীভাবে বানানো হয়েছে",
          body=about_body, canonical="/about/", active="/about/"), built)

    write("404.html", page(site, base, title="পেজ পাওয়া যায়নি", desc="৪০৪",
          body=f'<h1>৪০৪</h1><p class="lead">এই ঠিকানায় কোনো পেজ নেই। '
               f'<a href="{base}/search/">সার্চ করুন</a> বা <a href="{base}/">হোমে ফিরুন</a>।</p>'), built)

    # 6. sitemap, robots, search index
    urls = ["/", "/sections/", "/search/", "/about/"]
    urls += [f'/{s["slug"]}/' for s in data["sections"]]
    urls += [f'/{p["section"]}/{p["slug"]}/' for p in pages]
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    sm = ('<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"  <url><loc>{esc(site['url'] + u)}</loc><lastmod>{today}</lastmod></url>\n" for u in urls)
          + "</urlset>\n")
    write("sitemap.xml", sm, built)
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {site['url']}/sitemap.xml\n", built)
    index = [{"title": p["title"], "summary": p["summary"], "tags": p.get("tags", []),
              "url": f'/{p["section"]}/{p["slug"]}/'} for p in pages]
    write("search-index.json", json.dumps(index, ensure_ascii=False), built)

    # state + progress
    STATE.write_text(json.dumps({"built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                 "pages": len(built), "files": built}, ensure_ascii=False, indent=1),
                     encoding="utf-8")
    total_expected = 6 + len(data["sections"]) + len(pages)
    PROGRESS.write_text(
        f"""# PROGRESS — webdev-site

**শেষ বিল্ড:** {today} · {len(built)} ফাইল · মোট লক্ষ্য {total_expected} পেজ

| ধাপ | লক্ষ্য | অবস্থা |
|---|---|---|
| ডেটা | content.json — সব পেজের লেখা ডেটায় | ✅ {len(pages)} পেজ, {len(data["sections"])} বিষয় |
| ডিজাইন | ৩ কম্পোনেন্ট + টোকেন | ✅ কার্ড/বাটন/প্রস, লাইট+ডার্ক |
| জেনারেটর | build_pages.py, ৫০ পেজ/রান | ✅ {len(built)} ফাইল তৈরি |
| সার্চ | ক্লায়েন্ট-সাইড ইনডেক্স | ✅ search-index.json |
| যাচাই | লিংক/কাঠামো/HTTP চেক | verify.py চালান |

## পরবর্তী ধাপ
- আরও পেজ: `content.json`-এ যোগ করে `python3 build_pages.py --limit 50`
- সার্চ ইনডেক্স বাড়ে নিজে থেকেই (ডেটা থেকেই তৈরি)
- সার্ভার-সাইড API দরকার হলে FastAPI + SQLite (Project 1, ধাপ ৪)
""", encoding="utf-8")

    print(f"BUILT {len(built)} files → {DIST} (base='{base}')")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
