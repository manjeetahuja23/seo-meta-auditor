# seo-meta-auditor

A small, dependency-free Python CLI that audits pages for the technical-SEO
signals I check first on client and e-commerce sites: title/description
length, single H1, canonical, Open Graph, viewport, `lang`, and image alt text.

Point it at a sitemap and it also checks across pages: **duplicate titles**
(flagged on every page that shares one), a **missing-alt summary** — how
many images, on which pages — and **sitemap/noindex contradictions**: pages
your sitemap asks Google to index while their own meta robots tag says
`noindex`. That cross-page check was suggested by Muhammad Imran on
LinkedIn the morning I posted this tool; it shipped the same evening.

Built by Manjeet Ahuja — full-stack web developer (WordPress/PHP/JavaScript,
Next.js) and technical SEO specialist, Rajkot → Brisbane.

## Usage
```bash
# one or more pages
python3 seo_auditor.py https://example.com https://example.com/about

# a local file
python3 seo_auditor.py --file page.html

# whole site from its sitemap (sitemap index files are followed,
# including Shopify's sitemap_products_1.xml?from=... style children)
python3 seo_auditor.py --sitemap https://shop.merano.in/sitemap.xml
```

JSON goes to stdout, one object per page. On multi-page runs a short
summary goes to stderr, so the JSON stays pipe-able:

```
Checked 117 pages.
Duplicate titles:
  '...' on 2 pages:
    - https://...
    - https://...
Images missing alt text: N across M pages:
  - https://...: 3
In sitemap but noindex: K pages:
  - https://...
```

A `noindex` page that was never in the sitemap (thank-you, checkout) is
not flagged — that is exactly where noindex belongs. It only becomes an
issue when the sitemap and the page disagree.

Exit code is non-zero when any page has issues — including a duplicate
title — so it drops straight into CI and fails the build when a new page
reuses an old title or ships images without alt text.

## Run it in CI (GitHub Actions)
```yaml
name: SEO check
on: [push]
jobs:
  seo:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Audit sitemap for duplicate titles + missing alt
        run: python3 seo_auditor.py --sitemap https://your-site.com/sitemap.xml > seo-report.json
```

## Tests
```bash
python3 -m pytest tests -q
```

## Roadmap
- Duplicate meta description detection across a crawl
- Per-URL CSV report
- Core Web Vitals field-data check via CrUX API

Topics: `seo` `technical-seo` `python` `cli` `web-audit`
