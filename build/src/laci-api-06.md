# Part 6: Testing and running it

## Chapter 21: Testing with bun test

laci-api has 202 tests on main, and they run with no server, no database file and no internet. This chapter shows how. The test files are in `tests/`: one per area (`auth`, `bookmarks`, `tags`, `import`, `scraping`, `app`) plus `helpers.ts`, which every file shares. Commit 7999ea6 split the tests into these files and added the helpers, and every later feature came with its own tests.

### The shape of a test

The smallest file, `tests/tags.test.ts`, shows the whole pattern:

```ts
import { describe, expect, test } from "bun:test";
import { testApp, signIn, post, quiet } from "./helpers";

describe("tags", () => {
  test("GET /api/tags: counts, sorted by name, only your own", async () => {
    const app = testApp();
    const a = await signIn(app);
    const b = await signIn(app);
    await post(app, a, { url: "https://1.com", title: "1", tags: ["b", "a"] });
    await post(app, a, { url: "https://2.com", title: "2", tags: ["a"] });
    await post(app, b, { url: "https://3.com", title: "3", tags: ["z", "a"] });
    const res = await app.request("/api/tags", { headers: a });
    const { tags } = (await res.json()) as {
      tags: { name: string; count: number }[];
    };
    expect(tags.map(({ name, count }) => ({ name, count }))).toEqual([
      { name: "a", count: 2 },
      { name: "b", count: 1 },
    ]);
  });
```

`bun:test` is built into Bun, so there's nothing to install. `describe` groups tests, `test` is one test, and `expect(...).toEqual(...)` checks a result. If you've used Jest or Vitest, this will look familiar; Bun's test runner uses the same names.

Read the test name: "counts, sorted by name, only your own". The test proves three things at once: user `a` sees counts, sorted, and never sees user `b`'s tag `z`. A good test name says what should be true.

### No server needed: app.request

`app.request("/api/tags", { headers: a })` sends a request straight into the Hono app, as if it came over the network, and returns a normal `Response`. No port, no `Bun.serve`. This works because `createApp` (Chapter 4) returns the app without starting it; only `src/index.ts` starts a server.

### A fresh database for every test

```ts
export const testAppWithDb = (
  net: NetDeps = fakeNet(),
  scrapeTimeoutMs?: number,
  trustedProxy?: TrustedProxy,
) => {
  const db = createDb(":memory:");
  migrate(db, { migrationsFolder: "./drizzle" });
  const app = createApp({
    db,
    jwtSecret: SECRET,
    net,
    scrapeTimeoutMs,
    trustedProxy,
  });
  return { app, db };
};
```

`":memory:"` is a special SQLite name: the database lives in memory and disappears when the test ends. Each test calls `testApp()` and gets its own empty database, with the real migrations applied (Chapter 11). Tests can't leak data into each other, so there's no need for `beforeEach` cleanup hooks. That's the payoff of passing `db` into `createApp` instead of importing a global one.

### A fake internet

The metadata and SSRF code (Chapters 17 and 18) would normally reach real websites. The tests pass fakes through `NetDeps`:

```ts
// A fake DNS: names not in the table resolve to a public address.
export function fakeLookup(
  table: Record<string, string[]> = {},
): NetDeps["lookup"] {
```

```ts
// A fake fetch that answers by exact URL. Anything else is a test bug, so it throws.
// A Response body can be read once: use a function to answer the same URL twice.
// `calls` records every URL that was requested, in order.
export function fakeFetch(routes: Record<string, FakeAnswer> = {}) {
```

A test lists the pages it expects, with small helpers like `html("<title>New</title>")` and `redirect("https://new.com/page")`, and then checks `fetch.calls` to see exactly which URLs the code asked for. Because unknown URLs throw, a test can't quietly hit the real internet.

### Helpers that read like sentences

```ts
// Registers a fresh user and returns the Authorization header for them.
export async function signIn(app: App): Promise<Record<string, string>> {
  const email = `user${++userCount}@example.com`;
```

`signIn`, `post` and `send` hide the repeated setup, so each test shows only what it is about. `quiet()` silences `console.error` for tests that expect an error to be logged:

```ts
export const quiet = () => spyOn(console, "error").mockImplementation(() => {});
```

### Mocks: making a rare timing happen on purpose

`spyOn` replaces a function for one test. `tests/auth.test.ts` uses it to recreate a race that would be almost impossible to hit by hand, a "log out everywhere" landing while a password is being checked:

```ts
const verify = Bun.password.verify;
// Like a log out everywhere landing while the password is checked.
spyOn(Bun.password, "verify").mockImplementation(async (password, hash) => {
  db.$client.run("update users set token_version = token_version + 1 where id = ?", [u.id]);
  return verify(password, hash);
});
```

The fake `verify` bumps `token_version` (Chapter 15) and then calls the real one. The test checks that the request answers 401 and changes nothing. In a `finally` block, `mock.restore()` puts the real function back, even if the test fails.

### One test, many inputs: test.each

```ts
test.each([
  ["change password", "POST", "/api/auth/password", { current_password: "password123", new_password: "new-password-456" }],
  ["delete account", "DELETE", "/api/auth/me", { password: "password123" }],
])("a version bump during the password check → %s answers 401 and changes nothing", async (_, method, path, body) => {
```

`test.each` runs the same test for every row, and `%s` in the name is replaced by the row's first value. That's one reason the test count (202) is higher than the number of `test(` lines.

### Try it

1. Install the packages once (`bun install`), then run `bun test`. Then run only one file: `bun test tests/tags.test.ts`. Then only tests whose name matches: `bun test -t "only your own"`.
2. Break something on purpose: in `src/routes/tags.ts`, change `asc(tags.name)` to `desc(tags.name)` (and the import), run `bun test tests/tags.test.ts`, read the failure, then undo the change.
3. Write your own test in `tests/tags.test.ts`: a user with no bookmarks gets `{ tags: [] }`. Use `testApp()`, `signIn()` and `app.request()`.

### Official docs

- [Bun: Test runner](https://bun.com/docs/test)
- [Bun: Writing tests](https://bun.com/docs/test/writing-tests) (`test.each`)
- [Bun: Mocks](https://bun.com/docs/test/mocks) (`spyOn`, `mock.restore`)
- [Bun: Lifecycle hooks](https://bun.com/docs/test/lifecycle) (`beforeEach`, which laci-api doesn't need)
- [Hono: Testing guide](https://hono.dev/docs/guides/testing) (`app.request`)
- [Hono: Testing helper](https://hono.dev/docs/helpers/testing) (`testClient`, a typed alternative to `app.request`)

## Chapter 22: Running it for real

The last step is to run laci-api somewhere other people can use it. This chapter goes through what the repo already does for you, the settings you must choose, and the few things to understand about SQLite once real data is in it.

### Start, dev and migrate

`package.json` has four scripts:

```json
"scripts": {
  "migrate": "bun src/db/migrate.ts",
  "start": "bun run migrate && bun src/index.ts",
  "dev": "bun run migrate && bun --watch src/index.ts",
  "test": "bun test"
}
```

`start` always runs the migrations first, then the server. So deploying a new version is: copy the code, `bun install`, `bun run start`. The migration script (Chapter 11) creates the `data/` folder if needed, applies any new migrations, runs the one-time URL fix, and prints what it did:

```ts
if (path !== ":memory:") {
  mkdirSync(dirname(path), { recursive: true });
}

const db = createDb(path);
migrate(db, { migrationsFolder: "./drizzle" });
const fixed = normalizeStoredUrls(db);
```

`if (import.meta.main)` around it means "only when this file is run directly". The tests import `normalizeStoredUrls` from the same file without running a migration.

`dev` adds `--watch`, which restarts the server whenever you save a file. Use `dev` on your laptop and `start` on a server.

### Settings come from the environment

The README lists every setting:

| Variable | Default |  |
| --- | --- | --- |
| `JWT_SECRET` | (required) | at least 32 characters |
| `DATABASE_URL` | `./data/laci.db` | SQLite file path |
| `PORT` | `3000` |  |
| `TRUSTED_PROXY` | (off) | proxy IPs or CIDR ranges, comma-separated |
| `TRUSTED_PROXY_HEADER` | `X-Forwarded-For` | header that carries the client IP; needs the above |
| `API_URL` | `http://localhost:3000` | used only by the CLI client |

Bun reads a `.env` file in the project folder by itself, so you can put these there instead of typing them each time. `.env` must never be committed: it holds your secret. `src/env.ts` checks them all with Zod at startup (Chapter 6) and stops with a clear list of problems:

```ts
if (!result.success) {
  const problems = result.error.issues.map(
    (i) => `- ${i.path.join(".")}: ${i.message}`,
  );
  console.error(`Invalid environment variables: \n${problems.join("\n")}`);
  process.exit(1);
}
```

Failing at startup is a feature. A server that starts with a missing secret and breaks on the first login is much harder to debug.

### Choosing a JWT secret

`JWT_SECRET` signs every token (Chapter 15). Anyone who knows it can make a token for any user. Generate a long random one, for example with `openssl rand -base64 48`, keep it only in the server's environment or `.env`, and never reuse the example value from a tutorial. Changing it later logs everyone out, because old tokens no longer verify.

### Behind a reverse proxy

On a real server you'll usually put Nginx, Caddy or Cloudflare in front, to handle HTTPS. Then every request reaches laci-api from the proxy's address, and the per-IP login limit (Chapter 16) would treat all users as one client. The README's advice:

> set `TRUSTED_PROXY` to the proxy's addresses, for example `TRUSTED_PROXY=127.0.0.1,::1` when Nginx runs on the same machine.

For Cloudflare, list its IP ranges and set `TRUSTED_PROXY_HEADER=CF-Connecting-IP`. Leave `TRUSTED_PROXY` unset when clients connect directly; otherwise anyone could send a fake header.

### One process

The rate limiters (Chapter 16) keep their counts in memory. That's simple and fast, with two results you should know: restarting the server resets the counts, and if you started two copies of laci-api, each would count separately. Run one process. With SQLite on one machine, that is the natural setup anyway.

### SQLite in production

SQLite is a file, not a separate server. The SQLite team's own page on when to use it says it works well as the database for most low to medium traffic websites, and lists when a client/server database is the better fit (for example, many machines writing to the same data over a network).

Remember the pragmas from Chapter 8:

```ts
client.run("PRAGMA foreign_keys = ON");
client.run("PRAGMA journal_mode = WAL");
client.run("PRAGMA busy_timeout = 5000");
```

With **WAL** (write-ahead logging), new changes first go into a second file, `laci.db-wal`, next to `laci.db`, and SQLite also keeps a small `laci.db-shm` file. Two practical results:

- **Keep the three files together.** Don't delete the `-wal` file; it can hold changes not yet moved into `laci.db`.
- **Back up with SQLite, not with a plain file copy while the server runs.** A copy of `laci.db` alone can miss what's in the `-wal` file. The `sqlite3` command-line tool can make a consistent copy: `sqlite3 data/laci.db ".backup backup.db"`.

The `data/` folder is in `.gitignore`, so your database never ends up on GitHub.

### A checklist before you share the URL

1. `bun install`, then `bun test` passes.
2. A long random `JWT_SECRET` is set, and `.env` is not committed.
3. HTTPS is handled by the proxy, and `TRUSTED_PROXY` matches it.
4. `bun run start` prints "Migrations applied to ..." and "Listening on ...".
5. `GET /api/health` answers `{ "ok": true }`.
6. You have a backup plan for `data/laci.db`.

### Try it

1. Start the server with a short secret: `JWT_SECRET=short bun run start`. Read the error, then start it with a 32-character secret.
2. Run `bun run dev`, save a bookmark, then look in `data/` with `ls -l data/`. Which files are there?
3. Make a backup with `sqlite3 data/laci.db ".backup backup.db"` (install the `sqlite3` tool first if you don't have it), then open it with `sqlite3 backup.db "select count(*) from bookmarks"`.

### Official docs

- [Bun: Environment variables](https://bun.com/docs/runtime/environment-variables) (`.env` loading)
- [SQLite: Write-Ahead Logging](https://www.sqlite.org/wal.html)
- [SQLite: Appropriate uses for SQLite](https://www.sqlite.org/whentouse.html)
