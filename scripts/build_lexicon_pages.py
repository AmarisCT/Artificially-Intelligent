#!/usr/bin/env python3
"""Build one static, indexable page per Lexicon term (lexicon/<slug>/index.html).

The interactive Lexicon (lexicon/index.html) draws its entries with JavaScript,
which search engines and many other crawlers read poorly or not at all. These
pages carry the same entry text, sources and review status as plain HTML, so
a search for "what is consciousness" or "memory vs. identity" can find them.
Everything comes from lexicon/data/*.json. Nothing is added or reworded, and
each page keeps the entry's review status visible.

Usage: python3 scripts/build_lexicon_pages.py
"""
from __future__ import annotations
import html
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SITE = "https://amarisct.github.io/Artificially-Intelligent/"
DATA = ROOT / "lexicon" / "data"
IMG = SITE + "og-image.png"
RSS = SITE + "feed.xml"
STUDIO = "https://amarisct.github.io/Amaris/"
LINKEDIN = "https://www.linkedin.com/in/jojomojojo222/"
esc = lambda v: html.escape(str(v if v is not None else ""), quote=True)


def trim(text, limit=155):
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    return text[:limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:.-") + "…"


def load():
    concepts = json.load(open(DATA / "concepts.json", encoding="utf-8"))["items"]
    defs = json.load(open(DATA / "definitions.json", encoding="utf-8"))
    rel = json.load(open(DATA / "relationships.json", encoding="utf-8"))
    dist = json.load(open(DATA / "distinctions.json", encoding="utf-8"))["items"]
    srcs = {s["id"]: s for s in json.load(open(DATA / "sources.json", encoding="utf-8"))["items"]}
    return concepts, defs, rel, dist, srcs


DISCIPLINES = {"philosophy": "Philosophy", "neuroscience": "Neuroscience", "cogsci": "Cognitive science",
               "psychology": "Psychology", "ai": "Artificial intelligence"}


def page(*, title, desc, canon, body, ld):
    ldj = json.dumps(ld, ensure_ascii=False).replace("<", "\\u003c")
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<link rel="icon" href="../../favicon.ico" sizes="32x32">
<link rel="icon" href="../../favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="../../apple-touch-icon.png">
<link rel="manifest" href="../../site.webmanifest">
<link rel="alternate" type="application/rss+xml" title="Artificially Intelligent: published research" href="{RSS}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">
<meta name="theme-color" content="#090c0b">
<title>{esc(title)} | Artificially Intelligent</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(canon)}">
<meta property="og:type" content="article"><meta property="og:site_name" content="Artificially Intelligent"><meta property="og:locale" content="en_US">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{esc(canon)}">
<meta property="og:image" content="{IMG}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{esc(title)}"><meta name="twitter:description" content="{esc(desc)}"><meta name="twitter:image" content="{IMG}">
<script type="application/ld+json">{ldj}</script>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Hanken+Grotesk:wght@400;500&family=Newsreader:ital,opsz,wght@0,6..72,300;0,6..72,400;1,6..72,300&display=swap">
<link rel="stylesheet" href="../styles.css">
<style>.static-entry h2{{font:400 1.5rem/1.25 Newsreader,Georgia,serif;margin:1.8em 0 .5em}}.static-entry h3{{font:500 1.02rem/1.3 'Hanken Grotesk',sans-serif;margin:1.2em 0 .3em}}.static-entry ol.refs{{padding-left:1.3em}}.static-entry ol.refs li{{margin:0 0 .55em}}.static-entry sup a{{text-decoration:none}}.static-entry ul.rel{{padding-left:1.2em}}.static-entry ul.rel li{{margin:0 0 .6em}}.static-entry .banner{{border:1px solid rgba(255,255,255,.2);padding:14px 18px;margin:18px 0}}</style>
<script defer src="https://cloud.umami.is/script.js" data-website-id="8f2c6503-a3b6-4358-bc12-5c25381f39a4" data-domains="amarisct.github.io" data-exclude-search="true" data-exclude-hash="true" data-tag="artificially-intelligent"></script></head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><a id="brand" class="brand" href="../../">Artificially <i>Intelligent</i></a><nav class="site" aria-label="Site"><a href="../">Lexicon</a> <a href="../../research/published/">Published research</a> <a href="../../guides/">Guides</a> <a href="../../search/">Search</a></nav></header>
<main id="main" tabindex="-1"><div class="wrap static-entry">
{body}
</div></main>
<footer>Definitions are original summaries tied to cited sources. Reference-work entries are cited, not reproduced. An <a href="{STUDIO}">amaris ct</a> project / Human × Machine Learning</footer>
</body>
</html>
"""


def entry(c, defs, rel, dist, srcs, by_id):
    cid = c["id"]
    order, used = [], set()

    def cite(ids):
        out = []
        for i in ids or []:
            if i not in srcs:
                continue
            if i not in order:
                order.append(i)
            out.append(f'<sup><a href="#ref-{order.index(i)+1}" aria-label="Source {order.index(i)+1}">[{order.index(i)+1}]</a></sup>')
        return "".join(out)

    ds = defs.get(cid, [])
    fields = ", ".join(DISCIPLINES.get(d["discipline"], d["discipline"]) for d in ds)
    h = [f'<p class="lexid">{esc(c["lexId"])} · {esc(c["category"])}</p>',
         f'<h1 class="term">What is {esc(c["term"])}?</h1>']
    if c.get("alt"):
        h.append(f'<p class="meta">Also known as: {esc("; ".join(c["alt"]))}</p>')
    h.append(f'<p class="lede">{esc(c["intro"])}</p>')
    if c.get("multipleMeanings"):
        h.append('<p class="note">This term has several widely used meanings. They are not interchangeable, and no single definition is presented as the definition.</p>')
    h.append(f'<div class="banner"><b>Status: {esc(c["status"])}.</b> {esc(c["statusNote"])}</div>')
    if ds:
        h.append(f'<h2>How {len(ds)} fields define {esc(c["term"].lower())}</h2>')
        for d in ds:
            h.append(f'<h3>{esc(DISCIPLINES.get(d["discipline"], d["discipline"]))}</h3><p>{esc(d["text"])}{cite(d.get("sources"))}</p>')
            for key, label in (("measured", "How it is studied"), ("assumes", "What it assumes"), ("contested", "What is contested")):
                if d.get(key):
                    h.append(f'<p class="meta"><b>{label}:</b> {esc(d[key])}</p>')
    cmp_ = c.get("comparison") or {}
    if cmp_:
        h.append(f'<h2>Where the fields agree and differ</h2><p><b>Overlap.</b> {esc(cmp_.get("overlap",""))}</p><p><b>Differences.</b> {esc(cmp_.get("differ",""))}</p>')
    if c.get("history"):
        h.append("<h2>Historical development</h2>" + (f'<p class="meta">{esc(c["historyNote"])}</p>' if c.get("historyNote") else "") + "<ol>")
        for x in c["history"]:
            h.append(f'<li><b>{esc(x["period"])} · {esc(x["who"])}.</b> {esc(x["text"])}{cite([x.get("src")])}</li>')
        h.append("</ol>")
    if c.get("interpretations"):
        h.append("<h2>Major interpretations</h2>")
        for x in c["interpretations"]:
            h.append(f'<h3>{esc(x["name"])}</h3><p>{esc(x["text"])}{cite(x.get("src"))}</p>')
    if c.get("misconceptions"):
        h.append("<h2>Common misconceptions</h2>")
        for x in c["misconceptions"]:
            h.append(f'<p>{esc(x["text"])}{cite(x.get("src"))}</p>')
    # connected concepts
    labels = rel["types"]
    rows = []
    for r in rel["items"]:
        if r["a"] != cid and r["b"] != cid:
            continue
        other = r["b"] if r["a"] == cid else r["a"]
        if other not in by_id:
            continue
        t = r["type"]
        if t in ("broader", "narrower"):
            t = t if r["a"] == cid else ("narrower" if t == "broader" else "broader")
        rows.append(f'<li><b>{esc(labels.get(t, t))}:</b> <a href="../{esc(other)}/">{esc(by_id[other]["term"])}</a>. {esc(r["note"])}{cite(r.get("basis"))}</li>')
    if rows:
        h.append("<h2>Connected concepts</h2><ul class=\"rel\">" + "".join(rows) + "</ul>")
    dd = [d for d in dist if d["a"] == cid or d["b"] == cid]
    for d in dd:
        h.append(f'<h3>{esc(d["title"])}</h3><p><b>How they differ.</b> {esc(d.get("differ",""))}</p>' +
                 (f'<p><b>Where they overlap.</b> {esc(d["overlap"])}</p>' if d.get("overlap") else "") +
                 (f'<p><b>What is debated.</b> {esc(d["debated"])}</p>' if d.get("debated") else ""))
    for i in c.get("references", []):
        if i in srcs and i not in order:
            order.append(i)
    if order:
        h.append("<h2>Sources</h2><ol class=\"refs\">")
        for n, i in enumerate(order, 1):
            s = srcs[i]
            au = ", ".join(s.get("authors", [])[:3]) + (" et al." if len(s.get("authors", [])) > 3 else "")
            link = f' <a href="{esc(s["url"])}" rel="noopener noreferrer">{esc(s["url"])}</a>' if s.get("url") else ""
            h.append(f'<li id="ref-{n}">{esc(au)} ({esc(s.get("year",""))}). <i>{esc(s["title"])}</i>. {esc(s.get("venue",""))}.{link}</li>')
        h.append("</ol>")
    h.append(f'<p style="margin-top:28px"><a class="btn" href="../#c-{esc(cid)}">Open this entry in the interactive Lexicon →</a> <a class="btn" href="../">All Lexicon terms</a></p>')
    title = f'What is {c["term"]}? Definitions across {len(ds)} fields' if len(ds) > 1 else f'What is {c["term"]}? Definition and sources'
    return title, trim(c["intro"]), "\n".join(h), fields


def main():
    concepts, defs, rel, dist, srcs = load()
    by_id = {c["id"]: c for c in concepts}
    made = []
    for c in concepts:
        title, desc, body, fields = entry(c, defs, rel, dist, srcs, by_id)
        canon = SITE + f'lexicon/{c["slug"]}/'
        site = {"@type": "WebSite", "name": "Artificially Intelligent", "url": SITE}
        term = {"@context": "https://schema.org", "@type": "DefinedTerm", "name": c["term"], "description": c["intro"], "url": canon,
                "inDefinedTermSet": {"@type": "DefinedTermSet", "name": "The Lexicon of Intelligence", "url": SITE + "lexicon/"}}
        if c.get("alt"):
            term["alternateName"] = c["alt"]
        crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Artificially Intelligent", "item": SITE},
            {"@type": "ListItem", "position": 2, "name": "The Lexicon of Intelligence", "item": SITE + "lexicon/"},
            {"@type": "ListItem", "position": 3, "name": c["term"], "item": canon}]}
        out = ROOT / "lexicon" / c["slug"]
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(page(title=title, desc=desc, canon=canon, body=body, ld=[term, crumbs]), encoding="utf-8")
        made.append(c)
    # crawlable list inside the interactive page (the script replaces it on load)
    idx = ROOT / "lexicon" / "index.html"
    t = idx.read_text(encoding="utf-8")
    items = "".join(f'<li><a href="{esc(c["slug"])}/">{esc(c["term"])}</a>: {esc(trim(c["intro"], 140))}</li>' for c in made)
    block = ('<main id="main" tabindex="-1"><div class="wrap"><p class="kicker">Lexicon</p><h1>The Lexicon of Intelligence</h1>'
             '<p class="lede">How consciousness, intelligence, understanding, memory, identity and related terms are defined across philosophy, neuroscience, cognitive science, psychology and AI, with cited sources.</p>'
             f'<ul>{items}</ul><noscript><p>The interactive Lexicon needs JavaScript. Each term above also has its own page.</p></noscript></div></main>')
    t2 = re.sub(r'<main id="main" tabindex="-1">.*?</main>', lambda m: block, t, count=1, flags=re.S)
    idx.write_text(t2, encoding="utf-8")
    print("built", len(made), "lexicon term pages")


if __name__ == "__main__":
    main()
