#!/usr/bin/env python3
"""Rebuild the handbook pages that come from Markdown.

The handbooks that are already HTML pages (payload-beginners, go, node-hono,
react-typescript) are kept as they are and are not touched by this script.

Needs pandoc (https://pandoc.org). Run from anywhere:

    python3 build/build.py
"""
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "build" / "src"
TEMPLATE = ROOT / "build" / "template.html"

BOOKS = [
    {
        "dir": "laci-api",
        "title": "Laci API handbook: learn Bun, Hono and SQLite",
        "pages": [
            ("laci-api-00-overview.md", "index.html", "Overview"),
            ("laci-api-01.md", "part-1.html", "Part 1: Getting started"),
            ("laci-api-02.md", "part-2.html", "Part 2: Hono, the web layer"),
            ("laci-api-03.md", "part-3.html", "Part 3: SQLite, the data layer"),
            ("laci-api-04.md", "part-4.html", "Part 4: Users and security"),
            ("laci-api-05.md", "part-5.html", "Part 5: Features on top"),
            ("laci-api-06.md", "part-6.html", "Part 6: Testing and running it"),
            ("laci-api-07-appendices.md", "appendices.html", "Appendices"),
        ],
    },
    {
        "dir": "payload-tutorial",
        "title": "Learn Payload CMS: a hands-on tutorial",
        "pages": [
            ("payload-tutorial.md", "index.html", "Learn Payload CMS: a hands-on tutorial"),
        ],
    },
]


def build_book(book):
    out_dir = ROOT / book["dir"]
    out_dir.mkdir(exist_ok=True)
    pages = book["pages"]
    multi = len(pages) > 1
    for i, (src, out, title) in enumerate(pages):
        meta = {
            "pagetitle": title if title == book["title"] else f"{title} · {book['title']}",
            "book": book["title"],
            "root": "../",
        }
        if multi:
            meta["parts"] = [
                {"href": o, "title": t, **({"current": True} if o == out else {})}
                for _, o, t in pages
            ]
            if i > 0:
                meta["prev"] = {"href": pages[i - 1][1], "title": pages[i - 1][2]}
            if i < len(pages) - 1:
                meta["next"] = {"href": pages[i + 1][1], "title": pages[i + 1][2]}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(meta, f)
            meta_path = f.name
        subprocess.run(
            [
                "pandoc", str(SRC / src),
                "--from", "gfm",
                "--to", "html5",
                "--standalone",
                "--template", str(TEMPLATE),
                "--metadata-file", meta_path,
                "--toc", "--toc-depth", "3" if not multi else "2",
                "--highlight-style", "breezedark",
                "--output", str(out_dir / out),
            ],
            check=True,
        )
        Path(meta_path).unlink()
        print("built", out_dir.relative_to(ROOT) / out)


if __name__ == "__main__":
    for b in BOOKS:
        build_book(b)
