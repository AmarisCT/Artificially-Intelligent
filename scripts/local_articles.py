#!/usr/bin/env python3
"""Load articles written directly in the repo (content/articles/*.md).

These sit alongside the articles that come from the Architect feed. They flow
through the same generator (scripts/build_published.py), so each one gets a
page, a library card, a manifest entry, a sitemap entry and an RSS item.
If an article with the same slug later arrives from Architect, the Architect
copy wins and the local file is ignored, so nothing is ever listed twice.

File format: a front-matter block between "---" lines (key: value, one per
line; "about:" may repeat as "Name | URL"), then the body. In the body,
"## Heading" is a section heading, blank lines separate paragraphs, "*x*" is
italic, and bare URLs become links. A "## Sources" heading starts the source
list (one source per paragraph).
"""
from __future__ import annotations
import html
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
DIR = ROOT / "content" / "articles"


def slugify(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def _inline(text: str) -> str:
    out = html.escape(text, quote=False)
    out = re.sub(r"\*([^*\n]+)\*", r"<em>\1</em>", out)
    out = re.sub(r"(https?://[^\s<]+[^\s<.,;:)])", lambda m: f'<a href="{m.group(1)}" rel="noopener noreferrer">{m.group(1)}</a>', out)
    return out


def body_to_html(body: str) -> str:
    parts = []
    for block in re.split(r"\n\s*\n", body.strip()):
        block = block.strip()
        if not block:
            continue
        if block.startswith("## "):
            title = block[3:].strip()
            if title.lower() == "sources":
                # The reader looks for a paragraph that says only "Sources".
                parts.append("<p><strong>Sources</strong></p>")
            else:
                parts.append(f"<h2>{html.escape(title, quote=False)}</h2>")
        else:
            parts.append(f"<p>{_inline(' '.join(block.split()))}</p>")
    return "".join(parts)


def load():
    items = []
    if not DIR.exists():
        return items
    for path in sorted(DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
        if not m:
            raise ValueError(f"{path.name}: missing front matter")
        meta, about = {}, []
        for line in m.group(1).splitlines():
            if ":" not in line:
                continue
            k, v = line.split(":", 1)
            k, v = k.strip(), v.strip()
            if k == "about":
                name, _, url = v.partition("|")
                about.append({"name": name.strip(), "url": url.strip()})
            else:
                meta[k] = v
        for required in ("id", "title", "description", "category", "date"):
            if not meta.get(required):
                raise ValueError(f"{path.name}: missing '{required}'")
        body_md = m.group(2)
        src_split = re.split(r"\n## Sources\s*\n", body_md, maxsplit=1)
        citations = []
        if len(src_split) == 2:
            for block in re.split(r"\n\s*\n", src_split[1].strip()):
                if block.strip():
                    citations.append(" ".join(block.split()))
        items.append({
            "id": meta["id"], "title": meta["title"], "description": meta["description"],
            "category": meta["category"], "date": meta["date"],
            "seo_title": meta.get("seo_title") or meta["title"],
            "keywords": [k.strip() for k in meta.get("keywords", "").split(",") if k.strip()],
            "about": about, "citations": citations,
            "body": body_to_html(body_md), "slug": slugify(meta["title"]),
        })
    return items
