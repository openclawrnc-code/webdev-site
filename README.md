# RNC274 ওয়েব নোটবুক — webdev-site

স্ট্যাটিক সাইট, GitHub Pages-এ হোস্টেড (`/docs`)।

## কাঠামো

```
data/content.json     সব পেজের লেখা (ডেটা — টেমপ্লেটে লেখা নেই)
theme/theme.css       ডিজাইন টোকেন + ৩ কম্পোনেন্ট (কার্ড, বাটন, প্রস) + লাইট/ডার্ক
theme/app.js          থিম টগল + ক্লায়েন্ট-সাইড সার্চ
build_pages.py        জেনারেটর — ৫০ পেজ/রান বাজেট, PROGRESS.md লেখে
verify.py             কাঠামো/লিংক/সার্চ-ইনডেক্স/HTTP যাচাই
docs/                 জেনারেট করা সাইট (ইদমে এডিট করবেন না)
PROGRESS.md           প্রতি বিল্ডে আপডেট হয়
```

## চালানো

```sh
python3 build_pages.py --limit 50      # পেজ বানাও
python3 verify.py --http               # যাচাই (VERIFY_OK চাই)
git add -A && git commit -m "..." && git push
```

## নতুন পেজ যোগ

`data/content.json` → `pages` অ্যারেতে একটি এন্ট্রি: `slug, section, title, summary, tags, sections[{h,p}], code`।
তারপর বিল্ড — নেভিগেশন, সার্চ ইনডেক্স, sitemap, pager সব নিজে থেকে তৈরি হয়।

## নিয়ম

- হাতে `docs/` এডিট নয় — সব ডেটা থেকে।
- প্রতি রানে ৫০ পেজের বেশি বিল্ড নয় (মোবাইল নোড)।
- পেজ সত্যিকারের বিষয়বস্তু বহন করে; ফাঁকা প্লেসহোল্ডার নয়।
