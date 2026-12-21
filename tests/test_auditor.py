import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from seo_auditor import audit_html
GOOD='''<html lang="en"><head><title>Manjeet Ahuja - Web Developer in Rajkot, India</title>
<meta name="description" content="Full-stack WordPress and Next.js developer specialising in technical SEO, e-commerce operations and fast, accessible websites for growing brands.">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta property="og:title" content="Manjeet Ahuja">
<link rel="canonical" href="https://manjeetahuja.online/"></head>
<body><h1>Manjeet Ahuja</h1><img src="a.jpg" alt="Portrait"></body></html>'''
def test_good_page_has_no_issues(): assert audit_html(GOOD)["issues"]==[]
def test_bad_page_flags_problems():
    r=audit_html("<html><body><h1>A</h1><h1>B</h1><img src='x.jpg'></body></html>")
    assert any("title" in i for i in r["issues"]) and r["images_missing_alt"]==1

def test_sitemap_urls_parsed():
    from seo_auditor import sitemap_urls
    xml='''<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    <url><loc>https://example.com/</loc></url><url><loc>https://example.com/about</loc></url></urlset>'''
    assert sitemap_urls(xml)==["https://example.com/","https://example.com/about"]

def page(title, imgs=""):
    return (f'<html lang="en"><head><title>{title}</title></head>'
            f'<body><h1>x</h1>{imgs}</body></html>')

def test_duplicate_titles_flagged_on_both_pages():
    from seo_auditor import audit_html, check_across_pages
    results = [audit_html(page("Cabinet Handles - Merano Store India"), "https://x.test/a"),
               audit_html(page("cabinet handles  -  merano store india"), "https://x.test/b"),
               audit_html(page("Kitchen Utilities - Merano Store India"), "https://x.test/c")]
    dups = check_across_pages(results)
    assert len(dups) == 1
    assert any("duplicate title" in i and "https://x.test/b" in i for i in results[0]["issues"])
    assert any("duplicate title" in i and "https://x.test/a" in i for i in results[1]["issues"])
    assert not any("duplicate" in i for i in results[2]["issues"])

def test_missing_titles_are_not_duplicates():
    from seo_auditor import audit_html, find_duplicate_titles
    results = [audit_html("<html><body></body></html>", "https://x.test/a"),
               audit_html("<html><body></body></html>", "https://x.test/b")]
    assert find_duplicate_titles(results) == {}

def test_alt_counts_in_summary():
    from seo_auditor import audit_html, check_across_pages, site_summary
    results = [audit_html(page("Page One Title For Testing Here", '<img src="a.jpg"><img src="b.jpg" alt="">'), "https://x.test/a"),
               audit_html(page("Page Two Title For Testing Here", '<img src="c.jpg" alt="A handle">'), "https://x.test/b")]
    summary = site_summary(results, check_across_pages(results))
    assert summary["pages_missing_alt"] == {"https://x.test/a": 2}
    assert summary["images_missing_alt_total"] == 2
    assert summary["pages_checked"] == 2

def test_sitemap_index_is_followed():
    from seo_auditor import expand_sitemap
    index = '''<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    <sitemap><loc>https://x.test/pages.xml</loc></sitemap></sitemapindex>'''
    child = '''<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    <url><loc>https://x.test/</loc></url><url><loc>https://x.test/</loc></url>
    <url><loc>https://x.test/about</loc></url></urlset>'''
    assert expand_sitemap(index, fetch_fn=lambda url: child) == ["https://x.test/", "https://x.test/about"]

def test_image_locs_are_not_pages():
    from seo_auditor import sitemap_urls
    xml = '''<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
      xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">
    <url><loc>https://x.test/products/handle</loc>
    <image:image><image:loc>https://cdn.x.test/handle.jpg</image:loc></image:image></url></urlset>'''
    assert sitemap_urls(xml) == ["https://x.test/products/handle"]

def test_noindex_only_flagged_for_sitemap_pages():
    from seo_auditor import audit_html, check_sitemap_noindex
    html = page("Thank You For Your Order - Store").replace(
        "</head>", '<meta name="robots" content="noindex, follow"></head>')
    in_sitemap = audit_html(html, "https://x.test/thanks")
    not_in = audit_html(html, "https://x.test/checkout/thanks")
    # noindex on its own is not an issue — thank-you pages should have it
    assert not any("noindex" in i for i in in_sitemap["issues"])
    flagged = check_sitemap_noindex([in_sitemap, not_in], {"https://x.test/thanks"})
    assert flagged == ["https://x.test/thanks"]
    assert any("in sitemap but" in i for i in in_sitemap["issues"])
    assert not any("in sitemap but" in i for i in not_in["issues"])

def test_googlebot_none_counts_as_noindex():
    from seo_auditor import audit_html, is_noindex
    html = page("Some Page Title For Testing Here").replace(
        "</head>", '<meta name="googlebot" content="none"></head>')
    assert is_noindex(audit_html(html, "https://x.test/a"))
    assert not is_noindex(audit_html(page("Another Page Title For Testing"), "https://x.test/b"))
