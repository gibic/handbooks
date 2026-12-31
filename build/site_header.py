#!/usr/bin/env python3
"""Put the shared sticky header at the top of every page of the site.

Edit HANDBOOKS below to add, rename or remove a handbook, then run:

    python3 build/site_header.py

It replaces whatever sits between the site-header markers in each page, so it
is safe to run again. build/build.py runs it too.
"""
import hashlib
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# (folder, short label shown in the header, full title)
HANDBOOKS = [
    ("react-typescript", "React + TypeScript", "Learn React and TypeScript by building Beat Grid"),
    ("shadcn-nextjs", "shadcn/ui + Next.js", "Learn shadcn/ui and Next.js by building Demo Drop"),
    ("react-query", "TanStack Query", "Learn TanStack Query by building Crate Digger"),
    ("zustand", "Zustand", "Learn Zustand by building Encore"),
    ("vue", "Vue", "Learn Vue by building Chordbook"),
    ("angular", "Angular", "Learn Angular by building Gig Ledger"),
    ("node-hono", "Hono", "Learn Hono by building Show of Hands"),
    ("drizzle", "Drizzle", "Learn Drizzle by building Spindle"),
    ("go", "Go", "Learn Go by building Pulse"),
    ("laci-api", "Laci API", "Laci API handbook: learn Bun, Hono and SQLite"),
    ("payload-beginners", "Payload CMS", "Payload CMS for beginners"),
    ("sveltekit-mdsvex", "SvelteKit blog", "Build a blog with SvelteKit and mdsvex"),
]

START = "<!-- site-header:start -->"
END = "<!-- site-header:end -->"
BLOCK = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
CURRENT = ' aria-current="page"'
CSS_LINK = re.compile(r'\s*<link rel="stylesheet" href="[^"]*assets/site-header\.css(\?v=\w+)?">')
STYLE_HREF = re.compile(r'(href="[^"]*assets/style\.css)(\?v=\w+)?"')


def css_version():
    """Short hash of the shared stylesheets. It changes whenever they change,
    so browsers fetch the new CSS instead of a cached copy."""
    h = hashlib.sha256()
    for name in ("style.css", "site-header.css"):
        h.update((ROOT / "assets" / name).read_bytes())
    return h.hexdigest()[:8]


VERSION = css_version()


def header_html(prefix, current):
    items = [(f"{prefix}index.html", "All handbooks", "All handbooks", current is None)]
    items += [(f"{prefix}{d}/index.html", short, full, current == d) for d, short, full in HANDBOOKS]
    links = "\n".join(
        f'    <li><a href="{href}" title="{html.escape(full)}"'
        f'{CURRENT if here else ""}>{html.escape(short)}</a></li>'
        for href, short, full, here in items
    )
    return (
        f"{START}\n"
        f'<div class="sh-bar" role="banner">\n'
        f'  <a class="sh-brand" href="{prefix}index.html" aria-label="Handbooks home">'
        f'<span class="sh-brand-text">Handbooks</span></a>\n'
        f'  <nav aria-label="Handbooks"><ul class="sh-links">\n{links}\n  </ul></nav>\n'
        f"</div>\n"
        f"<script>(function(){{var l=document.querySelector('.sh-links'),"
        f"a=l&&l.querySelector('[aria-current]');"
        f"if(!a)return;var x=a.getBoundingClientRect().left-l.getBoundingClientRect().left;"
        f"if(x+a.offsetWidth>l.clientWidth-24)l.scrollLeft=x-(l.clientWidth-a.offsetWidth)/2;}})();</script>\n"
        f"{END}"
    )


def apply(page):
    rel = page.relative_to(ROOT)
    depth = len(rel.parts) - 1
    prefix = "../" * depth
    current = rel.parts[0] if depth else None
    text = page.read_text(encoding="utf-8")

    css = f'<link rel="stylesheet" href="{prefix}assets/site-header.css?v={VERSION}">'
    text = STYLE_HREF.sub(lambda m: f'{m.group(1)}?v={VERSION}"', text)
    text = CSS_LINK.sub("", text)
    text = text.replace("</head>", f"{css}\n</head>", 1)

    block = header_html(prefix, current)
    if BLOCK.search(text):
        text = BLOCK.sub(lambda _: block, text, count=1)
    else:
        text = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + "\n" + block, text, count=1)
    page.write_text(text, encoding="utf-8")
    return rel


def main():
    pages = [ROOT / "index.html"]
    for d, _, _ in HANDBOOKS:
        pages += sorted((ROOT / d).glob("*.html"))
    for p in pages:
        print("header ->", apply(p))


if __name__ == "__main__":
    main()
