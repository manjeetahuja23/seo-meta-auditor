# seo-meta-auditor

A small, dependency-free Python CLI that audits pages for the technical-SEO
signals I check first on client and e-commerce sites: title/description
length, single H1, canonical, Open Graph, viewport, `lang`, and image alt text.

Built by Manjeet Ahuja — full-stack web developer (WordPress/PHP/JavaScript,
Next.js) and technical SEO specialist, Rajkot → Brisbane.

## Usage
```bash
python3 seo_auditor.py https://example.com https://example.com/about
python3 seo_auditor.py --file page.html
```
Exit code is non-zero when issues are found, so it drops into CI.

## Tests
```bash
python3 -m pytest tests -q
```

## Roadmap
- Sitemap crawling (`--sitemap`) with per-URL CSV report
- Duplicate title/description detection across a crawl
- Core Web Vitals field-data check via CrUX API

Topics: `seo` `technical-seo` `python` `cli` `web-audit`
