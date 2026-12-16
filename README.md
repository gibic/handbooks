# Handbooks

Step-by-step guides for learning web development, published as a static site with GitHub Pages.

| Handbook | Folder |
| --- | --- |
| React and TypeScript for beginners | `react-typescript/` |
| Node.js and Hono for beginners | `node-hono/` |
| Go for beginners | `go/` |
| Laci API handbook: learn Bun, Hono and SQLite | `laci-api/` |
| Payload CMS for beginners | `payload-beginners/` |
| Learn Payload CMS: a hands-on tutorial | `payload-tutorial/` |

## How it's built

- The site is plain HTML. There is no build step on GitHub: Pages serves the files on `main` as they are.
- The four beginner handbooks are single HTML pages, kept exactly as written.
- The Laci API handbook and the Payload tutorial are written in Markdown (`build/src/`). After changing them, rebuild their HTML with [pandoc](https://pandoc.org) installed:

  ```sh
  python3 build/build.py
  ```

- To add a new handbook that is already an HTML page, put it in its own folder as `index.html` and add a card to the root `index.html`.

To read it locally, open `index.html` in a browser, or run `python3 -m http.server` in this folder and visit http://localhost:8000.
