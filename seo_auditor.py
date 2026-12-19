#!/usr/bin/env python3
"""Audit pages for basic technical-SEO signals. Stdlib only.

Usage:
  python3 seo_auditor.py https://example.com [more urls...]
  python3 seo_auditor.py --file page.html
Output: JSON list, one object per page, with `issues` a recruiter/SEO can act on.
"""
import argparse, json, sys, urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title=""; self._in_title=False; self.h1=[]; self._in_h1=False; self._h1_buf=""
        self.meta={}; self.canonical=None; self.lang=None; self.images=0; self.images_no_alt=0
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=="html": self.lang=a.get("lang")
        elif tag=="title": self._in_title=True
        elif tag=="h1": self._in_h1=True; self._h1_buf=""
        elif tag=="meta":
            key=a.get("name") or a.get("property")
            if key: self.meta[key.lower()]=a.get("content","")
        elif tag=="link" and a.get("rel")=="canonical": self.canonical=a.get("href")
        elif tag=="img":
            self.images+=1
            if not (a.get("alt") or "").strip(): self.images_no_alt+=1
    def handle_endtag(self, tag):
        if tag=="title": self._in_title=False
        elif tag=="h1": self._in_h1=False; self.h1.append(self._h1_buf.strip())
    def handle_data(self, data):
        if self._in_title: self.title+=data
        if self._in_h1: self._h1_buf+=data

def audit_html(html: str, source: str = "") -> dict:
    p=PageParser(); p.feed(html)
    title=p.title.strip(); desc=p.meta.get("description","").strip(); issues=[]
    if not title: issues.append("missing <title>")
    elif not 30 <= len(title) <= 60: issues.append(f"title length {len(title)} (aim 30-60)")
    if not desc: issues.append("missing meta description")
    elif not 70 <= len(desc) <= 160: issues.append(f"meta description length {len(desc)} (aim 70-160)")
    if len(p.h1)!=1: issues.append(f"{len(p.h1)} <h1> tags (aim exactly 1)")
    if not p.canonical: issues.append("missing canonical link")
    if not p.meta.get("og:title"): issues.append("missing og:title")
    if not p.meta.get("viewport"): issues.append("missing viewport meta")
    if not p.lang: issues.append("missing html lang attribute")
    if p.images_no_alt: issues.append(f"{p.images_no_alt}/{p.images} images missing alt text")
    return {"source":source,"title":title,"title_length":len(title),
            "meta_description":desc,"h1":p.h1,"canonical":p.canonical,
            "images":p.images,"images_missing_alt":p.images_no_alt,"issues":issues}

def fetch(url: str) -> str:
    req=urllib.request.Request(url, headers={"User-Agent":"seo-meta-auditor/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", errors="replace")

def sitemap_urls(xml_text: str):
    root=ET.fromstring(xml_text)
    return [e.text.strip() for e in root.iter() if e.tag.endswith("loc") and e.text]

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("urls", nargs="*"); ap.add_argument("--file"); ap.add_argument("--sitemap", help="sitemap URL or local XML file")
    args=ap.parse_args(argv); results=[]
    if args.file:
        with open(args.file, encoding="utf-8", errors="replace") as f:
            results.append(audit_html(f.read(), args.file))
    urls=list(args.urls)
    if args.sitemap:
        try:
            xml=open(args.sitemap,encoding="utf-8").read() if not args.sitemap.startswith("http") else fetch(args.sitemap)
            urls+=sitemap_urls(xml)
        except Exception as e:
            results.append({"source":args.sitemap,"error":str(e),"issues":["sitemap fetch/parse failed"]})
    for url in urls:
        try: results.append(audit_html(fetch(url), url))
        except Exception as e: results.append({"source":url,"error":str(e),"issues":["fetch failed"]})
    if not results: ap.error("give at least one URL or --file")
    print(json.dumps(results, indent=2))
    return 1 if any(r["issues"] for r in results) else 0

if __name__=="__main__": sys.exit(main())
