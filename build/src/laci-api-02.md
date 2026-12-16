# Part 2: Hono, the web layer

## Chapter 3: Your first Hono server

A web server is a function that takes a request and returns a response. Bun listens on a port and calls that function for every request; Hono helps you write the function by matching paths to small handlers.

### The first commit

laci-api started as eight lines. Check them out with `git show 7cfc8b6:src/index.ts`:

```ts
import { Hono } from "hono";

const app = new Hono()

app.get('/health', (c) => c.json({ ok: true }))

Bun.serve({ port: 3000, fetch: app.fetch })
console.log('Listening on http://localhost:3000')
```

- `new Hono()` makes an app.
- `app.get('/health', handler)` says: when a `GET` request comes for `/health`, run this handler.
- The handler gets `c`, the **Context**. It holds the request and has helpers to build the response. `c.json({ ok: true })` makes a response with a JSON body and status 200.
- `Bun.serve` opens port 3000 and hands every request to `app.fetch`. That is the whole link between Bun and Hono: Hono's app is just a `fetch` function that takes a `Request` and returns a `Response`.

### The same route today

The health route now lives in `src/app.ts` and does real work:

```ts
.get("/api/health", (c) => {
  // select 1 alone never reads the file; this throws if the DB or its tables are broken
  deps.db.$client.query("select 1 from users limit 1").get();
  return c.json({ ok: true }, 200);
})
```

Two things changed. The route asks the database a tiny question, so `/api/health` fails when the database is broken, which is what a health check is for. And the status is written out: `c.json(body, 200)`. Writing the status helps the typed client in Chapter 20 know exactly what each route can answer.

The call to `Bun.serve` changed too:

```ts
const server = Bun.serve({
  port: env.PORT,
  fetch: (req, server) => app.fetch(req, { server }),
});
```

Bun passes its `server` object as a second argument. laci-api hands it to Hono as the app's environment, so the rate limiter can later ask `server.requestIP(req)` for the caller's address (Chapter 16).

### A route with a database query

`src/routes/tags.ts` is the shortest real route file. It answers `GET /api/tags` with each tag and how many bookmarks use it:

```ts
export const tagRoutes = (deps: AppDeps) =>
  new Hono<AppEnv>().get("/", requireAuth(deps), async (c) => {
    const rows = await deps.db
      .select({
        id: tags.id,
        name: tags.name,
        count: count(bookmarkTags.bookmarkId),
      })
      .from(tags)
      .leftJoin(bookmarkTags, eq(bookmarkTags.tagId, tags.id))
      .where(eq(tags.userId, c.get("userId")))
      .groupBy(tags.id)
      .orderBy(asc(tags.name));
    return c.json({ tags: rows }, 200);
  });
```

For now, notice the shape: a path, then `requireAuth(deps)` (a middleware that checks the login, Chapter 5 and 15), then the handler. The query in the middle is Chapter 12's job.

### Other ways to answer

The Context has a helper for each kind of response. laci-api uses these:

| Helper | Used for | Example in the repo |
| --- | --- | --- |
| `c.json(body, status)` | Almost every route | `return c.json({ bookmark }, 201)` |
| `c.body(null, 204)` | Success with nothing to send | `POST /api/auth/logout-all` |
| `c.header(name, value)` | Adding a response header | `X-Request-Id` in Chapter 5 |

### Try it

1. Make an empty folder, run `bun init -y` and `bun add hono` in it, and paste the eight-line first commit into `index.ts`. Run `bun index.ts` and open `http://localhost:3000/health`.
2. Add a second route, `app.get('/hello/:name', (c) => c.json({ hi: c.req.param('name') }))`, and call `/hello/gin`.
3. Call `/nope`. Hono answers 404 by itself. Chapter 7 shows how laci-api changes that answer.

### Official docs

- [Hono: Getting started with Bun](https://hono.dev/docs/getting-started/bun)
- [Hono: App](https://hono.dev/docs/api/hono)
- [Hono: Routing](https://hono.dev/docs/api/routing)
- [Hono: Context](https://hono.dev/docs/api/context)
- [Bun: HTTP server](https://bun.com/docs/runtime/http/server)

## Chapter 4: Structuring an app: sub-apps and dependencies

One file with every route gets hard to read fast. laci-api splits the app into a few small Hono apps, one per group of routes, and joins them in one place. It also builds the app with a function instead of a global variable, so tests can build their own copy.

### A factory instead of a global

In commit 1514317 the app moved out of `src/index.ts` into a function in `src/app.ts`:

```ts
export function createApp(deps: AppDeps) {
  const app = new Hono<AppEnv>()
    .use(requestId)
    .get("/health", (c) => c.json({ ok: true, requestId: c.get("requestId") }));
  return app;
}
```

`deps` (short for dependencies) is everything the app needs from outside: the database, the secret for signing tokens, and later the network. The app never creates these itself. It receives them.

Why bother? Look at who calls `createApp` today. The real server in `src/index.ts`:

```ts
const app = createApp({
  db,
  jwtSecret: env.JWT_SECRET,
  net: { fetch, lookup: (hostname) => lookup(hostname, { all: true }) },
  trustedProxy: env.TRUSTED_PROXY && {
    proxies: env.TRUSTED_PROXY,
    header: env.TRUSTED_PROXY_HEADER,
  },
});
```

And the tests in `tests/helpers.ts`:

```ts
const db = createDb(":memory:");
migrate(db, { migrationsFolder: "./drizzle" });
const app = createApp({
  db,
  jwtSecret: SECRET,
  net,
  scrapeTimeoutMs,
  trustedProxy,
});
```

Same app, different parts: the tests pass a database that lives only in memory and a fake network (Chapter 21). Nothing in the app had to change to allow that.

### Describing the parts with types

`src/types.ts` names the two shapes the app works with:

```ts
export type AppEnv = {
  Bindings: { server?: Bun.Server<undefined> };
  Variables: {
    requestId: string;
    userId: string;
    // The token's version, checked equal to users.token_version by requireAuth.
    tokenVersion: number;
  } & JwtVariables;
};

export type AppDeps = {
  db: Db;
  jwtSecret: string;
  net: NetDeps;
  scrapeTimeoutMs?: number;
  // Set from TRUSTED_PROXY; unset means rate limits key on the socket IP.
  trustedProxy?: TrustedProxy;
};
```

- `AppDeps` is what `createApp` takes.
- `AppEnv` is Hono's own type parameter. `Bindings` is what the server passes in (here Bun's `server`, from Chapter 3). `Variables` is what middleware stores for later handlers, read with `c.get("userId")`. Writing `new Hono<AppEnv>()` lets TypeScript check every `c.get` and `c.set`.

In 1514317 these types were much smaller (just `db`, `jwtSecret`, `requestId` and `userId`). They grew one field at a time, as features needed them.

### Sub-apps joined with route()

Each file in `src/routes` exports a function that takes its dependencies and returns a Hono app:

```ts
export function authRoutes(deps: {
  db: Db;
  jwtSecret: string;
  passwordLimit: RateLimiter;
}) { ... }

export const bookmarkRoutes = (
  deps: AppDeps & { scrapeLimit: RateLimiter; importLimit: RateLimiter },
) => { ... }

export const tagRoutes = (deps: AppDeps) => ...
```

`createApp` mounts each one under a path prefix:

```ts
.route("/api/auth", authRoutes({ ...deps, passwordLimit }))
.route("/api/bookmarks", bookmarkRoutes({ ...deps, scrapeLimit, importLimit }))
.route("/api/tags", tagRoutes(deps));
```

So the route written as `.get("/", ...)` inside `tagRoutes` answers `GET /api/tags`. Each sub-app also gets exactly the extra parts it needs: only the auth routes get `passwordLimit`, only the bookmark routes get the scrape and import limiters.

### Why everything is chained

Notice that laci-api writes `new Hono().use(...).get(...).route(...)` as one long chain, instead of `app.get(...)` on separate lines like the first commit. Each call returns a new type that remembers the routes so far. At the end, `src/app.ts` exports that type:

```ts
export type AppType = ReturnType<typeof createApp>;
```

Chapter 20 uses `AppType` to build a client that knows every route, its input and its output. If the routes were added on separate lines, the type would forget them. Hono's best practices guide explains this in detail.

### Route order matters

Hono tries routes in the order you add them. In `src/routes/bookmarks.ts`:

```ts
// Every bookmark, archived ones too. Before /:id, which would match "export".
.get("/export", validate("query", ExportQuery), async (c) => { ... })
...
.get("/:id", validate("param", IdParam), async (c) => { ... })
```

`/:id` matches any single path part, including the word `export`. If `/:id` came first, `GET /api/bookmarks/export` would look for a bookmark whose id is "export" and answer 404. The comment in the code says exactly that.

### Try it

1. Open `src/app.ts` and find the three `.route(...)` calls. For each one, write down the full path of one route inside it (for example `POST /api/auth/login`).
2. In your own scratch project from Chapter 3, make a `users` sub-app with `GET /` and `GET /:id`, and mount it with `app.route("/users", users)`. Then add `GET /me` after `/:id` and call it. Move it above `/:id` and call it again.
3. Run `git show 1514317:src/types.ts` and compare it with today's `src/types.ts`. Which fields were added, and which chapter of this handbook explains each one?

### Official docs

- [Hono: Best practices](https://hono.dev/docs/guides/best-practices) (building larger apps with `route()`)
- [Hono: Routing](https://hono.dev/docs/api/routing) (path parameters, grouping, routing priority)
- [Hono: HonoRequest](https://hono.dev/docs/api/request) (`c.req.param`, `c.req.query`, `c.req.path`)

## Chapter 5: Middleware

Some work has to happen on many routes: give every request an id, refuse bodies that are too big, check the login. Writing that inside every handler would repeat the same lines dozens of times. Middleware is a function that runs before (and after) the handler, so you write the shared work once.

### The onion model

A middleware gets the Context `c` and a function `next`. Calling `await next()` runs everything after it: the next middleware, and in the end the handler. Code before `next()` runs on the way in; code after it runs on the way out, once the response exists. Hono's docs draw this as an onion: each middleware is a layer around the handler.

If a middleware never calls `next()` (or throws), the layers inside it never run. That is how a login check stops a request without a valid token.

### Your first middleware: a request id

`src/middleware/requestId.ts` is the whole file:

```ts
import { defineMiddleware } from "hono/handler";
import type { AppEnv } from "../types";

export const requestId = defineMiddleware<AppEnv>(async (c, next) => {
  const id = crypto.randomUUID();
  c.set("requestId", id);
  c.header("X-Request-Id", id);
  await next();
});
```

- `crypto.randomUUID()` makes a random id, built into Bun like in browsers.
- `c.set("requestId", id)` stores it on the Context. Any later code reads it with `c.get("requestId")`. That is how the error handler in Chapter 7 puts the same id in the log line and in the error body, so a user can quote it and you can find the log.
- `c.header("X-Request-Id", id)` adds it to the response headers.
- `defineMiddleware<AppEnv>` wraps the function so TypeScript knows the shape of `c`, including that `requestId` is a string. Without `<AppEnv>`, `c.set("requestId", ...)` would be a type error.

Hono ships its own Request ID middleware. laci-api wrote a nine-line one instead, which is also a good first example to read.

### Using middleware in the app

`src/app.ts` adds middleware with `.use()`, in order:

```ts
const app = new Hono<AppEnv>()
  .use(requestId) // first, so even a 413 has a request id
  .use((c, next) =>
    c.req.path === IMPORT_PATH ? importBody(c, next) : smallBody(c, next),
  )
  .use("/api/auth/register", rateLimitByIp(authLimit, deps.trustedProxy))
  .use("/api/auth/login", rateLimitByIp(authLimit, deps.trustedProxy))
  .get("/api/health", ...)
```

Three things to see:

- **Order is the point.** `requestId` is first, as its comment says, so even a request refused for being too large (status 413) still gets an id.
- **A path limits where it runs.** `.use("/api/auth/login", ...)` runs only for that path. This per-IP rate limiter (Chapter 16) guards just login and register; the other limiters count per user and are called inside their routes.
- **Middleware can choose other middleware.** The body limit is two instances of Hono's built-in `bodyLimit`:

```ts
// Bookmark files are big; every other body stays small.
const smallBody = bodyLimit({ maxSize: 64 * 1024 });
const importBody = bodyLimit({ maxSize: IMPORT_MAX_BYTES });
```

The inline middleware looks at `c.req.path` and hands the request to one or the other: 5 MB for the import route (Chapter 19), 64 KB for everything else.

### A guard for a whole sub-app

In `src/routes/bookmarks.ts`, one line protects every bookmark route:

```ts
return new Hono<AppEnv>()
  .use(requireAuth(deps)) // every route below needs a token

  .get("/", validate("query", ListQuery), async (c) => {
```

In `src/routes/tags.ts` the same middleware is passed to a single route instead: `.get("/", requireAuth(deps), async (c) => ...)`. Both work: middleware can be placed before one handler, or with `.use()` before many.

`requireAuth(deps)` is a function that returns a middleware. It needs the database and the secret, so it takes `deps`, the same idea as `createApp(deps)` in Chapter 4. When the token is good it runs `c.set("userId", sub)`, and every handler after it reads `c.get("userId")`. Chapter 15 reads it line by line.

### Try it

1. In your scratch project, write a middleware that records `Date.now()` before `await next()` and, after it, sets a header `X-Took-Ms` with the difference. Call a route and look at the header with `curl -i`.
2. Add a middleware that returns `c.json({ error: "closed" }, 503)` without calling `next()`. Watch the route handler stop running.
3. In laci-api, run the server and call `curl -i http://localhost:3000/api/health`. Find `X-Request-Id`. Call it twice and check the id changes.

### Official docs

- [Hono: Middleware concept](https://hono.dev/docs/concepts/middleware) (the onion picture)
- [Hono: Middleware guide](https://hono.dev/docs/guides/middleware) (writing your own, order of execution)
- [Hono: Handler helper](https://hono.dev/docs/helpers/handler) (`defineMiddleware`)
- [Hono: Body Limit](https://hono.dev/docs/middleware/builtin/body-limit)
- [Hono: Request ID](https://hono.dev/docs/middleware/builtin/request-id) (Hono's built-in version)

## Chapter 6: Checking input with Zod

Anything a client sends can be wrong: a missing field, a number sent as text, a URL that starts with `javascript:`, a title one megabyte long. A server must check every input before using it. Zod lets you describe what valid input looks like, as a **schema**, and then checks data against it. If the data fits, you get it back with the right TypeScript type. If not, you get a list of problems.

### A first schema

The register route in `src/routes/auth.ts` starts with:

```ts
const RegisterBody = z.object({
  email: z.email().max(254),
  password: z.string().min(8).max(128),
});
```

Read it out loud: an object with an `email` that is a valid email address of at most 254 characters, and a `password` that is a string of 8 to 128 characters. Every rule is a method call chained onto the one before.

The login schema only checks length: `email: z.string().max(254)`, where register uses `z.email()`. A login with a badly formed email is not refused with a validation error; it simply finds no user and gets the same 401 "Invalid email or password" as any wrong login (Chapter 14).

### Turning schemas into middleware

`src/middleware/validator.ts` wraps Hono's Zod validator:

```ts
export const validate = <
  Target extends keyof ValidationTargets,
  Schema extends z.ZodType,
>(
  target: Target,
  schema: Schema,
) => {
  return zValidator(target, schema, (result) => {
    if (!result.success) {
      throw new AppError(
        "validation_failed",
        result.error.issues[0]?.message ?? "Invalid request",
      );
    }
  });
};
```

- `target` says where to look: `"json"` for the body, `"query"` for `?a=b` in the URL, `"param"` for path parts like `:id`.
- `zValidator` (from `@hono/zod-validator`, added in commit 1812770) runs the schema and calls the function with the result.
- On failure, the wrapper throws an `AppError` with the first problem's message. Chapter 7 turns that into a 400 response with the same shape as every other error.

A route uses it as middleware, then reads the checked data with `c.req.valid(...)`:

```ts
.post("/", validate("json", CreateBookmark), async (c) => {
  const body = c.req.valid("json");
```

`body` is typed from the schema. TypeScript knows `body.url` is a string and `body.tags` is `string[] | undefined`, with no type written by hand. A route can stack several: `PATCH /:id` uses `validate("param", IdParam)` and `validate("json", PatchBookmark)`.

### Cleaning while checking: transform and pipe

Zod can also change data. `src/routes/bookmarks.ts`:

```ts
const CreateBookmark = z.object({
  url: z
    .url({ protocol: /^https?$/ })
    .transform(normalizeUrl)
    .pipe(z.string().max(2048)), // after href: percent-encoding can make the URL longer
  title: z.string().trim().min(1).max(300).optional(),
  tags: TagList.optional(),
});
```

Step by step for `url`:

1. `z.url({ protocol: /^https?$/ })` accepts only `http` and `https` URLs, so `javascript:` and `file:` links are refused.
2. `.transform(normalizeUrl)` passes the value through a plain function from `src/services/normalize.ts`, which drops the `#fragment`, so the same page is not saved twice:

```ts
export function normalizeUrl(raw: string): string {
  const url = new URL(raw);
  url.hash = "";
  return url.href;
}
```

3. `.pipe(z.string().max(2048))` checks the result again. The comment explains why the length is checked after the change, not before.

`title` uses `.trim()` (Zod removes spaces at both ends before checking `.min(1)`) and `.optional()` (it may be left out).

Tags get the same treatment, then the list is cleaned:

```ts
const TagList = z
  .array(z.string().transform(normalizeTag).pipe(z.string().min(1).max(32)))
  .max(10)
  .transform((names) => [...new Set(names)]); // " News " and "news" are one tag
```

### Query strings: coerce and default

Everything in a URL query string is text. The list route's schema:

```ts
const ListQuery = z.object({
  q: z.string().min(1).max(200).optional(),
  tag: z.string().transform(normalizeTag).optional(),
  archived: z.enum(["true", "false"]).default("false"),
  limit: z.coerce.number().int().min(1).max(50).default(20),
  cursor: z.string().optional(),
});
```

- `z.coerce.number()` turns `"25"` into `25` before checking it is a whole number from 1 to 50.
- `.default(20)` fills in 20 when `limit` is missing.
- `z.enum(["true", "false"])` accepts exactly those two strings.

### Rules across fields: refine

A PATCH with no fields at all is a mistake. `refine` checks the whole object:

```ts
const PatchBookmark = z
  .object({
    title: z.string().trim().min(1).max(300).optional(),
    is_archived: z.boolean().optional(),
    tags: TagList.optional(),
  })
  .refine(
    (b) =>
      b.title !== undefined ||
      b.is_archived !== undefined ||
      b.tags !== undefined,
    { message: "Send at least one field" },
  );
```

### Settings checked the same way

Settings from `.env` are input too. `src/env.ts` (first added in commit fb9fa92) checks them with a schema and `safeParse`, which returns `{ success, data, error }` instead of throwing:

```ts
const EnvSchema = z.object({
  JWT_SECRET: z
    .string()
    .min(32, "JWT_SECRET must be at least 32 characters long"),
  DATABASE_URL: z.string().min(1).default(DEFAULT_DB_PATH),
  PORT: z.coerce.number().int().min(1).max(65535).default(3000),
  ...
});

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

The second argument of `.min(32, "...")` is a custom error message. The server refuses to start with a short secret, which is much better than starting with a weak one. `export type AppConfig = z.infer<typeof EnvSchema>` gets the settings' type from the schema, so the two never disagree.

### Try it

1. With the server running and a token from Chapter 15's login (or the client in Chapter 20), send `POST /api/bookmarks` with `{"url": "ftp://example.com"}`. Read the 400 body: which `code` comes back?
2. In a scratch file, run `bun -e` with `import { z } from "zod"` and try `z.coerce.number().int().safeParse("2.5")`. Print the result.
3. Add a rule to your own copy of `RegisterBody` that refuses a password equal to the email, using `.refine`. Write the message you would want a user to see.

### Official docs

- [Hono: Validation](https://hono.dev/docs/guides/validation) (validators, `c.req.valid`, the Zod validator)
- [Zod: Basic usage](https://zod.dev/basics) (`parse`, `safeParse`, inferring types)
- [Zod: Defining schemas](https://zod.dev/api) (strings, URLs, emails, coerce, enums, objects, arrays, transforms, pipes, refinements)
- [Zod: Customizing errors](https://zod.dev/error-customization)

## Chapter 7: Errors that are safe to show

Things go wrong: bad input, a missing bookmark, a broken database. A good API answers every failure in the same shape, with a status code a program can act on, and never sends its internal details (SQL, file paths, stack traces) to the client. laci-api does this in two places: `src/errors.ts` (added in commit 22c47ff) and the two handlers at the end of `createApp`.

### One shape for every error

Every error body in laci-api looks like this:

```ts
export type ErrorBody = { error: string; code: ErrorCode; requestId: string };
```

For example `{"error": "Bookmark not found", "code": "not_found", "requestId": "…"}`. `error` is for people, `code` is for programs (it never changes wording), and `requestId` matches the `X-Request-Id` from Chapter 5 and the server's log line.

### The status table

Each code maps to exactly one HTTP status:

```ts
export const ErrorStatus = {
  validation_failed: 400,
  url_not_allowed: 400,
  unauthorized: 401,
  not_found: 404,
  email_taken: 409,
  bookmark_exists: 409,
  payload_too_large: 413,
  metadata_unavailable: 422,
  rate_limited: 429,
  internal_error: 500,
} as const;

export type ErrorCode = keyof typeof ErrorStatus;
```

`as const` keeps the exact values, so TypeScript knows `not_found` is 404 and not just "a number". `keyof typeof ErrorStatus` turns the keys into a type: `"validation_failed" | "url_not_allowed" | …`. A typo like `"not_fonud"` is then a type error, not a bug in production.

### AppError: throwing with a code

```ts
export class AppError extends Error {
  readonly code: ErrorCode;
  readonly status: (typeof ErrorStatus)[ErrorCode];
  readonly headers: Record<string, string> | undefined;

  constructor(code: ErrorCode, message?: string, options?: AppErrorOptions) {
    super(message, options);
    this.code = code;
    this.status = ErrorStatus[code];
    this.headers = options?.headers;
  }
}
```

A handler anywhere can now stop with one line, for example in `getOwned`:

```ts
if (!row) throw new AppError("not_found", "Bookmark not found");
```

The status comes from the table, so it cannot be wrong. `headers` lets an error carry extra headers: the rate limiter in Chapter 16 sends `Retry-After` this way. `options` can also carry `cause`, the original error, kept for the log.

### Catching everything: onError

At the end of `createApp` in `src/app.ts`:

```ts
app.onError((err, c) => {
  const appError = toAppError(err);
  const requestId = c.get("requestId") ?? "unknown";
  console.error(
    JSON.stringify({
      requestId,
      method: c.req.method,
      path: c.req.path,
      status: appError.status,
      code: appError.code,
      message: safeMessage(appError.cause ?? err),
    }),
  );
  const body: ErrorBody = {
    error: appError.message,
    code: appError.code,
    requestId,
  };
  return c.json(body, appError.status, appError.headers);
});
```

Any error thrown in any middleware or handler ends up here. Two outputs, kept apart on purpose:

- **The log** (`console.error`) gets one line of JSON with the method, path, status and a short message about the real cause. That is for you.
- **The client** gets only `ErrorBody`: the safe message, the code and the request id.

### Turning other errors into codes

Not every error is an `AppError`. Hono throws its own `HTTPException` (for example when the body limit is hit), and SQLite throws when a unique index is broken. `toAppError` maps the ones it knows:

```ts
export function toAppError(err: unknown): AppError {
  if (err instanceof AppError) return err;

  if (err instanceof HTTPException) {
    if (err.status === 401)
      return new AppError("unauthorized", "Unauthorized", { cause: err });
    if (err.status === 413)
      return new AppError("payload_too_large", "Payload too large", {
        cause: err,
      });
    ...
  }

  const sqlite = findSqliteError(err);
  if (sqlite?.code === "SQLITE_CONSTRAINT_UNIQUE") {
    if (sqlite.message.includes("bookmarks.url")) {
      return new AppError("bookmark_exists", "Bookmark already saved", {
        cause: err,
      });
    }
    ...
  }
  ...
  return new AppError("internal_error", "Internal server error", {
    cause: err,
  });
}
```

The last line matters most: anything unknown becomes a plain 500 with "Internal server error". The real error is kept only as `cause`, for the log. Chapter 13 comes back to the unique-index case, which is how two requests saving the same URL at the same moment still get a clean 409.

`safeMessage` decides what goes in the log line. For an SQLite error it logs the code and message; for anything else, the error's name and message:

```ts
export function safeMessage(err: unknown): string {
  const sqlite = findSqliteError(err);
  if (sqlite) return `${sqlite.code}: ${sqlite.message}`;
  if (err instanceof DrizzleQueryError) return "DrizzleQueryError";
  if (err instanceof Error) return `${err.name}: ${err.message}`;
  return "Non-Error value thrown";
}
```

Notice the `DrizzleQueryError` line: Drizzle's own error message contains the full SQL and its parameters, which could include a user's data, so only the name is logged.

### Routes that don't exist: notFound

```ts
app.notFound((c) => {
  const body: ErrorBody = {
    error: "Not found",
    code: "not_found",
    requestId: c.get("requestId") ?? "unknown",
  };
  return c.json(body, 404);
});
```

Without this, Hono answers an unknown path with its own plain-text 404. With it, a typo in a URL gets the same JSON shape as every other error.

### Try it

1. With the server running, call `curl -i http://localhost:3000/api/nope`. Compare the `requestId` in the body with the `X-Request-Id` header.
2. Send a body larger than 64 KB to `POST /api/auth/login` (for example `head -c 70000 /dev/zero | tr '\0' 'a'` piped into `curl --data-binary @- -H 'content-type: application/json'`). Which code and status come back? Look at the server's terminal for the log line.
3. Add a new code `forbidden: 403` to `ErrorStatus` in your copy. Look in your editor for type errors in other files: there are none, because every place reads the status from the table.

### Official docs

- [Hono: Exception](https://hono.dev/docs/api/exception) (`HTTPException`)
- [Hono: App](https://hono.dev/docs/api/hono) (`app.onError`, `app.notFound`)
- [Bun: Error handling](https://bun.com/docs/runtime/http/error-handling) (Bun's own `error` handler on `Bun.serve`, for errors Hono never sees)
- [MDN: HTTP status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status)
