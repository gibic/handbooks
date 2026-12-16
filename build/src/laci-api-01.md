# Part 1: Getting started

## Chapter 0: The JavaScript and TypeScript you need

You need six ideas to read laci-api: functions, objects, modules, `async`/`await`, JSON and TypeScript types. This chapter shows each one in the repo's own code, so nothing later comes as a surprise.

### Functions and modules

A module is one file. It shares things with `export` and takes things from other files with `import`. Here is the whole of `src/services/normalize.ts`:

```ts
export function normalizeEmail(email: string): string {
  return email.trim().toLowerCase();
}

export function normalizeUrl(raw: string): string {
  const url = new URL(raw);
  url.hash = "";
  return url.href;
}

// " News  Today " → "news today"
export function normalizeTag(name: string): string {
  return name.trim().toLowerCase().replace(/\s+/g, " ");
}
```

Each function takes a string and returns a cleaner string. `normalizeUrl` uses the built-in `URL` class: it parses the text, drops the `#fragment` part, and gives back the tidy form. Another file uses them like this:

```ts
import { normalizeTag, normalizeUrl } from "../services/normalize";
```

### Objects and types

TypeScript is JavaScript plus types. A type describes the shape of a value, and the checker warns you before the code runs when a value doesn't fit. `src/types.ts` describes what the app needs to start:

```ts
export type AppDeps = {
  db: Db;
  jwtSecret: string;
  net: NetDeps;
  scrapeTimeoutMs?: number;
  // Set from TRUSTED_PROXY; unset means rate limits key on the socket IP.
  trustedProxy?: TrustedProxy;
};
```

- `jwtSecret: string` means the field must be a string.
- The `?` in `scrapeTimeoutMs?` means the field may be left out.
- `Db`, `NetDeps` and `TrustedProxy` are types defined in other files and imported here.

### Generics

Some types take another type as a setting, written in angle brackets. When you see `new Hono<AppEnv>()`, read it as "a Hono app whose context holds the things listed in `AppEnv`". You don't need to write generics to follow this handbook, only to read them.

### async and await

Some work takes time: hashing a password, asking DNS for an address, fetching a page. Those functions return a promise, a value that arrives later. Inside an `async` function, `await` waits for it. From `src/routes/auth.ts`:

```ts
const passwordHash = await Bun.password.hash(body.password, {
  algorithm: "argon2id",
});
```

The next line runs only once the hash is ready. Remember this, because Chapter 13 shows one place where `await` is not allowed.

### JSON

JSON is the text format the API speaks. A bookmark goes over the wire like this:

```json
{ "url": "https://bun.com/", "title": "Bun", "tags": ["tools"] }
```

Hono turns a JavaScript object into JSON with `c.json(...)`, and reads a request's JSON body for you.

### Try it

1. Install Bun (Chapter 2 shows how), then make a file `play.ts` with `import { normalizeTag } from "./src/services/normalize";` and `console.log(normalizeTag("  Web   Dev "));`.
2. Run `bun play.ts`. You should see `web dev`.
3. Change the call to `normalizeTag(42)`. Run `bun check` and read the type error it gives.

### Official docs

- [MDN: How to use promises](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Async_JS/Promises)
- [MDN: Working with JSON](https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Scripting/JSON)
- [TypeScript for JavaScript programmers](https://www.typescriptlang.org/docs/handbook/typescript-in-5-minutes.html)
- [TypeScript: Object types](https://www.typescriptlang.org/docs/handbook/2/objects.html)
- [TypeScript: Generics](https://www.typescriptlang.org/docs/handbook/2/generics.html)

## Chapter 1: What we're building, a bookmark API

laci-api is a server that lets each user save web links, tag them and search them. It has no web page of its own: other programs talk to it over HTTP and get JSON back. That kind of program is called an API.

### HTTP in one minute

Every call to the API is a request and gets one response.

- **Method:** what you want to do. `GET` reads, `POST` creates, `PATCH` changes part of something, `DELETE` removes.
- **Path:** what you want to do it to, such as `/api/bookmarks/123`.
- **Headers:** extra facts, such as `Authorization: Bearer <token>` to say who you are.
- **Body:** the data you send, here always JSON.
- **Status code:** a number in the response. 200 means OK, 201 means created, 400 means your input was wrong, 401 means you're not logged in, 404 means not found, 409 means it already exists, 429 means slow down, 500 means the server broke.

### The routes

The `README.md` lists every route. They fall into four groups:

| Group | Routes | What they do |
| --- | --- | --- |
| Health | `GET /api/health` | Says whether the server and database work |
| Auth | `POST /api/auth/register`, `/login`, `GET /api/auth/me`, `/password`, `/logout-all`, `DELETE /api/auth/me` | Accounts, passwords and tokens |
| Bookmarks | `GET`, `POST /api/bookmarks`, `GET`, `PATCH`, `DELETE /api/bookmarks/:id`, `/refresh`, `/import`, `/export` | Saving, listing, searching and changing links |
| Tags | `GET /api/tags` | Your tags, each with a count |

A short session looks like this, once the server runs (Chapter 2):

```bash
curl -X POST localhost:3000/api/auth/register \
  -H 'content-type: application/json' \
  -d '{"email":"me@example.com","password":"password123"}'
# 201 {"user":{"id":"...","email":"me@example.com"},"token":"eyJ..."}

curl -X POST localhost:3000/api/bookmarks \
  -H 'content-type: application/json' \
  -H 'Authorization: Bearer eyJ...' \
  -d '{"url":"https://bun.com","tags":["tools"]}'
# 201 {"bookmark":{"id":"...","url":"https://bun.com/","title":"...","tags":[...]}}
```

Notice that the server added a title on its own. When you save a link without a title, laci-api fetches the page and reads its title (Chapters 17 and 18).

### How the folders are laid out

```text
src/
  index.ts        the entry point: reads settings, opens the database, starts the server
  app.ts          createApp(): puts middleware and routes together
  env.ts          checks the settings
  errors.ts       one error type for the whole app
  types.ts        shared types
  client.ts       a small command-line client
  routes/         auth.ts, bookmarks.ts, tags.ts
  middleware/     auth, rate limits, request ids, input checks
  services/       URL cleaning, safe fetching, page reading, bookmark files
  db/             schema.ts (the tables), index.ts (the connection), migrate.ts
drizzle/          the SQL migrations, one file per change
tests/            the tests, one file per area
```

Read it as three layers. Routes take a request and give a response. Services do the work that isn't about HTTP. The `db` folder talks to SQLite. Keeping them apart is why each part stays small enough to read.

### Why these tools

- **Bun** runs TypeScript directly, installs packages, runs tests and ships SQLite, all in one program.
- **Hono** is a small web framework built on web standards (`Request`, `Response`), so what you learn carries over to other runtimes.
- **SQLite** keeps the whole database in one file, with no separate server to install.
- **Drizzle** lets you write database queries in TypeScript and checks them as you type.
- **Zod** checks that incoming data has the right shape.

### Try it

1. Open `README.md` and find the route that would archive a bookmark. Which method and which body field does it use?
2. Open `CLAUDE.md` and read the Rules section. Pick one rule you don't understand yet and note it down; a later chapter explains it.

### Official docs

- [MDN: HTTP](https://developer.mozilla.org/en-US/docs/Web/HTTP)
- [MDN: HTTP messages](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Messages)
- [MDN: HTTP status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status)
- [Hono: Motivation](https://hono.dev/docs/concepts/motivation)

## Chapter 2: Meet Bun, install, run, watch

Bun is one program that does the jobs that usually take four: it runs JavaScript and TypeScript, installs packages, runs tests and checks types. By the end of this chapter laci-api runs on your machine.

### Install Bun

On macOS or Linux:

```bash
curl -fsSL https://bun.com/install | bash
```

On Windows, in PowerShell:

```powershell
powershell -c "irm bun.sh/install.ps1|iex"
```

Then check it with `bun --version`.

### Get the code and its packages

```bash
git clone https://github.com/gibic/laci-api
cd laci-api
bun install
```

`bun install` reads `package.json` and downloads what it lists into `node_modules/`. It also reads `bun.lock`, which pins the exact version of every package, so your copy matches the author's: Hono 5.0.1, Drizzle ORM 0.45.4, Zod 4.6.7 and so on.

```json
"dependencies": {
  "@hono/zod-validator": "^0.9.1",
  "drizzle-orm": "^0.45.4",
  "hono": "^5.0.1",
  "linkedom": "^0.18.15",
  "zod": "^4.6.7"
}
```

Notice what is missing: there is no SQLite package. Bun ships SQLite inside itself as `bun:sqlite`.

### Settings: the .env file

The server needs one secret, used to sign login tokens (Chapter 15). Make a file named `.env` in the project folder:

```bash
JWT_SECRET=paste-at-least-32-random-characters-here
```

One way to make a random value is `bun -e "console.log(crypto.randomUUID() + crypto.randomUUID())"`. Bun reads `.env` by itself when it starts, so the code just reads `process.env`. The file is listed in `.gitignore`, so the secret never goes into git.

`src/env.ts` checks the settings before anything else runs. If `JWT_SECRET` is missing or shorter than 32 characters, the server prints what is wrong and stops:

```ts
export function loadEnv(
  source: Record<string, string | undefined> = process.env,
): AppConfig {
  const result = EnvSchema.safeParse(source);

  if (!result.success) {
    const problems = result.error.issues.map(
      (i) => `- ${i.path.join(".")}: ${i.message}`,
    );
    console.error(`Invalid environment variables: \n${problems.join("\n")}`);
    process.exit(1);
  }
  return result.data;
}
```

Stopping early with a clear message is much better than starting and failing later in a confusing way. Chapter 6 explains `EnvSchema`.

### The four scripts

```json
"scripts": {
  "migrate": "bun src/db/migrate.ts",
  "start": "bun run migrate && bun src/index.ts",
  "dev": "bun run migrate && bun --watch src/index.ts",
  "test": "bun test"
}
```

- **`bun run migrate`** creates or updates the database file `data/laci.db` (Chapter 11).
- **`bun run start`** migrates, then starts the server.
- **`bun run dev`** does the same, but with `--watch`: when you save a file, Bun restarts the server for you.
- **`bun test`** runs every test (Chapter 21).

Run `bun run dev` now. You should see `Listening on http://localhost:3000/`. In a second terminal, run `curl localhost:3000/api/health` and you get `{"ok":true}`.

### TypeScript with no build step

In many setups you must compile TypeScript to JavaScript before running it. Bun runs `.ts` files directly; `bun src/index.ts` just works. Bun does not check types while running, though. It strips them and runs. To check types, run `bun check`, which reads `tsconfig.json` and reports the same errors as TypeScript's own checker. Two settings in that file matter most here:

- `"strict": true` turns on the strict checks, such as refusing a value that might be `undefined` where one is required.
- `"types": ["bun"]` tells the checker about Bun's own globals, such as `Bun.serve` and `Bun.password`.

### The entry point

`src/index.ts` is only 23 lines. Read it top to bottom:

```ts
const env = loadEnv();
const db = createDb(env.DATABASE_URL);
const app = createApp({
  db,
  jwtSecret: env.JWT_SECRET,
  net: { fetch, lookup: (hostname) => lookup(hostname, { all: true }) },
  trustedProxy: env.TRUSTED_PROXY && {
    proxies: env.TRUSTED_PROXY,
    header: env.TRUSTED_PROXY_HEADER,
  },
});

const server = Bun.serve({
  port: env.PORT,
  fetch: (req, server) => app.fetch(req, { server }),
});
console.log(`Listening on ${server.url}`);
```

Settings, then database, then app, then server. Each later chapter zooms into one of these lines.

### Try it

1. Delete the `JWT_SECRET` line from `.env` and run `bun run dev`. Read the error, then put the line back.
2. With `bun run dev` running, change `{ ok: true }` in the health route of `src/app.ts` to `{ ok: true, hello: "world" }`. Save, and call `/api/health` again without restarting anything.
3. Undo the change, then run `bun test`. Every test should pass.

### Official docs

- [Bun: Installation](https://bun.com/docs/installation)
- [Bun: Quickstart](https://bun.com/docs/quickstart)
- [Bun: TypeScript](https://bun.com/docs/typescript)
- [Bun: bun install](https://bun.com/docs/pm/cli/install)
- [Bun: Watch mode](https://bun.com/docs/runtime/watch-mode)
- [Bun: Environment variables](https://bun.com/docs/runtime/environment-variables)
- [Bun: bun check](https://bun.com/docs/runtime/check)
