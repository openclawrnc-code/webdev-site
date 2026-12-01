#!/usr/bin/env python3
"""verify.py — docs/ যাচাই: কাঠামো, ভাঙা লিংক, অ্যাসেট, সার্চ ইনডেক্স, (ঐচ্ছিক) HTTP।

চালান: python3 verify.py [--base /webdev-site] [--http]
শেষ লাইনে VERIFY_OK বা VERIFY_FAIL; exit code 0/1।
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timezone
from functools import partial
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "docs"
REPORT = ROOT / "VERIFY.md" if False else ROOT / "verify-last.txt"


class Doc(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = {"h1": 0, "title": 0, "meta_desc": 0, "main": 0, "img": []}
        self.links, self.scripts, self.styles = [], [], []
        self._in_title = False
        self.has_lang = False
        self.doctype = False

    def handle_decl(self, decl):
        if decl.lower().startswith("doctype"):
            self.doctype = True

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html" and a.get("lang"):
            self.has_lang = True
        elif tag == "title":
            self.tags["title"] += 1
            self._in_title = True
        elif tag == "meta" and a.get("name") == "description":
            self.tags["meta_desc"] += 1
        elif tag == "h1":
            self.tags["h1"] += 1
        elif tag == "main":
            self.tags["main"] += 1
        elif tag == "img":
            self.tags["img"].append(a.get("alt"))
        elif tag == "link" and a.get("rel") == "stylesheet":
            self.styles.append(a.get("href", ""))
        elif tag == "script":
            self.scripts.append(a.get("src", ""))
        if tag == "a":
            self.links.append(a.get("href", ""))

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="/webdev-site")
    ap.add_argument("--http", action="store_true")
    args = ap.parse_args()
    base = args.base.rstrip("/")

    problems: list[str] = []
    pages = sorted(DIST.rglob("*.html"))
    if not pages:
        print("VERIFY_FAIL: docs/ খালি")
        return 1

    for p in pages:
        rel = p.relative_to(DIST).as_posix()
        text = p.read_text(encoding="utf-8")
        d = Doc()
        d.feed(text)
        if not d.doctype:
            problems.append(f"{rel}: <!doctype html> নেই")
        if not d.has_lang:
            problems.append(f"{rel}: html lang নেই")
        if d.tags["title"] != 1:
            problems.append(f"{rel}: title {d.tags['title']}টি (১ দরকার)")
        if d.tags["meta_desc"] != 1:
            problems.append(f"{rel}: meta description নেই")
        if rel != "404.html" and d.tags["h1"] != 1:
            problems.append(f"{rel}: h1 {d.tags['h1']}টি (১ দরকার)")
        if d.tags["main"] != 1:
            problems.append(f"{rel}: main {d.tags['main']}টি (১ দরকার)")
        if "{{" in text:
            problems.append(f"{rel}: টেমপ্লেট চলক বসেনি ({{{{)")
        if "None" in text and "NoneType" in text:
            problems.append(f"{rel}: NoneType লিক")
        for alt in d.tags["img"]:
            if alt is None:
                problems.append(f"{rel}: alt অ্যাট্রিবিউট নেই")
        for href in d.links + d.styles + d.scripts:
            if not href or href.startswith(("#", "http", "mailto:", "data:")):
                continue
            target = href[len(base):] if base and href.startswith(base) else href
            target = target.split("?")[0].split("#")[0]
            if not target:
                continue
            if target.startswith("/"):
                fp = DIST / target.lstrip("/")
            else:
                fp = (p.parent / target)
            if target.endswith("/") or fp.is_dir():
                fp = fp / "index.html"
            if not fp.exists():
                problems.append(f"{rel}: ভাঙা লিংক {href}")

    # search index consistency
    idx = DIST / "search-index.json"
    if not idx.exists():
        problems.append("search-index.json নেই")
    else:
        entries = json.loads(idx.read_text(encoding="utf-8"))
        if not entries:
            problems.append("search-index.json খালি")
        for e in entries:
            if not (DIST / e["url"].strip("/") / "index.html").exists():
                problems.append(f"search-index: {e['url']} → ফাইল নেই")

    for req in ("sitemap.xml", "robots.txt", ".nojekyll", "assets/theme.css", "assets/app.js"):
        if not (DIST / req).exists():
            problems.append(f"নেই: {req}")

    http_line = "skipped"
    if args.http and not problems:
        tmp = Path(tempfile.mkdtemp(prefix="webdev-site-serve-"))
        (tmp / base.strip("/")).symlink_to(DIST, target_is_directory=True)
        handler = partial(SimpleHTTPRequestHandler, directory=str(tmp))
        srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        codes = []
        for path in ["/", "/sections/", "/search/", "/about/", "/foundations/",
                     "/foundations/forms/", "/ship/github-pages/", "/search-index.json",
                     "/assets/theme.css"]:
            url = f"http://127.0.0.1:{port}{base}{path}"
            r = subprocess.run(["curl", "-s", "-o", "/dev/null", "-m", "8", "-w", "%{http_code}", url],
                               capture_output=True, text=True)
            code = r.stdout.strip()
            codes.append((path, code))
            if code != "200":
                problems.append(f"HTTP {code} {path}")
        srv.shutdown()
        http_line = " ".join(f"{c}" for _, c in codes)

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"# VERIFY — {stamp}", f"pages={len(pages)} base='{base}' http=[{http_line}]", ""]
    if problems:
        lines += [f"- {x}" for x in problems]
    else:
        lines.append("- সব পেজ: doctype/lang/title/description/এক h1/এক main ✓")
        lines.append("- সব অভ্যন্তরীণ লিংক ও অ্যাসেট পাওয়া গেছে ✓")
        lines.append("- search-index প্রতিটি এন্ট্রির ফাইল আছে ✓")
    lines.append("")
    lines.append("VERIFY_OK" if not problems else f"VERIFY_FAIL ({len(problems)} সমস্যা)")
    out = "\n".join(lines)
    (ROOT / "verify-last.txt").write_text(out, encoding="utf-8")
    print(out)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
