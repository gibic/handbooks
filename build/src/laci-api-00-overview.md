# Laci API handbook: learn Bun, Hono and SQLite

Dec 14, 2026 · @Gin

## About this handbook

This handbook teaches backend basics by running and reading laci-api, a real bookmark API built on Bun, Hono and SQLite (through Drizzle ORM). Every chapter walks through real files on main at commit ca3386c (202 tests), ends with one small exercise, and links the official docs for its topic.

- **Reader:** someone who knows basic JavaScript (variables, functions, `if`, loops) but has never built a backend. Chapter 0 covers the rest.
- **What they do:** run laci-api on their own machine in Chapter 2, then read, try and change it chapter by chapter.
- **Follow the history:** the repo was built in small commits, in roughly this handbook's order. Each chapter names the commit where its code first appeared, so the reader can check it out and see the smaller version first.
- **Chapter shape:** what you'll learn, the idea in plain words, a code walk through the real files, a Try it exercise, and Official docs.
- **Versions:** Bun 1.4 (types 1.4.5), Hono 5.0.1, Drizzle ORM 0.45.4, drizzle-kit 0.31.11, Zod 4.6.7, TypeScript 7.0.2, as pinned in bun.lock.
- **Layout:** one tab per part once the chapters are written, so each tab stays readable.

## Outline

The handbook has 23 chapters (0 to 22) in 6 parts, plus 2 appendices. Parts 2 and 3 carry the Hono and SQLite depth; Bun runs through every part.

### Part 1: Getting started

**0. Before you start: the JavaScript and TypeScript you need**

- **Learn:** objects, functions, `async`/`await`, promises, JSON, imports, and TypeScript types and generics, only as far as laci-api uses them.
- **Code:** `src/services/normalize.ts` (three small functions), `src/types.ts` (types that describe the app).
- **Docs:** [MDN: How to use promises](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Async_JS/Promises), [MDN: Working with JSON](https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Scripting/JSON), [TypeScript for JavaScript programmers](https://www.typescriptlang.org/docs/handbook/typescript-in-5-minutes.html), [TypeScript: Object types](https://www.typescriptlang.org/docs/handbook/2/objects.html), [TypeScript: Generics](https://www.typescriptlang.org/docs/handbook/2/generics.html)

**1. What we're building: a bookmark API**

- **Learn:** what an API is, HTTP methods, status codes and JSON bodies; laci-api's routes; how the folders are laid out.
- **Code:** `README.md` (the API table), the layout in `CLAUDE.md`, `package.json`.
- **Docs:** [MDN: HTTP](https://developer.mozilla.org/en-US/docs/Web/HTTP), [MDN: HTTP messages](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Messages), [MDN: HTTP status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status), [Hono: Motivation](https://hono.dev/docs/concepts/motivation)

**2. Meet Bun: install, run, watch**

- **Learn:** install Bun, `bun install` and `bun.lock`, the four scripts (`dev`, `start`, `test`, `migrate`), watch mode, running TypeScript with no build step, `.env` loading.
- **Code:** `package.json` scripts, `tsconfig.json`, `src/index.ts`, `.gitignore`. First commit to look at: `7cfc8b6` (first Hono server).
- **Docs:** [Bun: Installation](https://bun.com/docs/installation), [Bun: Quickstart](https://bun.com/docs/quickstart), [Bun: TypeScript](https://bun.com/docs/typescript), [Bun: bun install](https://bun.com/docs/pm/cli/install), [Bun: Watch mode](https://bun.com/docs/runtime/watch-mode), [Bun: Environment variables](https://bun.com/docs/runtime/environment-variables)

### Part 2: Hono, the web layer

**3. Your first Hono server**

- **Learn:** how `Bun.serve` hands each request to `app.fetch`, a route, the Context `c`, `c.json` with a status code.
- **Code:** `Bun.serve` in `src/index.ts`, `GET /api/health` in `src/app.ts`, `src/routes/tags.ts` (one short route). Commit `7cfc8b6`.
- **Docs:** [Hono: Getting started with Bun](https://hono.dev/docs/getting-started/bun), [Hono: App](https://hono.dev/docs/api/hono), [Hono: Routing](https://hono.dev/docs/api/routing), [Hono: Context](https://hono.dev/docs/api/context), [Bun: HTTP server](https://bun.com/docs/runtime/http/server)

**4. Structuring an app: sub-apps and dependencies**

- **Learn:** `createApp(deps)` as a factory, sub-apps joined with `.route()`, chaining so types flow through, passing the database and network in (`AppDeps`, `AppEnv`), why route order matters (`/export` before `/:id`).
- **Code:** `src/app.ts`, `src/types.ts`, the signatures of `authRoutes`, `bookmarkRoutes` and `tagRoutes`. Commit `1514317`.
- **Docs:** [Hono: Best practices](https://hono.dev/docs/guides/best-practices), [Hono: Routing](https://hono.dev/docs/api/routing), [Hono: HonoRequest](https://hono.dev/docs/api/request)

**5. Middleware**

- **Learn:** the onion model and `next()`, `c.set`/`c.get`, the `X-Request-Id` header, a body size limit per path, `defineMiddleware`.
- **Code:** `src/middleware/requestId.ts`, `bodyLimit` in `src/app.ts`, `.use(requireAuth(deps))` in `src/routes/bookmarks.ts`. Commits `1514317` (request ids) and `22c47ff` (body limit).
- **Docs:** [Hono: Middleware concept](https://hono.dev/docs/concepts/middleware), [Hono: Middleware guide](https://hono.dev/docs/guides/middleware), [Hono: Handler helper](https://hono.dev/docs/helpers/handler), [Hono: Body Limit](https://hono.dev/docs/middleware/builtin/body-limit), [Hono: Request ID](https://hono.dev/docs/middleware/builtin/request-id) (Hono's built-in version)

**6. Checking input with Zod**

- **Learn:** schemas, `coerce` and `default`, `transform` and `pipe`, `refine`, `safeParse`, the `validate()` wrapper and `c.req.valid()`; settings checked the same way.
- **Code:** `src/middleware/validator.ts`, `CreateBookmark`, `PatchBookmark`, `ListQuery` and `TagList` in `src/routes/bookmarks.ts`, `src/services/normalize.ts`, `src/env.ts`. Commits `fb9fa92`, `1812770`.
- **Docs:** [Hono: Validation](https://hono.dev/docs/guides/validation), [Zod: Basic usage](https://zod.dev/basics), [Zod: Defining schemas](https://zod.dev/api), [Zod: Customizing errors](https://zod.dev/error-customization)

**7. Errors that are safe to show**

- **Learn:** one error shape (`{ error, code, requestId }`), `AppError` and its status table, `onError` and `notFound`, turning library errors into clear codes, logging details without sending them to the client.
- **Code:** `src/errors.ts`, `app.onError` and `app.notFound` in `src/app.ts`. Commit `22c47ff`.
- **Docs:** [Hono: Exception](https://hono.dev/docs/api/exception), [Hono: App](https://hono.dev/docs/api/hono), [Bun: Error handling](https://bun.com/docs/runtime/http/error-handling), [MDN: HTTP status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status)

### Part 3: SQLite, the data layer

**8. SQLite basics**

- **Learn:** a database in one file, tables, rows and columns, a first `SELECT` and `INSERT`, poking at `data/laci.db` with the `sqlite3` shell and with `bun:sqlite` directly.
- **Code:** `createDb` in `src/db/index.ts`, the health check query `select 1 from users limit 1`. Commit `28ee65f`.
- **Docs:** [SQLite in 5 minutes or less](https://www.sqlite.org/quickstart.html), [Appropriate uses for SQLite](https://www.sqlite.org/whentouse.html), [SQLite command-line shell](https://www.sqlite.org/cli.html), [SQL as understood by SQLite](https://www.sqlite.org/lang.html), [Bun: SQLite](https://bun.com/docs/runtime/sqlite)

**9. Designing the tables**

- **Learn:** the four tables (users, bookmarks, tags, bookmark\_tags), primary keys and UUIDv7 ids, foreign keys with `ON DELETE CASCADE`, unique indexes as the real guard, a many-to-many link table, booleans and times stored as integers.
- **Code:** `src/db/schema.ts`, `drizzle/0000_users.sql`, `0001_bookmarks.sql`, `0002_tags.sql`. Commits `3c81580`, `ecdeb48`.
- **Docs:** [SQLite: CREATE TABLE](https://www.sqlite.org/lang_createtable.html), [SQLite: Foreign keys](https://www.sqlite.org/foreignkeys.html), [SQLite: CREATE INDEX](https://www.sqlite.org/lang_createindex.html), [SQLite: Datatypes](https://www.sqlite.org/datatype3.html), [Drizzle: Schema declaration](https://orm.drizzle.team/docs/sqlite/sql-schema-declaration), [Drizzle: SQLite column types](https://orm.drizzle.team/docs/sqlite/column-types), [Drizzle: Indexes and constraints](https://orm.drizzle.team/docs/sqlite/indexes-constraints), [Bun: Utils](https://bun.com/docs/runtime/utils)

**10. Connecting: Drizzle on bun:sqlite and the three pragmas**

- **Learn:** what an ORM adds over raw SQL, strict mode, why `foreign_keys = ON`, WAL mode and `busy_timeout` are set on every connection.
- **Code:** `src/db/index.ts`. Commit `28ee65f`.
- **Docs:** [Drizzle: Get started with Bun SQLite](https://orm.drizzle.team/docs/get-started/bun-sqlite-new), [Drizzle: Bun SQLite connection](https://orm.drizzle.team/docs/sqlite/connect-bun-sqlite), [SQLite: foreign\_keys pragma](https://www.sqlite.org/pragma.html#pragma_foreign_keys), [SQLite: journal\_mode pragma](https://www.sqlite.org/pragma.html#pragma_journal_mode), [SQLite: busy\_timeout pragma](https://www.sqlite.org/pragma.html#pragma_busy_timeout), [SQLite: Write-ahead logging](https://www.sqlite.org/wal.html)

**11. Migrations: changing the database safely**

- **Learn:** generating SQL from the schema with drizzle-kit, the migration journal, applying migrations at start, never editing an applied migration, a data migration that cleans old rows.
- **Code:** `drizzle.config.ts`, `drizzle/*.sql` and `drizzle/meta/_journal.json`, `src/db/migrate.ts` (`normalizeStoredUrls`), `0003_token_version.sql`, `0004_rich_metadata.sql`. Commit `a1553ab`.
- **Docs:** [Drizzle: Migrations](https://orm.drizzle.team/docs/sqlite/migrations), [Drizzle: drizzle-kit generate](https://orm.drizzle.team/docs/sqlite/drizzle-kit-generate), [Drizzle: drizzle-kit migrate](https://orm.drizzle.team/docs/sqlite/drizzle-kit-migrate), [Drizzle: Config file](https://orm.drizzle.team/docs/sqlite/drizzle-config-file)

**12. Reading data**

- **Learn:** `select`, `where`, `and`/`or`/`eq`; a left join with `count` and `groupBy`; `findFirst`; search with `LIKE` and escaping; an `exists` subquery for the tag filter; cursor pagination with row values; why the `(user_id, created_at, id)` index exists.
- **Code:** `src/routes/tags.ts`, `GET /` in `src/routes/bookmarks.ts`, `decodeCursor`/`encodeCursor`, `loadTags`, `getOwned`. Commits `ce384f8`, `cfb51d2`.
- **Docs:** [Drizzle: Select](https://orm.drizzle.team/docs/sqlite/select), [Drizzle: Filters](https://orm.drizzle.team/docs/sqlite/operators), [Drizzle: Joins](https://orm.drizzle.team/docs/sqlite/joins), [Drizzle: Relational queries](https://orm.drizzle.team/docs/sqlite/rqb), [Drizzle: sql operator](https://orm.drizzle.team/docs/sqlite/sql), [SQLite: SELECT](https://www.sqlite.org/lang_select.html), [SQLite: Expressions and LIKE](https://www.sqlite.org/lang_expr.html), [SQLite: Row values](https://www.sqlite.org/rowvalue.html), [SQLite: Query optimizer overview](https://www.sqlite.org/optoverview.html)

**13. Writing data safely**

- **Learn:** `insert ... returning`, `update`, `delete`; transactions in synchronous `bun:sqlite` (no `await` inside); doing slow work before the transaction; a unique-constraint error turned into 409; `INSERT OR IGNORE`; cleaning up unused tags; every query filtered by owner, so another user's row is a 404.
- **Code:** `POST /`, `PATCH /:id` and `DELETE /:id` in `src/routes/bookmarks.ts`, `linkTags`, `deleteOrphanTags`, `importEntries`, `toAppError` in `src/errors.ts`. Commits `ce384f8`, `cfb51d2`.
- **Docs:** [Drizzle: Insert](https://orm.drizzle.team/docs/sqlite/insert), [Drizzle: Update](https://orm.drizzle.team/docs/sqlite/update), [Drizzle: Delete](https://orm.drizzle.team/docs/sqlite/delete), [Drizzle: Transactions](https://orm.drizzle.team/docs/sqlite/transactions), [SQLite: INSERT](https://www.sqlite.org/lang_insert.html), [SQLite: RETURNING](https://www.sqlite.org/lang_returning.html), [SQLite: ON CONFLICT](https://www.sqlite.org/lang_conflict.html), [SQLite: Transactions](https://www.sqlite.org/lang_transaction.html), [SQLite: Isolation](https://www.sqlite.org/isolation.html)

### Part 4: Users and security

**14. Accounts and passwords**

- **Learn:** register and login, hashing with argon2id through `Bun.password`, why a dummy hash keeps login timing the same, normalized emails, a unique email index.
- **Code:** `/register` and `/login` in `src/routes/auth.ts`, `DUMMY_HASH`, `normalizeEmail`. Commit `e532aa3`.
- **Docs:** [Bun: Hashing](https://bun.com/docs/runtime/hashing)

**15. Logging in with JWT**

- **Learn:** what a token holds (`sub`, `ver`, `iat`, `exp`), signing with HS256, the `jwt` middleware, the extra checks in `requireAuth`, a token version that logs out every device, changing the password, deleting an account.
- **Code:** `signToken`, `/password`, `/logout-all` and `DELETE /me` in `src/routes/auth.ts`, `src/middleware/auth.ts`, `users.tokenVersion` in `src/db/schema.ts`. Commits `40a7830`, `7ef93c5`, `ca3386c`.
- **Docs:** [Hono: JWT middleware](https://hono.dev/docs/middleware/builtin/jwt), [Hono: JWT helper](https://hono.dev/docs/helpers/jwt)

**16. Rate limits**

- **Learn:** a fixed-window counter in memory, the `Retry-After` header, keying by IP (one IPv6 /64 counts as one client), reading the real client IP behind a trusted proxy.
- **Code:** `src/middleware/rateLimit.ts` (`createRateLimiter`, `clientKey`, `clientIp`, `parseTrustedProxies`), the limiters in `src/app.ts`, `TRUSTED_PROXY` in `src/env.ts`. Commits `40a7830`, `c3e9510`.
- **Docs:** [Bun: HTTP server](https://bun.com/docs/runtime/http/server) (`requestIP`), [Node.js: net](https://nodejs.org/api/net.html) (`BlockList`, `isIP`), [Hono: ConnInfo helper](https://hono.dev/docs/helpers/conninfo) (Hono's other way to get the IP), [MDN: HTTP status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status)

**17. Fetching other websites safely (SSRF)**

- **Learn:** what server-side request forgery is, blocked address ranges, checking DNS answers, pinning the request to the checked IP, re-checking every redirect, passing `fetch` and DNS in as `NetDeps` so tests never touch the network.
- **Code:** `src/services/ssrf.ts` (`isBlockedIp`, `assertUrlAllowed`, `safeFetch`), the real `NetDeps` in `src/index.ts`. Commits `f7a65be`, `31586f4`, `7b4a961`, `bd80fbf`.
- **Docs:** [Bun: fetch](https://bun.com/docs/runtime/networking/fetch), [Bun: DNS](https://bun.com/docs/runtime/networking/dns), [Node.js: dns](https://nodejs.org/api/dns.html), [Node.js: net](https://nodejs.org/api/net.html), [MDN: Using the Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch)

### Part 5: Features on top

**18. Reading page details**

- **Learn:** a timeout and a size cap on a fetch, decoding the page's charset, reading `og:` tags with linkedom, making image links absolute, cutting text without breaking an emoji, the refresh route.
- **Code:** `scrapeMetadata` in `src/services/metadata.ts`, `cut` in `src/services/text.ts`, `POST /:id/refresh` in `src/routes/bookmarks.ts`. Commit `10a4079`.
- **Docs:** [linkedom on npm](https://www.npmjs.com/package/linkedom), [MDN: Intl.Segmenter](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/Segmenter), [MDN: Using the Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch)

**19. Import and export**

- **Learn:** parsing the bookmark file every browser exports, a 5 MB body limit on one route, inserting thousands of rows in chunks, skipping duplicates, writing the same file format back out.
- **Code:** `parseBookmarkFile` and `toBookmarkFile` in `src/services/bookmarkFile.ts`, `POST /import` and `GET /export` in `src/routes/bookmarks.ts`. Commit `5147372`.
- **Docs:** [Hono: Body Limit](https://hono.dev/docs/middleware/builtin/body-limit), [Hono: HonoRequest](https://hono.dev/docs/api/request), [Drizzle: Insert](https://orm.drizzle.team/docs/sqlite/insert), [SQLite: ON CONFLICT](https://www.sqlite.org/lang_conflict.html)

**20. A typed client for free**

- **Learn:** exporting `AppType`, `hc<AppType>` giving typed calls with no extra code, a small command-line client, saving a token file only you can read.
- **Code:** `AppType` in `src/app.ts`, `src/client.ts`. Commit `2afe27a`.
- **Docs:** [Hono: RPC](https://hono.dev/docs/guides/rpc), [Bun: File I/O](https://bun.com/docs/runtime/file-io)

### Part 6: Testing and running it

**21. Testing with bun test**

- **Learn:** testing through HTTP with `app.request`, a fresh in-memory database per test, fake `fetch` and DNS, silencing expected error logs, one failing test per bug fix.
- **Code:** `tests/helpers.ts` (`testApp`, `testAppWithDb`, `fakeNet`, `fakeFetch`, `fakeLookup`), `tests/tags.test.ts`, `tests/app.test.ts`. Commits `7999ea6`, `c1de862`.
- **Docs:** [Bun: Test runner](https://bun.com/docs/test), [Bun: Writing tests](https://bun.com/docs/test/writing-tests), [Bun: Mocks](https://bun.com/docs/test/mocks), [Bun: Lifecycle hooks](https://bun.com/docs/test/lifecycle), [Hono: Testing guide](https://hono.dev/docs/guides/testing), [Hono: Testing helper](https://hono.dev/docs/helpers/testing)

**22. Running it for real**

- **Learn:** the required settings, migrate then start, running behind Nginx or Cloudflare, where the data file lives and what the WAL files are.
- **Code:** the Run and settings sections of `README.md`, the `start` script, `src/env.ts`.
- **Docs:** [Bun: Environment variables](https://bun.com/docs/runtime/environment-variables), [SQLite: Write-ahead logging](https://www.sqlite.org/wal.html), [Appropriate uses for SQLite](https://www.sqlite.org/whentouse.html)

### Appendices

- **A. How the code grew:** the 35 commits from `6759833` (init) to `ca3386c`, grouped by chapter, with the `git checkout` command for each, so the reader can rebuild the API step by step.
- **B. Glossary:** API, route, middleware, schema, migration, transaction, index, token, hash, SSRF and the other terms, one line each.

All links were checked on Dec 14, 2026 against each site's own navigation or index page.

## Decisions

- **Outline:** approved by Gin on Dec 14, 2026, and written as outlined.
- **Starting level:** basic JavaScript, as above.
- **Language:** English. Code, file names and the official docs are in English too.
