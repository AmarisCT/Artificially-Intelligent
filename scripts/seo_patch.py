#!/usr/bin/env python3
"""Fill in missing search and social tags on the hand-written pages.

Safe to re-run: a page that already has a tag keeps it, and a page already
patched (marked with <!--seo--> in its head) is skipped. Pages that say
noindex are left alone. Pages built by scripts/build_published.py and
scripts/build_guides.py get the same tags from those scripts.
"""
from __future__ import annotations
import html
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SITE = "https://amarisct.github.io/Artificially-Intelligent/"
IMG = SITE + "og-image.png"
RSS = SITE + "feed.xml"
STUDIO = "https://amarisct.github.io/Amaris/"
SKIP_DIRS = {".git", "node_modules", "guides"}
SKIP_PREFIX = ("research/published/", "research/articles/")
MARK = "<!--seo-->"


def attr(t: str, pattern: str) -> str:
    m = re.search(pattern, t, re.I | re.S)
    return html.unescape(m.group(1)).strip() if m else ""


def esc(v: str) -> str:
    return html.escape(v, quote=True)


def patch(path: pathlib.Path) -> bool:
    t = path.read_text(encoding="utf-8")
    rel = path.relative_to(ROOT).as_posix()
    if MARK in t or "</head>" not in t or re.search(r'content="[^"]*noindex', t, re.I):
        return False
    canon = attr(t, r'<link[^>]+rel="canonical"[^>]+href="([^"]+)"')
    if not canon:
        return False  # only pages that already declare a canonical URL are treated as public pages
    title = attr(t, r"<title>(.*?)</title>")
    desc = attr(t, r'<meta[^>]+name="description"[^>]+content="([^"]*)"') or title
    name = re.split(r"\s[|·]\s", title)[0].strip() or "Artificially Intelligent"
    add = []

    def missing(rx):
        return not re.search(rx, t, re.I)

    if missing(r'property="og:type"'):
        add.append('<meta property="og:type" content="website">')
    if missing(r'property="og:site_name"'):
        add.append('<meta property="og:site_name" content="Artificially Intelligent">')
    if missing(r'property="og:locale"'):
        add.append('<meta property="og:locale" content="en_US">')
    if missing(r'property="og:title"'):
        add.append(f'<meta property="og:title" content="{esc(title)}">')
    if missing(r'property="og:description"'):
        add.append(f'<meta property="og:description" content="{esc(desc)}">')
    if missing(r'property="og:url"'):
        add.append(f'<meta property="og:url" content="{esc(canon)}">')
    if missing(r'property="og:image"'):
        add.append(f'<meta property="og:image" content="{IMG}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="Artificially Intelligent: Human × Machine Learning">')
    if re.search(r'<meta[^>]+name="twitter:card"[^>]+content="summary"\s*/?>', t, re.I):
        t = re.sub(r'(<meta[^>]+name="twitter:card"[^>]+content=")summary(")', r"\1summary_large_image\2", t, count=1, flags=re.I)
    elif missing(r'name="twitter:card"'):
        add.append('<meta name="twitter:card" content="summary_large_image">')
    if missing(r'name="twitter:title"'):
        add.append(f'<meta name="twitter:title" content="{esc(title)}">')
    if missing(r'name="twitter:description"'):
        add.append(f'<meta name="twitter:description" content="{esc(desc)}">')
    if missing(r'name="twitter:image"'):
        add.append(f'<meta name="twitter:image" content="{IMG}">')
    if missing(r'name="robots"'):
        add.append('<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">')
    if missing(r'type="application/rss\+xml"'):
        add.append(f'<link rel="alternate" type="application/rss+xml" title="Artificially Intelligent: published research" href="{RSS}">')
    if missing(r"application/ld\+json"):
        site = {"@type": "WebSite", "name": "Artificially Intelligent", "url": SITE}
        page = {"@context": "https://schema.org", "@type": "WebPage", "name": name, "description": desc, "url": canon,
                "inLanguage": "en", "isPartOf": site,
                "publisher": {"@type": "Organization", "name": "amaris ct", "alternateName": "amaris creative tech", "url": STUDIO}}
        crumbs = [{"@type": "ListItem", "position": 1, "name": "Artificially Intelligent", "item": SITE}]
        if canon.rstrip("/") != SITE.rstrip("/"):
            crumbs.append({"@type": "ListItem", "position": 2, "name": name, "item": canon})
        graph = [page, {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": crumbs}]
        add.append('<script type="application/ld+json">' + json.dumps(graph, ensure_ascii=False).replace("<", "\\u003c") + "</script>")
    t = t.replace("</head>", MARK + "".join(add) + "</head>", 1)
    path.write_text(t, encoding="utf-8")
    return True


def main():
    changed = []
    for p in sorted(ROOT.rglob("*.html")):
        rel = p.relative_to(ROOT).as_posix()
        if SKIP_DIRS & set(p.relative_to(ROOT).parts[:-1]) or rel.startswith(SKIP_PREFIX) or rel.startswith("google"):
            continue
        if patch(p):
            changed.append(rel)
    print("patched", len(changed), "pages")
    for c in changed:
        print(" ", c)


if __name__ == "__main__":
    main()
