# Part 4: Users and security

## Chapter 14: Accounts and passwords

Every bookmark belongs to a user, so users need a way to sign up and sign in. That means storing passwords, which is where many apps get security wrong. The rule is simple: **never store the password itself**, only a hash of it. The register and login routes in `src/routes/auth.ts` (first added in commit e532aa3) show how.

### What a password hash is

A **hash function** turns any text into a fixed-length string, in a way that can't be reversed. To check a password later, you hash what the user typed and compare. If your database leaks, attackers get hashes, not passwords.

Ordinary hashes (like SHA-256) are built to be fast, which is bad here: an attacker can try billions of guesses per second. Password hashes such as **argon2id** are built to be slow and to use a lot of memory on purpose, and they mix in a random **salt**, so two users with the same password get different hashes. Bun has this built in as `Bun.password`, so no extra package is needed.

### Register

```ts
const RegisterBody = z.object({
  email: z.email().max(254),
  password: z.string().min(8).max(128),
});
```

```ts
.post("/register", validate("json", RegisterBody), async (c) => {
  const body = c.req.valid("json");
  const email = normalizeEmail(body.email);
  const passwordHash = await Bun.password.hash(body.password, {
    algorithm: "argon2id",
  });

  const [user] = await deps.db
    .insert(users)
    .values({ email, passwordHash })
    .returning({
      id: users.id,
      email: users.email,
      tokenVersion: users.tokenVersion,
    });

  if (!user) throw new AppError("internal_error", "Insert returned no row");
  const token = await signToken(user, deps.jwtSecret);
  return c.json({ user: { id: user.id, email: user.email }, token }, 201);
})
```

In order:

1. **Normalize the email.** `normalizeEmail` in `src/services/normalize.ts` is `email.trim().toLowerCase()`, so ` Ana@Example.com  ` and `ana@example.com` are one account.
2. **Hash the password.** `Bun.password.hash` returns a promise because it is slow on purpose. The result is a single string that contains the algorithm, its settings, the salt and the hash, so `verify` later knows how to check it.
3. **Insert the user** and get the new row back with `.returning(...)` (Chapter 13).
4. **Sign a token** (Chapter 15) and answer 201 with the user and the token. The hash is never sent.

What if the email is taken? There is no "check first" here: the unique index on `users.email` (Chapter 9) refuses the insert, and `toAppError` turns `SQLITE_CONSTRAINT_UNIQUE` on `users.email` into a 409 `email_taken` (Chapter 7). One rule, enforced in one place.

The `.max(128)` on the password is not just tidiness: hashing is slow, and a one-megabyte "password" would make the server do a lot of work for one request.

### Login, and the dummy hash

```ts
const DUMMY_HASH = await Bun.password.hash("not-a-real-password", {
  algorithm: "argon2id",
});
```

```ts
.post("/login", validate("json", LoginBody), async (c) => {
  const body = c.req.valid("json");
  const email = normalizeEmail(body.email);

  const user = await deps.db.query.users.findFirst({
    where: eq(users.email, email),
  });

  const ok = await Bun.password.verify(
    body.password,
    user?.passwordHash ?? DUMMY_HASH,
  );

  if (!user || !ok)
    throw new AppError("unauthorized", "Invalid email or password");

  const token = await signToken(user, deps.jwtSecret);
  return c.json({ user: { id: user.id, email: user.email }, token }, 200);
})
```

Look at what happens when no user has that email. The code still runs `Bun.password.verify`, against `DUMMY_HASH`, a hash made once when the server starts (a top-level `await`, which Bun allows in modules). Why waste the time?

Because time leaks information. Checking a password with argon2id is slow on purpose. If an unknown email answered at once and a known email with a wrong password answered only after that slow check, an attacker could measure the difference and learn which emails have accounts. Verifying against a dummy hash makes both cases do the same slow work. And both get exactly the same answer: 401, "Invalid email or password". The message never says which part was wrong.

The same pattern appears in `checkPassword`, used when changing the password or deleting the account (Chapter 15).

### Brute force: one more layer

A slow hash makes each guess expensive for an attacker offline. Online, against the API itself, the rate limiter adds a second layer: 10 register or login attempts per minute per IP address (Chapter 16), and 10 password checks per minute per user for the routes that ask for the current password.

### Try it

1. Register with `curl -X POST localhost:3000/api/auth/register -H 'content-type: application/json' -d '{"email":"Ana@Example.com","password":"correct horse"}'`. Register again with `ana@example.com`. Which status and code come back?
2. Open `sqlite3 data/laci.db "SELECT email, password_hash FROM users"`. What does the start of the hash tell you?
3. Time two failed logins with `time curl ...`: one for an email that exists (wrong password), one for an email that doesn't. Are the times close? Then, in a copy of the code, replace `user?.passwordHash ?? DUMMY_HASH` with an early `throw` when `user` is missing, and time them again.

### Official docs

- [Bun: Hashing](https://bun.com/docs/runtime/hashing) (`Bun.password.hash` and `verify`, argon2id and bcrypt)

## Chapter 15: Logging in with JWT

HTTP forgets you between requests. After login, the client needs something to send with every later request that proves who it is. laci-api gives it a **token**: a signed note that says "this is user X, until time Y". The format is **JWT** (JSON Web Token).

### What is inside a token

`signToken` in `src/routes/auth.ts`:

```ts
async function signToken(
  user: { id: string; tokenVersion: number },
  secret: string,
): Promise<string> {
  const iat = Math.floor(Date.now() / 1000);
  return sign(
    { sub: user.id, ver: user.tokenVersion, iat, exp: iat + TOKEN_TTL_SECONDS },
    secret,
    "HS256",
  );
}
```

The **payload** has four fields:

| Field | Meaning | In laci-api |
| --- | --- | --- |
| `sub` | subject: who the token is about | the user's id |
| `ver` | laci-api's own field | the user's `token_version` when signed |
| `iat` | issued at | now, in seconds |
| `exp` | expires | 7 days later (`TOKEN_TTL_SECONDS = 7 * 24 * 60 * 60`) |

`sign` (from `hono/jwt`) turns the payload into a string of three parts separated by dots: a header, the payload, and a **signature**. HS256 computes the signature from the first two parts and `JWT_SECRET`. Anyone can read a JWT's payload (it is only base64 encoded, not encrypted), so never put secrets in it. But nobody can change it without the secret: changing even one character makes the signature wrong. That is why Chapter 2 insisted on a long, random `JWT_SECRET`.

The client sends the token in a header on every request:

```text
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

### Checking a token: requireAuth

Hono has a JWT middleware that reads the header, checks the signature and the `exp` time, and stores the payload as `c.get("jwtPayload")`. The first version of `requireAuth`, in commit 40a7830, used it and then only checked `sub`. Today `src/middleware/auth.ts` does more:

```ts
export const requireAuth = (deps: { db: Db; jwtSecret: string }) => {
  const verifyJwt = jwt({ secret: deps.jwtSecret, alg: "HS256" });

  return defineMiddleware<AppEnv>((c, next) =>
    verifyJwt(c, async () => {
      const payload: unknown = c.get("jwtPayload");
      if (typeof payload !== "object" || payload === null) {
        throw new AppError("unauthorized", "Unauthorized");
      }
      const sub = "sub" in payload ? payload.sub : undefined;
      const ver = tokenVersion(payload);
      if (typeof sub !== "string" || sub === "" || ver === undefined) {
        throw new AppError("unauthorized", "Unauthorized");
      }

      // A deleted user, or a token older than the user's last version bump,
      // is refused like a bad signature, so callers can't tell which it was.
      const user = deps.db
        .select({ tokenVersion: users.tokenVersion })
        .from(users)
        .where(eq(users.id, sub))
        .get();
      if (!user || user.tokenVersion !== ver) {
        throw new AppError("unauthorized", "Unauthorized");
      }

      c.set("userId", sub);
      c.set("tokenVersion", ver);
      await next();
    }),
  );
};
```

Step by step:

1. `jwt({ secret, alg: "HS256" })` is Hono's middleware. Saying `alg` explicitly matters: the server accepts only the algorithm it signs with. A bad or expired token stops here with Hono's 401 `HTTPException`, which `toAppError` turns into `unauthorized` (Chapter 7).
2. `requireAuth` calls it with its own function as `next`, so its extra checks run only after the signature is good.
3. The payload is typed `unknown`: never trust its shape. `sub` must be a non-empty string, and `ver` must be a whole number of 0 or more.
4. One small query reads the user's current `token_version`. If the user is gone, or the token carries an older version, the answer is the same 401 as a forged token.
5. Only then are `userId` and `tokenVersion` stored for the handlers.

A small helper reads `ver`, with a rule for tokens made before the field existed:

```ts
// Tokens signed before token_version existed have no `ver`: they count as 0.
function tokenVersion(payload: object): number | undefined {
  if (!("ver" in payload)) return 0;
  const ver = payload.ver;
  return typeof ver === "number" && Number.isSafeInteger(ver) && ver >= 0
    ? ver
    : undefined;
}
```

Since the migration gave every existing user `token_version` 0 (Chapter 11), old tokens kept working the day this shipped.

### Logging out everywhere

A JWT is checked by its signature, so the server keeps no list of tokens. Then how do you cancel one? That is what `token_version` (commit 7ef93c5) is for. Every token carries the version it was signed with; bumping the number in the database makes every older token fail step 4 above:

```ts
.post("/logout-all", requireAuth(deps), (c) => {
  const bumped = deps.db
    .update(users)
    .set({ tokenVersion: sql`${users.tokenVersion} + 1` })
    .where(sameVersion(c.get("userId"), c.get("tokenVersion")))
    .returning({ id: users.id })
    .get();
  if (!bumped) throw new AppError("unauthorized", "Unauthorized");
  return c.body(null, 204);
})
```

- The `sql` template around `${users.tokenVersion} + 1` adds one inside SQLite, in the same statement, so two requests can't both read 3 and both write 4.
- `sameVersion` adds a condition: only update if the version is still the one this request's token carried.

```ts
// Writes are guarded on the version the request's token carried, so a
// request racing a version bump fails instead of landing.
const sameVersion = (userId: string, version: number) =>
  and(eq(users.id, userId), eq(users.tokenVersion, version));
```

### Changing the password, deleting the account

Both arrived in commit ca3386c, and both ask for the current password first, through `checkPassword` (the dummy-hash pattern from Chapter 14, plus the per-user `passwordLimit`).

`POST /api/auth/password` saves the new hash **and** bumps the version in one update, then signs a fresh token with the new version. Your other devices are logged out; this one gets the new token in the answer:

```ts
const user = deps.db.transaction((tx) =>
  tx
    .update(users)
    .set({ passwordHash, tokenVersion: sql`${users.tokenVersion} + 1` })
    .where(sameVersion(userId, c.get("tokenVersion")))
    .returning({ id: users.id, tokenVersion: users.tokenVersion })
    .get(),
);
if (!user) throw new AppError("unauthorized", "Unauthorized");

const token = await signToken(user, deps.jwtSecret);
return c.json({ token }, 200);
```

Notice the order again: the slow `Bun.password.hash` runs before the transaction, and `signToken` (which is `async`) after it. Nothing inside awaits (Chapter 13).

`DELETE /api/auth/me` is one delete:

```ts
// Foreign keys cascade to bookmarks, tags and their links.
const deleted = deps.db
  .delete(users)
  .where(sameVersion(userId, c.get("tokenVersion")))
  .returning({ id: users.id })
  .get();
```

The `ON DELETE CASCADE` from Chapter 9 removes everything else.

### Try it

1. Log in and copy the token. Paste its middle part into `bun -e 'console.log(JSON.parse(Buffer.from(process.argv[1], "base64url").toString()))' <middle-part>`. Find `sub`, `ver`, `iat` and `exp`.
2. Call `GET /api/auth/me` with the token. Then call `POST /api/auth/logout-all` and call `/me` again with the same token.
3. Change one letter in the token's middle part and call `/me`. Which code comes back, and is it any different from the logged-out case?

### Official docs

- [Hono: JWT middleware](https://hono.dev/docs/middleware/builtin/jwt) (`jwt()`, `jwtPayload`, the `alg` option)
- [Hono: JWT helper](https://hono.dev/docs/helpers/jwt) (`sign`, `verify`, `decode`)

## Chapter 16: Rate limits

A login form that answers as fast as it can lets someone try thousands of passwords a minute. A route that fetches web pages lets one user make your server fetch thousands of pages. A **rate limit** caps how often one client can do something. When the cap is hit, the API answers **429 Too Many Requests** and says when to try again.

### A fixed-window counter

`src/middleware/rateLimit.ts` (first in commit 40a7830) starts with the counter:

```ts
export function createRateLimiter(limit: number, windowMs: number) {
  const windows = new Map<string, { start: number; count: number }>();

  return {
    hit(key: string): void {
      const now = Date.now();
      const w = windows.get(key);
      if (!w || now - w.start >= windowMs) {
        windows.set(key, { start: now, count: 1 });
        if (windows.size > 10_000) {
          for (const [k, v] of windows) {
            if (now - v.start >= windowMs) windows.delete(k);
          }
        }
        return;
      }
      w.count++;
      if (w.count > limit) {
        const retryAfter = Math.ceil((w.start + windowMs - now) / 1000);
        throw new AppError("rate_limited", "Too many requests", {
          headers: { "Retry-After": String(retryAfter) },
        });
      }
    },
  };
}
```

- Each **key** (an IP address or a user id) gets a window: when it started and how many hits it has had.
- The first hit, or the first hit after the window is over, starts a new window with a count of 1.
- Any other hit adds 1. Past the limit, it throws a 429 with a `Retry-After` header: the seconds until the window ends. (This is where `AppError`'s `headers` from Chapter 7 is used.)
- When the map grows past 10,000 keys, old windows are swept out, so memory can't grow forever.

The counts live in the server's memory, in a plain `Map`. That is simple and fast, but it has two limits worth knowing: the counts reset when the server restarts, and if you ever ran two copies of the server, each would count on its own.

### Four limiters

`createApp` makes them, one per kind of work:

```ts
// Created per app, so every test app starts with empty counters.
const authLimit = createRateLimiter(10, 60_000); // per IP, login + register
const scrapeLimit = createRateLimiter(30, 60_000); // per user, page fetches
const importLimit = createRateLimiter(5, 60_000); // per user, file imports
const passwordLimit = createRateLimiter(10, 60_000); // per user, password checks
```

A logged-in user is keyed by user id: you saw `scrapeLimit.hit(userId)` in Chapter 13 and `deps.passwordLimit.hit(userId)` in Chapter 15. Login and register happen before anyone is logged in, so they are keyed by IP address, through a middleware:

```ts
export const rateLimitByIp = (limiter: RateLimiter, trust?: TrustedProxy) =>
  defineMiddleware<AppEnv>(async (c, next) => {
    limiter.hit(ipKey(c, trust));
    await next();
  });
```

### Finding the client's IP

```ts
export function ipKey(c: Context<AppEnv>, trust?: TrustedProxy): string {
  const socketIp = c.env?.server?.requestIP(c.req.raw)?.address;
  const ip = clientIp(
    socketIp,
    trust ? c.req.header(trust.header) : undefined,
    trust,
  );
  return ip ? clientKey(ip) : "unknown";
}
```

`c.env.server` is the Bun server that Chapter 3 passed in with `app.fetch(req, { server })`. `server.requestIP(request)` gives the address of the computer on the other end of the connection.

### One IPv6 network counts as one client

An IPv4 user usually has one address. An IPv6 user is often given a whole block of addresses (a /64, which holds 2^64 of them) and can switch between them freely. Counting each address alone would let that user dodge the limit. `clientKey` counts the first four groups (the /64) as one key:

```ts
export function clientKey(ip: string): string {
  if (!ip.includes(":")) return ip;
  const mapped = /^::ffff:(\d+\.\d+\.\d+\.\d+)$/i.exec(ip);
  if (mapped?.[1]) return mapped[1];
  ...
  return `${groups.slice(0, 4).join(":")}::/64`;
}
```

The `::ffff:` line handles IPv4 addresses written in IPv6 form, so `::ffff:1.2.3.4` and `1.2.3.4` are the same client. The lines in between expand `::` shorthand so every address is compared in its full form.

### Behind a proxy

In production, the server often sits behind Nginx or Cloudflare (Chapter 22). Then every connection comes from the proxy, and every user would share one counter. Proxies pass the real address in a header such as `X-Forwarded-For`. But anyone can send that header, so reading it blindly would let an attacker pick any IP they like.

laci-api's answer, from commit c3e9510, is the `TRUSTED_PROXY` setting: a list of proxy addresses or ranges. It is off by default, as the code comment says:

```ts
// Proxies whose forwarded header we believe. Off by default, so a server that
// faces the internet directly can't be fooled by a forged X-Forwarded-For.
export type TrustedProxy = { proxies: BlockList; header: string };
```

`parseTrustedProxies` turns the setting into a Node.js `BlockList` (a fast "is this IP in these ranges?" checker, which Bun supports), and `src/env.ts` checks it when the server starts (Chapter 6). `clientIp` then reads the header only when the connection really comes from a trusted proxy:

```ts
// The client's IP as the trusted proxies saw it. The header is only read when
// the connection comes from a trusted proxy. Each proxy appends to the right,
// so walk from the right and stop at the first address that isn't a trusted
// proxy: everything left of it was written by the client and can be forged.
export function clientIp(
  socketIp: string | undefined,
  forwarded: string | undefined,
  trust: TrustedProxy | undefined,
): string | undefined {
  if (!socketIp || !trust || !forwarded || !isTrusted(socketIp, trust.proxies)) {
    return socketIp;
  }
  let ip = socketIp;
  const hops = forwarded.split(",");
  for (let i = hops.length - 1; i >= 0; i--) {
    const hop = forwardedIp(hops[i] ?? "");
    if (!hop) break; // not an IP: keep the last hop a trusted proxy reported
    ip = hop;
    if (!isTrusted(hop, trust.proxies)) break;
  }
  return ip;
}
```

An example. The header says `X-Forwarded-For: 6.6.6.6, 203.0.113.7` and the connection comes from your proxy at 10.0.0.2 (trusted). Reading from the right: `203.0.113.7` is not a trusted proxy, so it is the client, and the loop stops. The `6.6.6.6` on the left was typed by the client and is ignored.

`TRUSTED_PROXY_HEADER` picks the header name, for proxies that use another one (Cloudflare, for example, also sends `CF-Connecting-IP`). It defaults to `x-forwarded-for`.

### Try it

1. Send 11 wrong logins in a row: `for i in $(seq 11); do curl -s -o /dev/null -w '%{http_code}\n' -X POST localhost:3000/api/auth/login -H 'content-type: application/json' -d '{"email":"a@b.co","password":"x"}'; done`. When does 429 appear? Repeat the last one with `curl -i` and read `Retry-After`.
2. Work out by hand what `clientKey` returns for `2001:db8:1:2:aaaa::5` and for `2001:db8:1:2:bbbb::9`. Are they the same client?
3. With `TRUSTED_PROXY` unset, send a login with `-H 'X-Forwarded-For: 1.2.3.4'` eleven times. Does the header change which counter you hit?

### Official docs

- [Bun: HTTP server](https://bun.com/docs/runtime/http/server) (`server.requestIP`)
- [Node.js: net](https://nodejs.org/api/net.html) (`BlockList`, `isIP`)
- [Hono: ConnInfo helper](https://hono.dev/docs/helpers/conninfo) (Hono's other way to get the client address)
- [MDN: HTTP status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status) (429)

## Chapter 17: Fetching other websites safely (SSRF)

When you save a link without a title, laci-api fetches the page to read one. That means a stranger can make your server open any URL they type. If the URL is `http://127.0.0.1:8080/admin`, or the cloud metadata address `http://169.254.169.254/`, your server would be reaching into places only it can reach. This attack is called **server-side request forgery** (SSRF). `src/services/ssrf.ts` is the guard. It started in commit f7a65be and was tightened in 31586f4, 7b4a961 and bd80fbf.

### Three layers

1. **Check the address.** Is the URL's host a private or special address? Refuse.
2. **Check every DNS answer, then connect to exactly the address you checked.** A public-looking name can point to a private address.
3. **Check again on every redirect.** A public page can answer "go to `http://127.0.0.1/`".

### Layer 1: blocked address ranges

The file builds a Node.js `BlockList` (the same tool as Chapter 16) of ranges that must never be fetched:

```ts
const blocked = new BlockList();
for (const [net, prefix] of [
  ["0.0.0.0", 8],
  ["10.0.0.0", 8],
  ["100.64.0.0", 10],
  ["127.0.0.0", 8],
  ["169.254.0.0", 16],
  ["172.16.0.0", 12],
  ["192.0.0.0", 24],
  ["192.168.0.0", 16],
  ["198.18.0.0", 15],
  ["224.0.0.0", 4],
  ["240.0.0.0", 4],
] as const) {
  blocked.addSubnet(net, prefix, "ipv4");
}
blocked.addAddress("::", "ipv6");
blocked.addAddress("::1", "ipv6");
blocked.addSubnet("fc00::", 7, "ipv6");
blocked.addSubnet("fe80::", 10, "ipv6");
blocked.addSubnet("ff00::", 8, "ipv6");
```

`127.0.0.0/8` is this machine, `10.0.0.0/8`, `172.16.0.0/12` and `192.168.0.0/16` are home and office networks, `169.254.0.0/16` is where cloud servers keep their metadata service, and `::1` and `fc00::/7` are the IPv6 versions of "this machine" and "private network".

The list goes on with ranges that are less obvious: IPv6 addresses that carry an IPv4 address inside them. For example `[::127.0.0.1]` is an IPv6 address, but some network gear would deliver it to 127.0.0.1. These lines came from a security review in commits 31586f4 and 7b4a961, and each has a comment:

```ts
blocked.addSubnet("::", 96, "ipv6"); // IPv4-compatible: [::127.0.0.1] → ::7f00:1
blocked.addSubnet("64:ff9b::", 96, "ipv6"); // NAT64 well-known prefix
blocked.addSubnet("64:ff9b:1::", 48, "ipv6"); // NAT64 local-use prefix
blocked.addSubnet("2002::", 16, "ipv6"); // 6to4
blocked.addSubnet("2001::", 32, "ipv6"); // Teredo
```

Commit 7b4a961 added two more: `::ffff:0:0:0/96` (the "IPv4-translated" form, which is not the same as the `::ffff:127.0.0.1` form that `BlockList` already checks against the IPv4 rules) and `fec0::/10` (old site-local addresses, still routed on some networks).

The lesson for a beginner is not to memorize these. It is that a block list is easy to get almost right, so keep it in one place, comment every line, and test it.

```ts
export function isBlockedIp(ip: string): boolean {
  const family = isIP(ip);
  if (family === 0) return true; // not an IP at all: refuse
  return blocked.check(ip, family === 4 ? "ipv4" : "ipv6");
}
```

Notice the default: something that isn't a valid IP is refused. When in doubt, say no.

### Layer 2: check the name, then pin the address

`assertUrlAllowed` runs before any fetch:

```ts
if (url.protocol !== "http:" && url.protocol !== "https:") throw notAllowed();
if (url.username || url.password) throw notAllowed();

// new URL() keeps the brackets of an IPv6 host: [::1]
const host = url.hostname.replace(/^\[(.*)\]$/, "$1").toLowerCase();
if (isIP(host)) {
  if (isBlockedIp(host)) throw notAllowed();
  return { url, ip: host };
}
if (
  host === "localhost" ||
  host.endsWith(".localhost") ||
  host.endsWith(".local") ||
  !host.includes(".")
) {
  throw notAllowed();
}

let addresses: { address: string }[];
try {
  addresses = await net.lookup(host);
} catch {
  throw notAllowed(); // a name that doesn't resolve can't be fetched anyway
}
const first = addresses[0];
if (!first || addresses.some((a) => isBlockedIp(a.address))) {
  throw notAllowed();
}
return { url, ip: first.address };
```

A name like `example.com` is looked up in DNS, and **every** address it returns must be public. If any one is private, the URL is refused. The function returns the URL and one checked address.

Why return the address? Because of a trick called **DNS rebinding**: an attacker's name answers with a public address when you check it, then with 127.0.0.1 a moment later when `fetch` looks it up again. `safeFetch` closes that gap by connecting to the checked address itself:

```ts
// http: connect to the checked IP, else fetch's own DNS lookup could answer
// 127.0.0.1 the second time (DNS rebinding). https is covered by the
// certificate check: an internal server has no certificate for the attacker's name.
let target = url.href;
const headers = new Headers(init.headers);
if (url.protocol === "http:") {
  const pinned = new URL(url);
  pinned.hostname = ip.includes(":") ? `[${ip}]` : ip;
  target = pinned.href;
  headers.set("Host", url.host);
}
```

For `http:`, the request goes to the IP, with the original name in the `Host` header so the website still knows which site you want. The comment explains why `https:` doesn't need this: the attacker's name has no valid certificate on an internal server.

### Layer 3: every redirect is checked again

```ts
const res = await net.fetch(target, { ...init, headers, redirect: "manual" });
const location = res.headers.get("location");
if (res.status < 300 || res.status > 399 || location === null) {
  return { res, url };
}
await res.body?.cancel();
if (hop === MAX_REDIRECTS) throw new Error("Too many redirects");
({ url, ip } = await assertUrlAllowed(new URL(location, url).href, net));
```

`redirect: "manual"` tells `fetch` not to follow redirects by itself. The loop reads the `Location` header, runs the full check on the new URL, and only then follows it, at most five times (`MAX_REDIRECTS = 5`).

### Saved, but never fetched

In the create route (Chapter 13), a private URL is not an error. The comment says:

```ts
// No DNS here: a private or unresolvable URL is saved, just never fetched.
```

You may want to bookmark `http://localhost:5173` for your own project. That is fine: it is stored, the title falls back to the hostname, and the server never opens it. The check runs where the fetch happens, inside `scrapeMetadata`, whose comment explains why: "a public name can point to a private address later". This design came from a question in the code audit about refusing localhost links on save, and landed in commit bd80fbf ("save private and local links without fetching them").

### NetDeps: no real network in tests

The guard needs two network functions, and it takes them as a parameter instead of importing them:

```ts
// The two network functions the app uses. index.ts passes the real ones,
// tests pass fakes, so no test ever touches the network.
export type NetDeps = {
  fetch: (input: string, init: RequestInit) => Promise<Response>;
  lookup: (hostname: string) => Promise<{ address: string; family: number }[]>;
};
```

`src/index.ts` passes Bun's `fetch` and Node's DNS `lookup` (Chapter 4): `net: { fetch, lookup: (hostname) => lookup(hostname, { all: true }) }`. `{ all: true }` asks for every address, not just the first, which layer 2 needs. The tests pass a fake DNS and a fake `fetch` instead (Chapter 21). It is `createApp(deps)` from Chapter 4 paying off.

### Try it

1. Save `{"url": "http://127.0.0.1:3000/api/health"}` without a title. What title does the bookmark get? Then call `POST /api/bookmarks/<id>/refresh` on it: you get a 422 with the code `metadata_unavailable`, because `scrapeMetadata` refused the URL and returned `null`.
2. From the repo folder, run `bun -e 'import { isBlockedIp } from "./src/services/ssrf"; for (const ip of ["8.8.8.8", "10.1.2.3", "::ffff:127.0.0.1", "::127.0.0.1", "hello"]) console.log(ip, isBlockedIp(ip))'`. Only `8.8.8.8` prints `false`.
3. Open `tests/scraping.test.ts` and find the test "http:// connects to the checked IP with the real Host, on every hop (no DNS rebinding)". Which URLs does the fake `fetch` expect, and which `Host` headers does it record?

### Official docs

- [Bun: fetch](https://bun.com/docs/runtime/networking/fetch) (`redirect`, `signal`)
- [Bun: DNS](https://bun.com/docs/runtime/networking/dns)
- [Node.js: dns](https://nodejs.org/api/dns.html) (`lookup` with `all: true`)
- [Node.js: net](https://nodejs.org/api/net.html) (`BlockList`, `isIP`)
- [MDN: Using the Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch)
