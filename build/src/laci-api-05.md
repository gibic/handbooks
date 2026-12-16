# Part 5: Features on top

## Chapter 18: Reading a page's details

When you save a link without a title, laci-api opens the page and reads its title, a short description, a preview image and an icon. `src/services/metadata.ts` does this in one function, `scrapeMetadata`. It is a good example of code that talks to the messy outside world: pages lie about their size, use odd text encodings and put addresses in many forms. The description, image and icon came in commit 10a4079; the safe fetch underneath it is Chapter 17.

### One function, one promise: never throw

```ts
// Checks the URL, fetches the page (redirects SSRF-checked too) and returns
// what it says about itself, or null when anything fails: blocked or
// unresolvable URL, blocked redirect, timeout, non-2xx, not HTML.
export async function scrapeMetadata(
  rawUrl: string,
  net: NetDeps,
  timeoutMs = 5000,
): Promise<PageMetadata | null> {
  try {
    const allowed = await assertUrlAllowed(rawUrl, net);
    const { res, url: finalUrl } = await safeFetch(allowed, net, {
      signal: AbortSignal.timeout(timeoutMs), // one timeout for every hop and the body
      headers: {
        "User-Agent": "BookmarkBot/1.0",
        Accept: "text/html,application/xhtml+xml",
      },
    });
```

The whole body sits in `try { ... } catch { return null; }`. Reading another website is "best effort": if anything goes wrong, the caller gets `null` and decides what to do. The create route uses the hostname as the title; the refresh route answers 422.

`AbortSignal.timeout(5000)` gives up after 5 seconds. The comment points out that one signal covers every redirect and the body download, so a slow site can't stretch it.

### Reading at most 512 KB

```ts
const MAX_BYTES = 512 * 1024;

// Reads at most `limit` bytes, then cancels the stream. Never trusts Content-Length.
async function readCapped(res: Response, limit: number): Promise<Uint8Array> {
  if (!res.body) return new Uint8Array(0);
  const reader = res.body.getReader();
  const chunks: Uint8Array[] = [];
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    const room = limit - size;
    chunks.push(value.length > room ? value.subarray(0, room) : value);
    size += Math.min(value.length, room);
    if (size >= limit) {
      await reader.cancel();
      break;
    }
  }
```

`await res.text()` would download the whole page, however large. Here the body is read as a **stream**, chunk by chunk, and the download is cancelled at 512 KB. The title and meta tags are near the top of a page, so this is plenty. "Never trusts Content-Length" means it doesn't believe the size the server claims; it counts the bytes itself.

### Turning bytes into text

```ts
// Content-Type charset, then <meta charset> in the first 1 KB, then UTF-8.
function decode(bytes: Uint8Array, contentType: string): string {
  const head = new TextDecoder().decode(bytes.subarray(0, 1024));
  const label =
    /charset=["']?([\w-]+)/i.exec(contentType)?.[1] ??
    /<meta[^>]+charset=["']?([\w-]+)/i.exec(head)?.[1] ??
    "utf-8";
  try {
    // bun-types only lists a few labels; any label the runtime doesn't know throws.
    return new TextDecoder(label as "utf-8").decode(bytes);
  } catch {
    return new TextDecoder().decode(bytes);
  }
}
```

Not every website uses UTF-8. An older Japanese or Indonesian site may use another **character encoding**. `TextDecoder` turns bytes into a string in the encoding you name, and this function looks in two places for the name before falling back to UTF-8. Notice `??`: it takes the first value that isn't `null` or `undefined`.

### Parsing HTML on the server with linkedom

In a browser you'd write `document.querySelector(...)`. A server has no `document`, so the app uses **linkedom**, a small library that builds one from an HTML string:

```ts
const { document } = parseHTML(
  decode(await readCapped(res, MAX_BYTES), type),
);
const meta = (key: string) =>
  document
    .querySelector(`meta[property="${key}"], meta[name="${key}"]`)
    ?.getAttribute("content");
```

Then it tries the usual tags in order: Open Graph (`og:title`), then Twitter cards (`twitter:title`), then the plain `<title>`:

```ts
const title =
  first("og:title", "twitter:title") ||
  clean(document.querySelector("title")?.textContent);
```

`clean` squeezes runs of spaces and newlines into one space. As a frontend developer you already know these selectors; the only new part is that they run on the server.

### Addresses from the page

An image may be written as `/img/cover.png`, which only makes sense next to the page's own address. `absoluteUrl` resolves it with `new URL(value, base)`, and keeps it only if it is http(s), has no user name or password, and is at most 2048 characters. A `<base href>` tag, if the page has one, changes the base, just as it does in a browser.

The icon is the first `rel="icon"` link, then an `apple-touch-icon`, and otherwise `/favicon.ico` on the final site. The comment on `absoluteUrl` is important: "the server stores it and never fetches it". Your frontend shows the image; the server never downloads it, so it is not an SSRF risk.

### Cutting text without breaking emoji

Titles are cut to 300 characters and descriptions to 1000. A plain `s.slice(0, 300)` can split an emoji in half, because JavaScript strings count **UTF-16 units**, and many emoji take two or more. `src/services/text.ts` uses `Intl.Segmenter` to cut only between characters as a reader sees them (called **graphemes**):

```ts
const graphemes = new Intl.Segmenter(undefined, { granularity: "grapheme" });

export function cut(s: string, max: number): string {
  if (s.length <= max) return s;
  let end = 0;
  for (const { index, segment } of graphemes.segment(s.slice(0, max + 2))) {
    if (index + segment.length > max) break;
    end = index + segment.length;
  }
  if (end > 0) return s.slice(0, end);
```

It walks the graphemes and stops before the one that would go past `max`. The rest of the function handles a rare case (one "character" longer than `max` by itself) so the result is never empty.

### The refresh route

`POST /api/bookmarks/:id/refresh` reads the saved page again:

```ts
const page = await scrapeMetadata(saved.url, net, scrapeTimeoutMs);
if (!page)
  throw new AppError("metadata_unavailable", "Could not read the page");
```

The update has one subtle line. It should replace the title only if the title is still the hostname fallback, not one you typed. And it compares inside SQL, so an edit you made while the page was loading is not overwritten:

```ts
title:
  page.title === null
    ? undefined
    : sql`CASE WHEN ${bookmarks.title} = ${hostname} THEN ${page.title} ELSE ${bookmarks.title} END`,
```

In Drizzle, `undefined` in `.set()` means "don't touch this column". Letting the database do the check in the same statement is the same idea as `tokenVersion + 1` written in SQL in Chapter 15: read and change in one step, so nothing can slip in between.

### Try it

1. In the repo folder run `bun -e 'import { cut } from "./src/services/text"; const s = "Hi 👋🏽 there"; console.log(JSON.stringify(s.slice(0, 4)), JSON.stringify(cut(s, 4)), JSON.stringify(cut(s, 7)))'`. The plain `slice` leaves a broken half character (`\ud83d`); `cut` gives `"Hi "` and `"Hi 👋🏽"`.
2. Start the server and save a link to a news article without a title. Compare `description`, `image_url` and `favicon_url` with what you see in the page's source (View source, search for `og:`).
3. Save a link with a typed title, then call `/refresh` on it. Does the title change? Why not?

### Official docs

- [linkedom on npm](https://www.npmjs.com/package/linkedom)
- [MDN: Intl.Segmenter](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/Segmenter)
- [MDN: Using the Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch)

## Chapter 19: Import and export

Every browser can export its bookmarks as one HTML file, in an old format called the **Netscape bookmark file**. laci-api can read that file (`POST /api/bookmarks/import`) and write one back (`GET /api/bookmarks/export?format=html`). This chapter shows how to parse a format by hand, how to save thousands of rows quickly, and how to send a file download. It all came in commit 5147372; the parser is in `src/services/bookmarkFile.ts`.

### What the file looks like

```html
<!DOCTYPE NETSCAPE-Bookmark-file-1>
<DL><p>
<DT><H3 PERSONAL_TOOLBAR_FOLDER="true">Bookmarks bar</H3>
<DL><p>
  <DT><H3>Learning</H3>
  <DL><p>
    <DT><A HREF="https://bun.com/docs" ADD_DATE="1765400000" TAGS="bun,runtime">Bun docs</A>
    <DT><A HREF="javascript:alert(1)">Not a link</A>
  </DL><p>
  <DT><A HREF="https://hono.dev/">Hono</A>
</DL><p>
</DL><p>
```

A folder is an `<H3>` followed by a `<DL>` list. A link is an `<A>` with `HREF`, and maybe `ADD_DATE` (seconds since 1970) and `TAGS`. laci-api has no folders, so a folder name becomes a tag on every link inside it.

### Why not use linkedom here?

Chapter 18 parsed pages with linkedom. The top of `bookmarkFile.ts` explains why this file does not:

```ts
// Read with a small scanner, not a DOM parser: the format is a flat run of
// tags, and the HTML parser behind linkedom slows down by the square of the
// nesting on some files well under 5 MB. Every step here is linear.
```

"By the square" means that a file nested twice as deep can take four times as long. With a 5 MB upload, a carefully built file could tie up the server. The answer is a small **scanner**: a loop that walks the text once, from left to right, and calls `onText` for text and `onTag` for each tag. "Linear" means the work grows in step with the file size, never faster. You don't need to read every line of `scan()`; the idea is what matters. When a tool is too slow or too general for the job, a 150-line loop you understand can be the safer choice.

### Turning tags into bookmarks

`parseBookmarkFile` keeps a stack of folder tags. Each `<DL>` pushes the current folder's tags, each `</DL>` pops them:

```ts
} else if (name === "dl") {
  endLink();
  endH3();
  if (close) {
    folders.pop();
  } else {
    const f = folder as { name: string; root: boolean } | null;
    folders.push(f && !f.root ? cleanTags(current(), [f.name]) : current());
  }
  folder = null;
}
```

Browser root folders like "Bookmarks bar" are skipped (`!f.root`), because as a tag they'd land on almost everything. Each link then goes through small cleaning functions: `cleanUrl` keeps only http(s) URLs without a password and runs `normalizeUrl` from Chapter 12; `cleanTitle` cuts to 300 characters with `cut` from Chapter 18 and falls back to the hostname; `cleanTags` keeps at most 10 tags; `cleanDate` uses the import time when `ADD_DATE` is missing, odd or in the future. A link that can't be saved is only counted as `invalid`, never an error, so one bad line doesn't sink the whole file.

### Saving thousands of rows at once

The route itself is short:

```ts
// A browser's bookmark file as the raw body. Never fetches a page.
.post("/import", async (c) => {
  const userId = c.get("userId");
  importLimit.hit(userId);
  const { entries, invalid } = parseBookmarkFile(await c.req.text());
  // Saving runs in one synchronous transaction, which blocks the server;
  // this keeps the worst case (10 new tags on every link) near 3 seconds.
  if (entries.length > IMPORT_MAX_LINKS) {
    throw new AppError(
      "validation_failed",
      `A file can hold at most ${IMPORT_MAX_LINKS} links; split it into smaller files`,
    );
  }
  const imported = db.transaction((tx) => importEntries(tx, userId, entries));
```

The body is the raw file (`c.req.text()`), not JSON. Notice "Never fetches a page": importing 20,000 links does not open 20,000 websites. Their titles come from the file.

`importEntries` does three things inside one transaction:

1. **Skips duplicates** with a `Set` of URLs already saved, plus each URL it has just seen in the file.
2. **Inserts in chunks of 500 rows.** One `INSERT` with 20,000 rows would pass SQLite's limit on query values, so `chunks()` splits the list: `const CHUNK = 500; // rows per INSERT, well under SQLite's variable limit`.
3. **Creates tags without errors on repeats**, with `onConflictDoNothing()`, then reads their ids back:

```ts
tx.insert(tags)
  .values(part.map((name) => ({ userId, name })))
  .onConflictDoNothing()
  .run();
```

`ON CONFLICT DO NOTHING` tells SQLite: "if this tag name already exists for this user (the unique index from Chapter 9), skip it quietly". The answer reports `imported`, `skipped_duplicates` and `invalid`, so the user knows what happened.

### A bigger body limit, only for this route

Chapter 5 set a 64 KB body limit for every request. A bookmark file can be much larger, so `src/app.ts` picks the limit by path:

```ts
// Bookmark files are big; every other body stays small.
const smallBody = bodyLimit({ maxSize: 64 * 1024 });
const importBody = bodyLimit({ maxSize: IMPORT_MAX_BYTES });
```

```ts
.use((c, next) =>
  c.req.path === IMPORT_PATH ? importBody(c, next) : smallBody(c, next),
)
```

`IMPORT_MAX_BYTES` is 5 MB. The import route also has its own rate limit of 5 imports a minute per user (`createRateLimiter(5, 60_000)`), because each one is heavy.

### Export: sending a file download

```ts
const headers = { "X-Content-Type-Options": "nosniff" };
if (c.req.valid("query").format === "html") {
  return c.body(toBookmarkFile(items), 200, {
    ...headers,
    "Content-Type": "text/html; charset=utf-8",
    "Content-Disposition": 'attachment; filename="bookmarks.html"',
  });
}
```

Three headers do the work. `Content-Disposition: attachment` tells the browser to download the file instead of showing it. `Content-Type` names the format. `X-Content-Type-Options: nosniff` tells the browser not to guess a different type, which matters because the file holds titles written by other websites. `toBookmarkFile` writes each link on one line and escapes `&`, `<`, `>` and `"` with `escapeHtml`, so a title like `<script>` stays text. Tags go in the `TAGS` attribute, which the importer reads back: export and then import gives you the same bookmarks.

The comment above the route says "Before /:id, which would match "export"". Hono tries routes in order, and `/:id` would happily treat the word `export` as an id. Order matters.

### Try it

1. Save the sample file above as `sample.html`. In the repo folder run `bun -e 'import { parseBookmarkFile } from "./src/services/bookmarkFile"; console.log(parseBookmarkFile(await Bun.file("sample.html").text()))'`. You get two entries and `invalid: 1`. The Bun docs link has the tags `learning`, `bun` and `runtime`; "Bookmarks bar" is not a tag.
2. Export your real browser bookmarks, then import them: `curl -X POST http://localhost:3000/api/bookmarks/import -H "Authorization: Bearer $TOKEN" --data-binary @bookmarks.html`. Run it twice and compare `imported` and `skipped_duplicates`.
3. Download `GET /api/bookmarks/export?format=html` and open it in a text editor. Find a bookmark with two tags and look at its `TAGS` attribute.

### Official docs

- [Hono: Body Limit middleware](https://hono.dev/docs/middleware/builtin/body-limit)
- [Hono: HonoRequest](https://hono.dev/docs/api/request) (`c.req.text()`)
- [Drizzle: SQLite insert](https://orm.drizzle.team/docs/sqlite/insert) (`onConflictDoNothing`)
- [SQLite: ON CONFLICT clause](https://www.sqlite.org/lang_conflict.html)

## Chapter 20: A typed client for your own API

You've written the server. Now you'll call it from TypeScript, with the editor knowing every route, every body and every answer, without writing a single type by hand. This is Hono's **RPC client**, `hc`. laci-api uses it in a small command-line tool, `src/client.ts`, added in commit 2afe27a. As a frontend developer, this is the chapter where server and frontend meet.

### One line exports every type

At the bottom of `src/app.ts`:

```ts
export type AppType = ReturnType<typeof createApp>;
```

`createApp` returns the Hono app built in Chapter 4. `ReturnType<typeof createApp>` is the type of that app, and it carries every route that was added with chaining: `.route("/api/auth", ...)`, `.post("/import", ...)` and so on. This is why Chapter 4 insisted on chaining (`new Hono().use(...).get(...).route(...)`) instead of separate `app.get(...)` statements: only a chain keeps the route types in the final value.

The word `type` matters too. The client imports only the type, never the server code:

```ts
import { hc } from "hono/client";
import type { AppType } from "./app";
```

`import type` is erased when the code runs, so the client doesn't load the database or start a server.

### Creating the client

```ts
const BASE_URL = process.env.API_URL ?? "http://localhost:3000";
const TOKEN_FILE = ".bookmark-token"; // listed in .gitignore

const token = await readToken();
const client = hc<AppType>(BASE_URL, {
  headers: token ? { Authorization: `Bearer ${token}` } : {},
});
```

`hc<AppType>(...)` gives you an object shaped like your routes. The URL path becomes property access, and the HTTP method becomes a `$` function:

| Server route | Client call |
| --- | --- |
| `POST /api/auth/login` | `client.api.auth.login.$post({ json })` |
| `GET /api/auth/me` | `client.api.auth.me.$get()` |
| `POST /api/auth/logout-all` | `client.api.auth["logout-all"].$post()` |
| `DELETE /api/auth/me` | `client.api.auth.me.$delete({ json })` |
| `GET /api/bookmarks` | `client.api.bookmarks.$get({ query: {} })` |

Notice `["logout-all"]`: a name with a dash isn't a valid JavaScript property name, so it's written with brackets.

### Typed bodies and typed answers

```ts
case "login": {
  const [email = "", password = ""] = args;
  const res = await client.api.auth.login.$post({
    json: { email, password },
  });
  if (res.status !== 200) await fail(res);
  const body = await res.json();
  await saveToken(body.token, body.user.email);
  break;
}
```

The `json` you send is checked against the Zod schema of that route (Chapter 6): leave out `password` and your editor underlines it. And `res.json()` is typed from what the route returns with `c.json(...)`, so `body.user.email` autocompletes. Because each route in laci-api returns `c.json(data, status)` with an explicit status, the client can tell answers apart by `res.status`. After `if (res.status !== 200) await fail(res);`, TypeScript knows the body is the success shape.

`fail` returns `Promise<never>`: a function that never returns normally (it calls `process.exit(1)`). That's how TypeScript knows code after it only runs on success.

### Keeping the token safe on disk

```ts
async function readToken(): Promise<string | undefined> {
  const file = Bun.file(TOKEN_FILE);
  return (await file.exists()) ? (await file.text()).trim() : undefined;
}
```

```ts
await writeFile(TOKEN_FILE, token, { mode: 0o600 }); // only you can read it
```

`Bun.file()` is Bun's quick way to read a file. Writing uses Node's `writeFile` with `mode: 0o600`, a file permission that lets only your own user account read or write it. The token is a password for the next 7 days (Chapter 15), so it is treated like one, and `.bookmark-token` is listed in `.gitignore` so it never ends up on GitHub. After `logout-all` or `delete-account`, the client deletes the file with `rm(TOKEN_FILE, { force: true })`.

### What this means for your frontend

The same `hc<AppType>` works in a React, Vue or Svelte app, as long as the frontend can import the `AppType` type from the server code (for example, in one repository with both). You get autocomplete for every route and a red underline when the server changes a field your frontend uses. It doesn't replace documentation for other people's clients; it's a tool for when you own both sides.

### Try it

1. Start the server (`bun run dev`). In a second terminal run `bun src/client.ts register you@example.com a-long-password`, then `bun src/client.ts add https://hono.dev/ hono docs`, then `bun src/client.ts list`.
2. Look at the new `.bookmark-token` file with `ls -l .bookmark-token`. The permissions should read `-rw-------`.
3. Open `src/client.ts` in your editor. Change `{ email, password }` in the `login` case to `{ email }` and see the type error. Then hover over `body` after `res.json()` to see the type your editor worked out. Undo the change afterwards.

### Official docs

- [Hono: RPC](https://hono.dev/docs/guides/rpc)
- [Bun: File I/O](https://bun.com/docs/runtime/file-io) (`Bun.file`)
