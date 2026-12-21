#!/usr/bin/env python3
"""Audit pages for basic technical-SEO signals. Stdlib only.

Usage:
  python3 seo_auditor.py https://example.com [more urls...]
  python3 seo_auditor.py --file page.html
  python3 seo_auditor.py --sitemap https://example.com/sitemap.xml

Output: JSON list, one object per page, with `issues` you can act on.
When more than one page is checked, duplicate titles across pages are
flagged on every page that shares one, and a short summary (duplicate
titles, pages with images missing alt text) is printed to stderr so the
JSON on stdout stays machine-readable for CI.
"""
import argparse, json, sys, urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""; self._in_title = False
        self.h1 = []; self._in_h1 = False; self._h1_buf = ""
        self.meta = {}; self.canonical = None; self.lang = None
        self.images = 0; self.images_no_alt = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html": self.lang = a.get("lang")
        elif tag == "title": self._in_title = True
        elif tag == "h1": self._in_h1 = True; self._h1_buf = ""
        elif tag == "meta":
            key = a.get("name") or a.get("property")
            if key: self.meta[key.lower()] = a.get("content", "")
        elif tag == "link" and a.get("rel") == "canonical": self.canonical = a.get("href")
        elif tag == "img":
            self.images += 1
            if not (a.get("alt") or "").strip(): self.images_no_alt += 1

    def handle_endtag(self, tag):
        if tag == "title": self._in_title = False
        elif tag == "h1": self._in_h1 = False; self.h1.append(self._h1_buf.strip())

    def handle_data(self, data):
        if self._in_title: self.title += data
        if self._in_h1: self._h1_buf += data


def audit_html(html: str, source: str = "") -> dict:
    p = PageParser(); p.feed(html)
    title = p.title.strip(); desc = p.meta.get("description", "").strip(); issues = []
    if not title: issues.append("missing <title>")
    elif not 30 <= len(title) <= 60: issues.append(f"title length {len(title)} (aim 30-60)")
    if not desc: issues.append("missing meta description")
    elif not 70 <= len(desc) <= 160: issues.append(f"meta description length {len(desc)} (aim 70-160)")
    if len(p.h1) != 1: issues.append(f"{len(p.h1)} <h1> tags (aim exactly 1)")
    if not p.canonical: issues.append("missing canonical link")
    if not p.meta.get("og:title"): issues.append("missing og:title")
    if not p.meta.get("viewport"): issues.append("missing viewport meta")
    if not p.lang: issues.append("missing html lang attribute")
    if p.images_no_alt: issues.append(f"{p.images_no_alt}/{p.images} images missing alt text")
    # robots can be split across "robots" and "googlebot" tags; either
    # one saying noindex keeps the page out, so look at both
    robots = ", ".join(filter(None, [p.meta.get("robots", ""),
                                     p.meta.get("googlebot", "")])).lower()
    return {"source": source, "title": title, "title_length": len(title),
            "meta_description": desc, "h1": p.h1, "canonical": p.canonical,
            "robots": robots,
            "images": p.images, "images_missing_alt": p.images_no_alt, "issues": issues}


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "seo-meta-auditor/1.1"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", errors="replace")


def sitemap_urls(xml_text: str):
    # Only the <loc> directly under <url>/<sitemap>. Shopify sitemaps also
    # carry <image:loc> product photos — those aren't pages to audit.
    root = ET.fromstring(xml_text)
    urls = []
    for entry in root:
        if entry.tag.endswith(("}url", "}sitemap")) or entry.tag in ("url", "sitemap"):
            for child in entry:
                if child.tag.endswith("}loc") or child.tag == "loc":
                    if child.text:
                        urls.append(child.text.strip())
    return urls


def expand_sitemap(xml_text: str, fetch_fn=fetch):
    """Page URLs from a sitemap. A sitemap index points at child sitemaps
    (locs ending in .xml), so follow those one level down — that's how
    WordPress/Yoast and Shopify structure theirs."""
    pages = []
    for loc in sitemap_urls(xml_text):
        # Shopify child sitemaps look like sitemap_products_1.xml?from=..&to=..
        # so check the path, not the raw string ending
        if loc.split("?")[0].split("#")[0].endswith(".xml"):
            try:
                pages += [u for u in sitemap_urls(fetch_fn(loc))
                          if not u.split("?")[0].endswith(".xml")]
            except Exception:
                pass  # one broken child sitemap shouldn't kill the whole run
        else:
            pages.append(loc)
    # dedupe, keep order — sitemaps often list the homepage twice
    return list(dict.fromkeys(pages))


def normalise_title(title: str) -> str:
    # "About  Us" and "about us" are the same title to a search engine
    return " ".join(title.split()).casefold()


def find_duplicate_titles(results):
    """{normalised title: [sources]} for titles used by more than one page.
    Pages with no title are skipped — they already get a missing-title
    issue, grouping them would just be noise."""
    by_title = {}
    for r in results:
        title = normalise_title(r.get("title", ""))
        if title:
            by_title.setdefault(title, []).append(r["source"])
    return {t: sources for t, sources in by_title.items() if len(sources) > 1}


def check_across_pages(results):
    """Add a duplicate-title issue to every page sharing a title, so the
    non-zero exit code catches it in CI. Returns the duplicate groups."""
    duplicates = find_duplicate_titles(results)
    for r in results:
        others = [s for s in duplicates.get(normalise_title(r.get("title", "")), [])
                  if s != r["source"]]
        if others:
            r["issues"].append("duplicate title also used on: " + ", ".join(others))
    return duplicates


def is_noindex(result):
    directives = {d.strip() for d in result.get("robots", "").split(",")}
    return bool(directives & {"noindex", "none"})


def check_sitemap_noindex(results, sitemap_sources):
    """A sitemap is a list of pages you want indexed. If one of them also
    carries noindex, the two signals contradict each other — usually a
    staging setting, a theme template, or a page that should have been
    dropped from the sitemap months ago. Only flag it for sitemap pages:
    a noindex thank-you page that was never in the sitemap is fine."""
    flagged = []
    for r in results:
        if r["source"] in sitemap_sources and is_noindex(r):
            r["issues"].append("in sitemap but meta robots says noindex")
            flagged.append(r["source"])
    return flagged


def site_summary(results, duplicates, sitemap_noindex=()):
    """The two site-wide numbers I actually look at after a sitemap run."""
    missing_alt = {r["source"]: r["images_missing_alt"]
                   for r in results if r.get("images_missing_alt")}
    return {"pages_checked": len(results),
            "duplicate_titles": duplicates,
            "pages_missing_alt": missing_alt,
            "images_missing_alt_total": sum(missing_alt.values()),
            "sitemap_noindex": list(sitemap_noindex)}


def print_summary(summary):
    print(f"\nChecked {summary['pages_checked']} pages.", file=sys.stderr)
    if summary["duplicate_titles"]:
        print("Duplicate titles:", file=sys.stderr)
        for title, sources in summary["duplicate_titles"].items():
            print(f"  {title!r} on {len(sources)} pages:", file=sys.stderr)
            for s in sources:
                print(f"    - {s}", file=sys.stderr)
    else:
        print("No duplicate titles.", file=sys.stderr)
    if summary["pages_missing_alt"]:
        print(f"Images missing alt text: {summary['images_missing_alt_total']} "
              f"across {len(summary['pages_missing_alt'])} pages:", file=sys.stderr)
        for source, count in summary["pages_missing_alt"].items():
            print(f"  - {source}: {count}", file=sys.stderr)
    else:
        print("Every image has alt text.", file=sys.stderr)
    if summary.get("sitemap_noindex"):
        print(f"In sitemap but noindex: {len(summary['sitemap_noindex'])} pages:",
              file=sys.stderr)
        for source in summary["sitemap_noindex"]:
            print(f"  - {source}", file=sys.stderr)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("urls", nargs="*")
    ap.add_argument("--file")
    ap.add_argument("--sitemap", help="sitemap URL or local XML file")
    args = ap.parse_args(argv)
    results = []
    if args.file:
        with open(args.file, encoding="utf-8", errors="replace") as f:
            results.append(audit_html(f.read(), args.file))
    urls = list(args.urls)
    from_sitemap = set()
    if args.sitemap:
        try:
            xml = (open(args.sitemap, encoding="utf-8").read()
                   if not args.sitemap.startswith("http") else fetch(args.sitemap))
            from_sitemap = set(expand_sitemap(xml))
            urls += from_sitemap
        except Exception as e:
            results.append({"source": args.sitemap, "error": str(e),
                            "issues": ["sitemap fetch/parse failed"]})
    for url in dict.fromkeys(urls):
        try:
            results.append(audit_html(fetch(url), url))
        except Exception as e:
            results.append({"source": url, "error": str(e), "issues": ["fetch failed"]})
    if not results:
        ap.error("give at least one URL or --file")
    # duplicate titles only make sense across pages; a single page can't
    # duplicate itself, and --file runs shouldn't suddenly grow a summary
    if len(results) > 1:
        duplicates = check_across_pages(results)
        noindex = check_sitemap_noindex(results, from_sitemap)
        print_summary(site_summary(results, duplicates, noindex))
    print(json.dumps(results, indent=2))
    return 1 if any(r["issues"] for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
