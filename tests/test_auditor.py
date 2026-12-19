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
