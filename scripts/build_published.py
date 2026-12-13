#!/usr/bin/env python3
"""Create indexable static pages from the completed public-archive RSS articles.

Uses only feed.xml, which is generated from the Architect public articles API.
Keeps the separate 24 research-in-development placeholders untouched.
"""
from __future__ import annotations

import datetime as dt
import email.utils
import html
import json
import pathlib
import re
import xml.etree.ElementTree as ET
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import local_articles  # articles written in content/articles/*.md

ROOT = pathlib.Path(__file__).resolve().parents[1]
SITE = "https://amarisct.github.io/Artificially-Intelligent/"
OG_IMAGE = SITE + "og-image.png"
RSS_URL = SITE + "feed.xml"
STUDIO = "https://amarisct.github.io/Amaris/"
LINKEDIN = "https://www.linkedin.com/in/jojomojojo222/"
PUBLISHER = {"@type": "Organization", "name": "amaris ct", "alternateName": "amaris creative tech", "url": STUDIO,
             "logo": {"@type": "ImageObject", "url": SITE + "icon-512.png"}, "sameAs": [LINKEDIN]}
WEBSITE = {"@type": "WebSite", "name": "Artificially Intelligent", "url": SITE}
# Practical guides (built by scripts/build_guides.py) linked from related essays.
GUIDE_LINKS = {"we-are-all-archives-now": [("what-ai-remembers-about-you/", "What AI assistants remember about you"), ("griefbots/", "Griefbots and AI versions of people who have died"), ("ai-companions/", "AI companions: the research, the rules, and what to check")],
              "memory-and-the-making-of-the-self": [("what-ai-remembers-about-you/", "What AI assistants remember about you"), ("griefbots/", "Griefbots and AI versions of people who have died"), ("ai-companions/", "AI companions: the research, the rules, and what to check")]}
FEED = ROOT / "feed.xml"
OUTPUT = ROOT / "research" / "published"
CONTENT = "{http://purl.org/rss/1.0/modules/content/}"
CSS = """
:root{--bg:#090c0b;--ink:#f2f0e9;--muted:#a4aca5;--line:rgba(255,255,255,.16);--mint:#b9ffde}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.65 Inter,system-ui,-apple-system,sans-serif}
a{color:inherit}a:hover{color:var(--mint)}.page{width:min(1100px,100%);padding:0 26px;margin:auto}
header{border-bottom:1px solid var(--line)}.top{padding:22px 0;display:flex;justify-content:space-between;gap:18px;align-items:center}
.brand{text-transform:uppercase;font-size:.83rem;font-weight:750;letter-spacing:.07em;text-decoration:none}
.brand b{color:var(--mint)}nav{display:flex;gap:20px;flex-wrap:wrap}nav a{text-decoration:none;text-transform:uppercase;font-size:.69rem;letter-spacing:.12em}
main{padding-top:70px!important;padding-bottom:100px!important;min-height:75vh}
.eyebrow{color:var(--mint);letter-spacing:.2em;text-transform:uppercase;font-size:.73rem}
h1{font:400 clamp(2.6rem,7vw,6rem)/1.05 Georgia,serif;letter-spacing:-.045em;margin:22px 0}
.deck{max-width:800px;color:#bbc4bc;font:1.24rem/1.7 Georgia,serif}
.meta{font-size:.75rem;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin:25px 0 45px}
.article-body{max-width:790px;border-top:1px solid var(--line);padding-top:35px;color:#e0e1d8;font:1.18rem/1.85 Georgia,serif}
.article-body p{margin:0 0 1.5em;overflow-wrap:anywhere}.article-body h2{font:400 clamp(1.5rem,3.4vw,2rem)/1.25 Georgia,serif;letter-spacing:-.02em;color:#f2f0e9;margin:2em 0 .7em}.article-body a{color:var(--mint)}
.cards{display:grid;gap:16px;margin-top:45px}.card{display:block;padding:26px 30px;border:1px solid var(--line);text-decoration:none}
.card:hover{border-color:var(--mint);background:#b9ffde0a}.card h2{font:400 clamp(1.6rem,4vw,2.4rem) Georgia,serif;margin:10px 0}
.card p{color:var(--muted);max-width:790px}.links{margin-top:65px;padding-top:24px;border-top:1px solid var(--line)}
footer{border-top:1px solid var(--line);font-size:.72rem;letter-spacing:.13em;text-transform:uppercase;color:var(--muted)}
footer .page{padding-top:23px;padding-bottom:23px}
@media(max-width:600px){.page{padding-left:18px;padding-right:18px}.top{align-items:flex-start;flex-direction:column}
main{padding-top:42px!important;padding-bottom:65px!important}nav{gap:13px}.article-body{font-size:1.05rem}.card{padding:22px}}
"""

def esc(value: str) -> str:
    return html.escape(str(value or ""), quote=True)

def slugify(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")

def trim_desc(text: str, limit: int = 155) -> str:
    """Cut a description at a word boundary so search results never end mid-word."""
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    cut = text[:limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:.-")
    return cut + "…"


def lexicon_terms():
    path = ROOT / "lexicon" / "data" / "concepts.json"
    if not path.exists():
        return []
    return [(c["slug"], c["term"]) for c in json.loads(path.read_text(encoding="utf-8"))["items"]]

def write_homepage(articles):
    """Put a plain-HTML summary inside the homepage's <main>.

    The homepage draws its sections with JavaScript, which replaces this block on load.
    Crawlers and readers without JavaScript get real text and real links instead of an empty page.
    """
    idx = ROOT / "index.html"
    t = idx.read_text(encoding="utf-8")
    latest = sorted(articles, key=lambda x: x["date"] or "", reverse=True)
    cards = "".join(f'<li><a href="research/published/{esc(x["slug"])}/"><b>{esc(x["title"])}</b></a> ({esc(x["category"])}). {esc(trim_desc(x["description"], 190))}</li>' for x in latest)
    guides = [("guides/what-ai-remembers-about-you/", "What AI assistants remember about you", "What ChatGPT, Claude, Gemini, Copilot, Meta AI and Grok keep, and how to see or delete it."),
              ("guides/griefbots/", "Griefbots: AI versions of people who have died", "What the research says, what the law covers, and questions to ask first."),
              ("guides/ai-companions/", "AI companions: the research, the rules, and what to check", "Comfort, loneliness, new state and federal rules, and what to check before you get attached.")]
    gl = "".join(f'<li><a href="{h}"><b>{esc(n)}</b></a>. {esc(d)}</li>' for h, n, d in guides)
    tools = [("learning-institute/", "The Learning Institute", "Structured courses in consciousness and artificial intelligence."),
             ("lexicon/", "Lexicon of Intelligence", "Key terms defined across philosophy, neuroscience, cognitive science and AI, with sources."),
             ("theory-chamber/", "Theory Chamber", "Compare scientific and philosophical theories of consciousness, with sources."),
             ("theory-grid/", "Case Grid", "One case, read through six theories of consciousness."),
             ("museum/", "Museum of Human Memory", "Seven rooms on how people have kept and passed on knowledge."),
             ("unanswered-archive/", "The Unanswered Archive", "Open questions, with sources and statuses."),
             ("research-atlas/", "Research Atlas", "Concepts, essays and pathways across the archive."),
             ("inquiry-engine/", "Inquiry Engine", "A guided pathway from any question to sources."),
             ("search/", "Search the Archive", "One search across every published record."),
             ("intelligence-index/", "Intelligence Index", "Search scholarly records on intelligence and consciousness."),
             ("research-observatory/", "Research Observatory", "Scholarly publications on these topics, with sources.")]
    tl = "".join(f'<li><a href="{h}"><b>{esc(n)}</b></a>. {esc(d)}</li>' for h, n, d in tools)
    terms = "".join(f'<li><a href="lexicon/{esc(sl)}/">What is {esc(tm.lower())}?</a></li>' for sl, tm in lexicon_terms())
    block = (
        '<main id="main" tabindex="-1"><div class="view"><div class="wrap"><div class="pagehead">'
        '<p class="kicker">Human × Machine Learning</p>'
        '<h1 class="h-l">Artificially Intelligent: independent research on AI, consciousness, memory and digital identity</h1>'
        '<p class="lede">An independent research archive on how artificial intelligence, human consciousness, memory and digital identity connect. '
        'Articles list their sources, and the site labels what is finished and what is still in development.</p></div>'
        f'<h2>Latest published research</h2><ul>{cards}</ul>'
        f'<h2>Practical guides</h2><ul>{gl}</ul>'
        f'<h2>Explore the archive</h2><ul>{tl}</ul>'
        f'<h2>Key terms, defined</h2><ul>{terms}</ul>'
        '</div></div></main>')
    new = re.sub(r'<main id="main" tabindex="-1">.*?</main>', lambda m: block, t, count=1, flags=re.S)
    if new != t:
        idx.write_text(new, encoding="utf-8")

def webpage(*, title: str, description: str, url: str, root_rel: str, content: str, schema=None,
            page_title: str = "", og_type: str = "article", published: str = "") -> str:
    script = ""
    if schema is not None:
        serialized = json.dumps(schema, ensure_ascii=False).replace("<", chr(92) + "u003c")
        script = '<script type="application/ld+json">' + serialized + '</script>'
    heading = page_title or title
    desc = trim_desc(description)
    art_meta = f'<meta property="article:published_time" content="{esc(published)}">' if published and og_type == "article" else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<link rel="icon" href="{root_rel}favicon.ico" sizes="32x32">
<link rel="icon" href="{root_rel}favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{root_rel}apple-touch-icon.png">
<link rel="manifest" href="{root_rel}site.webmanifest">
<link rel="alternate" type="application/rss+xml" title="Artificially Intelligent: published research" href="{RSS_URL}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">
<meta name="theme-color" content="#090c0b">
<title>{esc(heading)} | Artificially Intelligent</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="Artificially Intelligent">
<meta property="og:locale" content="en_US">
<meta property="og:title" content="{esc(heading)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:image" content="{OG_IMAGE}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Artificially Intelligent: Human × Machine Learning">
{art_meta}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(heading)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{OG_IMAGE}">
{script}
<style>{CSS}</style>
<script defer src="https://cloud.umami.is/script.js" data-website-id="8f2c6503-a3b6-4358-bc12-5c25381f39a4" data-domains="amarisct.github.io" data-exclude-search="true" data-exclude-hash="true" data-tag="artificially-intelligent"></script></head>
<body>
<header><div class="page top">
<a class="brand" href="{root_rel}">Artificially <b>Intelligent</b></a>
<nav aria-label="Main navigation">
<a href="{root_rel}#stream">Data Stream</a>
<a href="{root_rel}research/published/">Published research</a>
<a href="{root_rel}intelligence-index/">Intelligence Index</a>
<a href="{root_rel}research-atlas/">Research Atlas</a>
</nav>
</div></header>
{content}
<footer><div class="page">An <a href="https://amarisct.github.io/Amaris/" style="text-transform:none;text-decoration:none;color:#dcdcda;background:linear-gradient(110deg,#a9a9a7,#f4f4f2 55%,#bdbdbb);-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent">amaris ct</a> project / Human × Machine Learning</div></footer>
</body></html>
"""

TOPIC_PATTERNS = {
    "ai": r"\b(?:artificial intelligence|machine learning|machine intelligence|language models?|ai systems?|algorithms?|neural networks?)\b",
    "consciousness": r"\b(?:consciousness|conscious|awareness|subjective experience|sentien\w*)\b",
    "memory": r"\b(?:memor(?:y|ies)|remember\w*|forget\w*|recall|retention)\b",
    "identity": r"\b(?:identit(?:y|ies)|selfhood|personhood|digital self|sense of self)\b",
    "language": r"\b(?:language|linguistic\w*|communicat\w*|speech|words)\b",
    "cognition": r"\b(?:cognition|cognitive|reasoning|perception|attention|thought)\b",
    "culture": r"\b(?:cultur\w*|societ\w*|social media|online platforms?|digital life)\b",
    "archives": r"\b(?:archiv\w*|records?|documents?|digital traces|historical sources?)\b",
}
# These two mappings are reviewed editorial associations, not quantitative citation claims.
EDITORIAL_TOPICS = {
    "2063e8d4-c3e5-4458-a5dc-24c5844bc90b": ["memory", "archives", "culture", "identity", "ai"],
    "5affe752-0d79-40e0-b8b0-c2410aa11a1b": ["consciousness", "ai", "cognition", "language", "identity"],
    "6f1c2a7e-3b84-4d59-9a0e-7c5d2e8b4a13": ["memory", "identity", "cognition", "ai", "archives"],
}

def infer_topics(identifier: str, title: str, excerpt: str, article_html: str):
    if identifier in EDITORIAL_TOPICS:
        return EDITORIAL_TOPICS[identifier], "editorial"
    # Keyword-based discovery for newly published articles; not a claim of
    # peer-reviewed conceptual relationships. Favor title and excerpt over body.
    body = re.sub(r"<[^>]+>", " ", html.unescape(article_html))
    scored = []
    for topic, pattern in TOPIC_PATTERNS.items():
        title_hits = len(re.findall(pattern, title, re.IGNORECASE))
        excerpt_hits = len(re.findall(pattern, excerpt, re.IGNORECASE))
        body_hits = len(re.findall(pattern, body, re.IGNORECASE))
        weight = 5 * title_hits + 3 * excerpt_hits + min(body_hits, 6)
        if title_hits or excerpt_hits or body_hits >= 3:
            scored.append((weight, topic))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [topic for _, topic in scored[:5]], "keyword"

def make():
    tree = ET.parse(FEED)
    channel = tree.getroot().find("channel")
    if channel is None:
        raise ValueError("No RSS channel found. Existing published pages preserved.")
    articles = []
    seen = set()
    for item in channel.findall("item"):
        def field(key):
            return (item.findtext(key) or "").strip()
        title = field("title")
        body = (item.findtext(CONTENT + "encoded") or "").strip()
        if not title or not body or body.lower() == "research in development":
            continue
        slug = slugify(title)
        if not slug:
            continue
        if slug in seen:
            raise ValueError(f"Duplicate published article slug: {slug}")
        seen.add(slug)
        raw_date = field("pubDate")
        date_iso = ""
        date_label = ""
        if raw_date:
            timestamp = email.utils.parsedate_to_datetime(raw_date)
            date_iso = timestamp.date().isoformat()
            date_label = timestamp.strftime("%B %d, %Y").replace(" 0", " ")
        articles.append({
            "title": title, "description": field("description") or title,
            "id": field("guid"), "body": body, "date": date_iso,
            "date_label": date_label, "category": field("category") or "Research",
            "slug": slug, "url": SITE + "research/published/" + slug + "/"
        })
    for la in local_articles.load():
        if la["slug"] in seen:
            continue  # the Architect copy wins; never list an article twice
        seen.add(la["slug"])
        d = dt.date.fromisoformat(la["date"])
        articles.append({
            "title": la["title"], "description": la["description"], "id": la["id"], "body": la["body"],
            "date": la["date"], "date_label": d.strftime("%B %d, %Y").replace(" 0", " "),
            "category": la["category"], "slug": la["slug"], "url": SITE + "research/published/" + la["slug"] + "/",
            "seo_title": la["seo_title"], "keywords": la["keywords"], "about": la["about"], "citations": la["citations"],
        })
    if not articles:
        raise ValueError("No complete published articles. Preserving existing pages and sitemap.")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for article in articles:
        others = [x for x in articles if x["slug"] != article["slug"]]
        related = "".join(f'<p><a href="../{esc(x["slug"])}/">{esc(x["title"])} ↗</a></p>' for x in others[:4])
        plain = re.sub(r"<[^>]+>", " ", html.unescape(article["body"]))
        words = len(plain.split())
        minutes = max(1, round(words / 220))
        article["words"], article["minutes"] = words, minutes
        keywords = article.get("keywords") or [article["category"]]
        graph = {
            "@context": "https://schema.org", "@type": "Article",
            "headline": article["title"], "description": article["description"],
            "url": article["url"], "mainEntityOfPage": {"@type": "WebPage", "@id": article["url"]},
            "image": [OG_IMAGE], "author": {k: v for k, v in PUBLISHER.items() if k != "logo"}, "publisher": PUBLISHER,
            "isPartOf": WEBSITE, "inLanguage": "en", "articleSection": article["category"],
            "wordCount": words, "keywords": ", ".join(keywords),
        }
        if article["date"]:
            graph["datePublished"] = article["date"]
            graph["dateModified"] = article["date"]
        if article.get("about"):
            graph["about"] = [{"@type": "Thing", "name": x["name"], "sameAs": x["url"]} for x in article["about"]]
        if article.get("citations"):
            graph["citation"] = article["citations"]
        crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Artificially Intelligent", "item": SITE},
            {"@type": "ListItem", "position": 2, "name": "Published Research", "item": SITE + "research/published/"},
            {"@type": "ListItem", "position": 3, "name": article["title"], "item": article["url"]}]}
        schema = [graph, crumbs]
        page = '<main class="page"><article>'
        page += f'<p class="eyebrow">Published Research / {esc(article["category"])}</p>'
        page += f'<h1>{esc(article["title"])}</h1>'
        page += f'<p class="deck">{esc(article["description"])}</p>'
        if article["date_label"]:
            page += f'<p class="meta"><time datetime="{article["date"]}">{esc(article["date_label"])}</time> · {article["minutes"]} min read · amaris ct</p>'
        page += f'<div class="article-body">{article["body"]}</div></article>'
        page += '<section class="links" aria-label="Related articles"><p class="eyebrow">Continue exploring</p>'
        page += related or '<p><a href="../">Browse published research ↗</a></p>'
        page += '<p><a href="../../../research-atlas/">Explore the Research Atlas ↗</a></p>'
        for g_href, g_title in GUIDE_LINKS.get(article["slug"], []):
            page += f'<p><a href="../../../guides/{g_href}">Guide: {esc(g_title)} ↗</a></p>'
        page += '</section></main>'
        file = OUTPUT / article["slug"] / "index.html"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(webpage(title=article["title"], description=article["description"],
                                url=article["url"], root_rel="../../../", content=page, schema=schema,
                                page_title=article.get("seo_title", ""), published=article["date"]), encoding="utf-8")
    cards = ""
    for article in articles:
        cards += f'<a class="card" href="{esc(article["slug"])}/">'
        cards += f'<span class="eyebrow">{esc(article["category"])}</span>'
        cards += f'<h2>{esc(article["title"])}</h2><p>{esc(article["description"])}</p></a>'
    listing = ('<main class="page"><p class="eyebrow">Artificially Intelligent / Archive</p>'
               '<h1>Published Research</h1>'
               '<p class="deck">Independent research at the intersection of artificial intelligence, '
               'human consciousness, memory, identity, and digital culture. '
               'Explore our complete published articles below.</p>'
               f'<section class="cards" aria-label="Published research">{cards}</section></main>')
    (OUTPUT / "index.html").write_text(
        webpage(title="Published Research", description="Read published research and essays on consciousness, artificial intelligence, memory, digital identity, and culture.",
                url=SITE + "research/published/", root_rel="../../", content=listing, og_type="website",
                schema={"@context": "https://schema.org", "@type": "CollectionPage", "name": "Published Research", "url": SITE + "research/published/",
                        "isPartOf": WEBSITE, "mainEntity": {"@type": "ItemList", "itemListElement": [
                            {"@type": "ListItem", "position": i + 1, "url": x["url"], "name": x["title"]} for i, x in enumerate(articles)]}}),
        encoding="utf-8")
    manifest_items = []
    for x in articles:
        topic_ids, source = infer_topics(x["id"], x["title"], x["description"], x["body"])
        plain_text = re.sub(r"<[^>]+>", " ", html.unescape(x["body"]))
        words = len(plain_text.split())
        manifest_items.append({
            "id": x["id"], "title": x["title"], "url": x["url"],
            "excerpt": x["description"],
            "category": x["category"],
            "publishedAt": x["date"] or None,
            "readingMinutes": max(1, round(words / 220)),
            "topics": topic_ids,
            "topicSource": source
        })
    manifest = {"schemaVersion": 2, "articles": manifest_items}
    (OUTPUT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_homepage(articles)
    urls = [SITE, SITE + "intelligence-index/", SITE + "interactives/consciousness-map.html",
            SITE + "research/published/", SITE + "research-atlas/", SITE + "theory-chamber/", SITE + "theory-grid/", SITE + "museum/", SITE + "unanswered-archive/", SITE + "research-observatory/", SITE + "search/", SITE + "inquiry-engine/", SITE + "lexicon/",
            SITE + "guides/", SITE + "guides/what-ai-remembers-about-you/", SITE + "guides/griefbots/", SITE + "guides/ai-companions/"] + [SITE + f"lexicon/{sl}/" for sl, _ in lexicon_terms()] + [x["url"] for x in articles]
    li_urls = ROOT / "learning-institute" / "data" / "sitemap-urls.json"
    if li_urls.exists():
        # published Learning Institute pages only (the list is written from the published courses; planned courses are never in it)
        urls += [u for u in json.loads(li_urls.read_text(encoding="utf-8")) if u not in urls]
    # Only pages with a known date get a lastmod; a made-up date would be worse than none.
    LASTMOD = {x["url"]: x["date"] for x in articles if x["date"]}
    LASTMOD.update({SITE + "guides/what-ai-remembers-about-you/": "2026-10-29", SITE + "guides/griefbots/": "2026-10-29",
                    SITE + "guides/ai-companions/": "2026-12-02", SITE + "guides/": "2026-12-02"})
    ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
    ET.register_namespace("", ns)
    urlset = ET.Element("{" + ns + "}urlset")
    for url in urls:
        entry = ET.SubElement(urlset, "{" + ns + "}url")
        ET.SubElement(entry, "{" + ns + "}loc").text = url
        if url in LASTMOD:
            ET.SubElement(entry, "{" + ns + "}lastmod").text = LASTMOD[url]
    ET.indent(urlset, space="  ")
    (ROOT / "sitemap.xml").write_bytes(
        b'<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(urlset, encoding="utf-8"))
    (ROOT / "sitemap.txt").write_text("\n".join(urls) + "\n", encoding="utf-8")
    print(f"Generated {len(articles)} published research pages and {len(urls)} sitemap URLs.")

if __name__ == "__main__":
    make()
