# Handbooks

Step-by-step guides for learning web development, published as a static site with GitHub Pages.

| Handbook | Folder |
| --- | --- |
| Learn React and TypeScript by building Beat Grid | `react-typescript/` |
| Learn shadcn/ui and Next.js by building Demo Drop | `shadcn-nextjs/` |
| Learn TanStack Query by building Crate Digger | `react-query/` |
| Learn Zustand by building Encore | `zustand/` |
| Learn Vue by building Chordbook | `vue/` |
| Learn Angular by building Gig Ledger | `angular/` |
| Learn Hono by building Show of Hands | `node-hono/` |
| Learn Drizzle by building Spindle | `drizzle/` |
| Learn Go by building Pulse | `go/` |
| Laci API handbook: learn Bun, Hono and SQLite | `laci-api/` |
| Payload CMS for beginners | `payload-beginners/` |
| Build a blog with SvelteKit and mdsvex | `sveltekit-mdsvex/` |

## How it's built

- The site is plain HTML. There is no build step on GitHub: Pages serves the files on `main` as they are.
- The beginner handbooks (React, shadcn/ui and Next.js, TanStack Query, Zustand, Vue, Angular, Hono, Drizzle, Go, Payload and SvelteKit) are single HTML pages, kept exactly as written. The React, TanStack Query, Zustand, Vue and Angular ones keep their live demos next to them, in `demos/`; the shadcn/ui and Next.js one keeps its screenshots in `img/`.
- The Laci API handbook is written in Markdown (`build/src/`). After changing them, rebuild its HTML with [pandoc](https://pandoc.org) installed:

  ```sh
  python3 build/build.py
  ```

- To add a new handbook that is already an HTML page, put it in its own folder as `index.html` and add a card to the root `index.html`.

To read it locally, open `index.html` in a browser, or run `python3 -m http.server` in this folder and visit http://localhost:8000.
