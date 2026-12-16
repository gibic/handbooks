# Appendices

## Appendix A: How the code grew

laci-api was built in 35 commits, from `6759833` (init) on Dec 11, 2026 to `ca3386c` on Dec 14, 2026. Reading an early commit shows a feature at its smallest, before later fixes made it longer. This table lists every commit, oldest first, with the chapter that explains it.

### How to visit a commit

```bash
git clone https://github.com/gibic/laci-api.git
cd laci-api
git checkout 7cfc8b6        # any commit from the table
bun install                 # packages can differ between commits
# read the files, run them, compare with main
git checkout main           # back to the finished version
```

A few tips:

- `git checkout <commit>` puts you in "detached HEAD" state. That's normal for reading; just don't commit there.
- Scripts and settings change over time, so read `package.json` and `src/env.ts` at that commit before running it.
- Older commits have fewer migrations. Use a separate database file, for example `DATABASE_URL=./data/old.db`, so your main `data/laci.db` isn't touched.
- `git show <commit>` shows exactly what one commit changed, and `git diff 7cfc8b6 main -- src/app.ts` shows how one file grew.

### All 35 commits

| # | Commit | Date | What changed | Chapter |
| --- | --- | --- | --- | --- |
| 1 | `6759833` | Dec 11 | init: an empty Bun project | 2 |
| 2 | `3d39e7e` | Dec 11 | add the hono package | 3 |
| 3 | `7cfc8b6` | Dec 11 | first Hono server with a health check | 2, 3 |
| 4 | `4dc30c4` | Dec 11 | add the zod package | 6 |
| 5 | `fb9fa92` | Dec 11 | load and check settings in `src/env.ts` | 6 |
| 6 | `589efc3` | Dec 11 | update dependencies | 2 |
| 7 | `28ee65f` | Dec 11 | SQLite setup, users table, first migration | 8, 10 |
| 8 | `1514317` | Dec 11 | `createApp`, health route, request id middleware | 4, 5 |
| 9 | `22c47ff` | Dec 11 | `AppError`, `onError`, 64 KB body limit | 5, 7 |
| 10 | `1812770` | Dec 11 | add `@hono/zod-validator` | 6 |
| 11 | `e532aa3` | Dec 11 | register and login | 14 |
| 12 | `40a7830` | Dec 11 | rate limits, JWT middleware, `GET /me` | 15, 16 |
| 13 | `3c81580` | Dec 11 | bookmarks table and indexes | 9 |
| 14 | `ce384f8` | Dec 11 | bookmark routes (create, read, update, delete) | 12, 13 |
| 15 | `f7a65be` | Dec 11 | linkedom and the first SSRF guard | 17 |
| 16 | `ecdeb48` | Dec 11 | tags and bookmark\_tags tables | 9 |
| 17 | `cfb51d2` | Dec 11 | tag routes, URL and tag normalization | 12, 13 |
| 18 | `a1553ab` | Dec 11 | normalize stored URLs during migration | 11 |
| 19 | `2afe27a` | Dec 11 | the typed CLI client | 20 |
| 20 | `ad131d8` | Dec 11 | health check route (one line) | 3 |
| 21 | `e2b22e3` | Dec 11 | real DNS lookup passed in `src/index.ts`, more bookmark tests | 4, 17 |
| 22 | `7999ea6` | Dec 11 | tests split into files, shared helpers | 21 |
| 23 | `70364cc` | Dec 11 | health check reads the database | 8 |
| 24 | `ce7f4a4` | Dec 11 | stricter URL checks in the SSRF guard and bookmark routes | 17 |
| 25 | `17bd8cc` | Dec 11 | README: API table, CLI, development | 1, 22 |
| 26 | `8ac8925` | Dec 11 | CLAUDE.md commands | 1 |
| 27 | `c1de862` | Dec 11 | test: deleting a user removes their data | 9, 21 |
| 28 | `31586f4` | Dec 13 | SSRF: block IPv6 ranges that carry an IPv4 address | 17 |
| 29 | `c3e9510` | Dec 13 | rate limits behind a trusted proxy | 16 |
| 30 | `7ef93c5` | Dec 13 | revoke tokens with `token_version` | 15 |
| 31 | `7b4a961` | Dec 14 | SSRF: block IPv4-translated and site-local IPv6 | 17 |
| 32 | `bd80fbf` | Dec 14 | save private and local links without fetching them | 17 |
| 33 | `5147372` | Dec 14 | import and export bookmark files | 19 |
| 34 | `10a4079` | Dec 14 | description, image and icon from the page; refresh route | 18 |
| 35 | `ca3386c` | Dec 14 | change password, log out everywhere, delete account | 15 |

The dates are the commit dates in the repo's own log.

## Appendix B: Glossary

One line each, in the sense this handbook uses. The number is the chapter where the term matters most.

- **API** (1): a set of URLs a program can call to read or change data, here answering in JSON.
- **argon2id** (14): a slow, memory-hungry password hashing method, used through `Bun.password`.
- **async / await** (0): a way to write code that waits for a result (a promise) without blocking everything else.
- **body limit** (5): the largest request body the server accepts before answering 413.
- **bun:sqlite** (8): Bun's built-in SQLite driver; it is synchronous.
- **cascade** (9): `ON DELETE CASCADE`, which deletes child rows when the parent row is deleted.
- **CIDR range** (16): a block of IP addresses written as address/size, such as `10.0.0.0/8`.
- **Context (`c`)** (3): the object Hono passes to every handler, with the request and helpers like `c.json`.
- **cursor pagination** (12): fetching the next page by "after this item" instead of by page number.
- **DNS** (17): the system that turns a name like `example.com` into IP addresses.
- **DNS rebinding** (17): a trick where a name answers with a safe address first and a private one later.
- **Drizzle ORM** (10): a TypeScript library that writes SQL for you from typed table definitions.
- **drizzle-kit** (11): Drizzle's command-line tool that generates migration files from the schema.
- **environment variable** (22): a setting given to a program from outside, like `JWT_SECRET`.
- **foreign key** (9): a column that must match a row in another table.
- **grapheme** (18): one character as a reader sees it, which may be several UTF-16 units.
- **handler** (3): the function that answers one route.
- **hash** (14): a one-way scrambling of a password, so the real password is never stored.
- **hc / RPC client** (20): Hono's client that knows your routes' types from `AppType`.
- **HTTP method** (1): the verb of a request: GET, POST, PATCH, DELETE and others.
- **index** (9, 12): a sorted lookup structure that makes queries fast and can enforce uniqueness.
- **in-memory database** (21): SQLite opened as `":memory:"`, gone when the program ends.
- **JSON** (0): the text format for data that APIs send and receive.
- **JWT** (15): a signed token that says who you are and until when.
- **linkedom** (18): a small library that builds a `document` from HTML on the server.
- **middleware** (5): code that runs before and after handlers, such as checking a token.
- **migration** (11): a numbered SQL file that changes the database from one version to the next.
- **mock / spy** (21): a stand-in for a real function during a test.
- **normalize** (12): turn different spellings of the same thing into one, such as `HTTPS://Example.com:443/` into `https://example.com/`.
- **ORM** (10): Object-Relational Mapper, a library that maps tables to code.
- **pragma** (10): a SQLite setting, such as `foreign_keys = ON`.
- **primary key** (9): the column that uniquely names each row, here a UUIDv7 `id`.
- **rate limit** (16): a cap on how many requests a client can make in a time window.
- **reverse proxy** (22): a server like Nginx that receives requests first and passes them on.
- **route** (3): a method plus a path, such as `GET /api/tags`, and its handler.
- **schema** (6, 9): a description of a shape: a Zod schema checks input, a database schema defines tables.
- **SSRF** (17): server-side request forgery, tricking a server into fetching an address it shouldn't.
- **status code** (1): the number in a response that says how it went, such as 200, 404 or 429.
- **stream** (18): data read in chunks as it arrives, instead of all at once.
- **sub-app** (4): a smaller Hono app mounted under a path with `.route()`.
- **token version** (15): a counter on each user; raising it makes every older token invalid.
- **transaction** (13): a group of database changes that all happen or none do.
- **TypeScript** (0): JavaScript with types, which Bun runs directly.
- **unique constraint** (9): a rule that no two rows may share a value, such as one URL per user.
- **UUIDv7** (9): a unique id that starts with a timestamp, so ids sort by creation time.
- **validation** (6): checking that input has the right shape before using it.
- **WAL** (10, 22): write-ahead logging, a SQLite mode that lets reads and writes happen at the same time.
