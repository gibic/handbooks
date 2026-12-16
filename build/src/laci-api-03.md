# Part 3: SQLite, the data layer

## Chapter 8: SQLite basics

A server forgets everything when it stops, unless it writes things down. A **database** is where it writes them, in a form it can search quickly. SQLite is a database that lives in a single file on disk, with no separate database server to install or run. laci-api keeps all its data in one file: `./data/laci.db` by default.

### Tables, rows and columns

A database holds **tables**. A table is like a spreadsheet tab with fixed column names: the `users` table has the columns `id`, `email`, `password_hash`, `token_version` and `created_at`. Each user is one **row**. You talk to the database in **SQL**, a language for asking questions about tables and changing them.

Two statements cover most of what you will read in this part:

```sql
-- add a row
INSERT INTO users (id, email, password_hash, created_at)
VALUES ('u1', 'ana@example.com', '...', 1797000000000);

-- read rows
SELECT id, email FROM users WHERE email = 'ana@example.com';
```

`WHERE` picks which rows you want. Without it, `SELECT` returns every row.

### Where laci-api opens the file

The database layer came in commit 28ee65f. `src/db/index.ts` today:

```ts
import { Database } from "bun:sqlite";
import { drizzle } from "drizzle-orm/bun-sqlite";
import * as schema from "./schema";

export function createDb(path: string) {
  const client = new Database(path, { create: true, strict: true });

  client.run("PRAGMA foreign_keys = ON");
  client.run("PRAGMA journal_mode = WAL");
  client.run("PRAGMA busy_timeout = 5000");

  return drizzle({ client, schema });
}
```

For this chapter, only the first line of the function matters. `bun:sqlite` is SQLite built into Bun: no package to install. `new Database(path, { create: true })` opens the file and creates it if it doesn't exist yet. (`strict: true` makes parameter mistakes throw an error instead of being quietly ignored.) The three `PRAGMA` lines and the `drizzle(...)` call are the subject of Chapter 10.

The path comes from `DATABASE_URL` in your `.env`, or `./data/laci.db` when it is not set (`DEFAULT_DB_PATH` in `src/env.ts`). A special path, `:memory:`, keeps the database in memory only, which the tests use (Chapter 21).

### A query you already met

The health route from Chapter 3 talks to SQLite directly, without Drizzle:

```ts
// select 1 alone never reads the file; this throws if the DB or its tables are broken
deps.db.$client.query("select 1 from users limit 1").get();
```

- `deps.db.$client` is the raw `bun:sqlite` `Database` that Drizzle wraps.
- `.query(sql)` prepares a statement. `.get()` runs it and returns the first row (or `null`). Its siblings are `.all()` (every row) and `.run()` (run it, no rows back).
- `select 1 from users limit 1` returns at most one row with the value 1. It reads the `users` table, so it fails if the file or the table is broken. The comment explains why plain `select 1` would not be enough: it never touches the file.

`bun:sqlite` is **synchronous**: `.get()` returns the row directly, not a promise. That fact shapes how laci-api writes transactions in Chapter 13.

### Looking at the data yourself

You can open the same file with the `sqlite3` command-line shell (it comes with macOS and most Linux systems; on Windows, download it from sqlite.org). After you have registered a user and saved a bookmark or two:

```sh
sqlite3 data/laci.db
```

```text
sqlite> .tables
sqlite> .schema users
sqlite> .mode box
sqlite> SELECT email, created_at FROM users;
sqlite> SELECT url, title FROM bookmarks ORDER BY created_at DESC LIMIT 5;
sqlite> .quit
```

`.tables`, `.schema` and `.mode` are shell commands (they start with a dot); the rest is SQL. You will also see a table named `__drizzle_migrations`, which Chapter 11 explains.

### Try it

1. Run the shell commands above. What type of value is in `created_at`? (Chapter 9 explains why it is a number.)
2. Write a small script, `peek.ts`, and run it with `bun peek.ts`:

```ts
import { Database } from "bun:sqlite";

const db = new Database("data/laci.db", { readonly: true });
const rows = db.query("SELECT email, created_at FROM users").all();
console.log(rows);
```

3. Change the query to count rows: `SELECT count(*) AS n FROM bookmarks`, and use `.get()` instead of `.all()`. What is the difference in what gets printed?

### Official docs

- [SQLite in 5 minutes or less](https://www.sqlite.org/quickstart.html)
- [Appropriate uses for SQLite](https://www.sqlite.org/whentouse.html) (when one file is the right choice, and when it is not)
- [SQLite command-line shell](https://www.sqlite.org/cli.html)
- [SQL as understood by SQLite](https://www.sqlite.org/lang.html)
- [Bun: SQLite](https://bun.com/docs/runtime/sqlite) (`Database`, `query`, `get`, `all`, `run`, `strict`)

## Chapter 9: Designing the tables

Before writing code that saves data, decide what the data looks like. laci-api has four tables. Their design answers questions like: how do we know whose bookmark this is, how can one bookmark have many tags, and what stops the same URL being saved twice?

*Every row belongs to a user, and bookmark\_tags links bookmarks to tags (laci-api's four tables; arrows are foreign keys).*

```text
            ┌──────────┐
            │  users   │
            └──────────┘
             ▲        ▲
     user_id │        │ user_id
             │        │
     ┌───────────┐  ┌──────┐
     │ bookmarks │  │ tags │
     └───────────┘  └──────┘
             ▲        ▲
 bookmark_id │        │ tag_id
             │        │
         ┌───────────────┐
         │ bookmark_tags │
         └───────────────┘
```

Every bookmark and every tag has a `user_id`, so every query can ask only for one user's rows. `bookmark_tags` holds nothing but pairs, and that is how one bookmark gets many tags and one tag many bookmarks.

### The schema in TypeScript

laci-api describes the tables in TypeScript, in `src/db/schema.ts`, and Drizzle turns that into SQL (Chapter 11). The bookmarks table was added in commit 3c81580, tags and the link table in ecdeb48. Here is `users` today:

```ts
export const users = sqliteTable("users", {
  id: id(),
  email: text("email").notNull().unique(),
  passwordHash: text("password_hash").notNull(),
  // Every token carries this as `ver`; bumping it cuts off all of the user's tokens.
  tokenVersion: integer("token_version").notNull().default(0),
  createdAt: integer("created_at", { mode: "timestamp_ms" })
    .notNull()
    .$defaultFn(now),
});
```

- `sqliteTable("users", {...})` names the table. Each key is the name you use in TypeScript (`passwordHash`); the string inside `text("password_hash")` is the column name in SQL. That is how the code can say `camelCase` while the database says `snake_case`.
- `.notNull()` means the column must always have a value.
- `.unique()` creates a unique index: SQLite itself refuses a second row with the same email.
- `.default(0)` is a default stored in the database; `.$defaultFn(now)` is a default computed in TypeScript each time a row is inserted.

### Primary keys and UUIDv7 ids

Every row needs a **primary key**, a value that names exactly one row. laci-api shares one helper for it:

```ts
const id = () =>
  text("id")
    .primaryKey()
    .$defaultFn(() => Bun.randomUUIDv7());
```

`Bun.randomUUIDv7()` makes an id like `01a273d8-3581-76b7-9c3e-0de2edaab26f` (try `bun -e 'console.log(Bun.randomUUIDv7())'` a few times). A version 7 UUID starts with the current time, so ids made later sort after ids made earlier, and the rest is random enough that nobody can guess another user's ids. The cursor in Chapter 12 uses the id as a tie-breaker for that reason.

### Foreign keys: whose row is this?

In `bookmarks`:

```ts
userId: text("user_id")
  .notNull()
  .references(() => users.id, { onDelete: "cascade" }),
```

A **foreign key** says this column must hold an `id` that exists in `users`. SQLite refuses a bookmark for a user that doesn't exist. `onDelete: "cascade"` says: when the user is deleted, delete their bookmarks too. The same goes for tags, and for the link rows when either side is deleted. That is why deleting an account (Chapter 15) is one `DELETE` on `users`: SQLite removes the rest.

(Foreign keys only work when `PRAGMA foreign_keys = ON` is set. Chapter 10.)

### Unique indexes: the real guard against duplicates

The second argument of `sqliteTable` lists indexes:

```ts
(t) => [
  uniqueIndex("bookmarks_user_url_unique").on(t.userId, t.url),
  index("bookmarks_user_created_id_idx").on(t.userId, t.createdAt, t.id),
],
```

`bookmarks_user_url_unique` says: no two rows may have the same `user_id` and `url`. Two different users can both save the same page, but one user cannot save it twice. The route also checks first and answers nicely (Chapter 13), but two requests can arrive at the same moment, and only the database can be sure. `tags_user_name_unique` does the same for tag names.

The second line is a plain index (not unique). It makes "this user's bookmarks, newest first" fast. Chapter 12 shows the query it serves.

### Many-to-many: the link table

```ts
export const bookmarkTags = sqliteTable(
  "bookmark_tags",
  {
    bookmarkId: text("bookmark_id")
      .notNull()
      .references(() => bookmarks.id, { onDelete: "cascade" }),
    tagId: text("tag_id")
      .notNull()
      .references(() => tags.id, { onDelete: "cascade" }),
  },
  (t) => [
    primaryKey({ columns: [t.bookmarkId, t.tagId] }),
    index("bookmark_tags_tag_idx").on(t.tagId),
  ],
);
```

A bookmark tagged `news` and `tech` has two rows here. The primary key is the pair, so the same tag can't be linked to the same bookmark twice. The extra index on `tag_id` speeds up "which bookmarks have this tag?" and the tag counts in Chapter 3's `GET /api/tags`.

### Booleans and times are numbers

SQLite has no true/false type and no date type. Look at the SQL that Drizzle generated, in `drizzle/0001_bookmarks.sql`:

```sql
`is_archived` integer DEFAULT false NOT NULL,
`created_at` integer NOT NULL,
```

In the schema these are `integer("is_archived", { mode: "boolean" })` and `integer("created_at", { mode: "timestamp_ms" })`. SQLite stores 0 or 1, and milliseconds since 1 January 1970. The `mode` tells Drizzle to hand you a `boolean` and a `Date` in TypeScript. (That is the number you saw in Chapter 8's Try it.) The API sends times as numbers too: `created_at: row.createdAt.getTime()` in `toBookmarkWithTags`.

### Try it

1. Open `sqlite3 data/laci.db` and run `.schema bookmarks`. Find each line of the TypeScript schema in the SQL.
2. Save a bookmark, then try to insert a second row with the same `user_id` and `url` by hand in the shell. Read SQLite's error message: it names the columns (`bookmarks.user_id, bookmarks.url`). Which index in `.schema bookmarks` covers exactly those columns?
3. On paper, add a `notes` table where each note belongs to a user and, optionally, to one bookmark. Which columns need `.references(...)`, and should deleting a bookmark delete its notes?

### Official docs

- [SQLite: CREATE TABLE](https://www.sqlite.org/lang_createtable.html)
- [SQLite: Foreign keys](https://www.sqlite.org/foreignkeys.html)
- [SQLite: CREATE INDEX](https://www.sqlite.org/lang_createindex.html)
- [SQLite: Datatypes](https://www.sqlite.org/datatype3.html) (why booleans and dates are stored as numbers)
- [Drizzle: Schema declaration](https://orm.drizzle.team/docs/sqlite/sql-schema-declaration)
- [Drizzle: SQLite column types](https://orm.drizzle.team/docs/sqlite/column-types) (`text`, `integer` and its modes)
- [Drizzle: Indexes and constraints](https://orm.drizzle.team/docs/sqlite/indexes-constraints)
- [Bun: Utils](https://bun.com/docs/runtime/utils) (`Bun.randomUUIDv7`)

## Chapter 10: Connecting: Drizzle on bun:sqlite and the three pragmas

Chapter 8 opened the database file. This chapter reads the rest of `createDb`: three settings that SQLite needs on every connection, and the line that wraps the connection in Drizzle.

### What an ORM adds

You could write every query as a SQL string, like the health check does. The trouble: TypeScript can't see inside a string. A typo in a column name, or a number where text belongs, only shows up when the query runs. Drizzle is an **ORM** (object-relational mapper): you build queries with TypeScript functions that know the schema from Chapter 9, and it writes the SQL for you.

```ts
// SQL string: TypeScript knows nothing about the result
client.query("SELECT email FROM users WHERE id = ?").get(id);

// Drizzle: checked against the schema, result typed as { email: string } | undefined
db.select({ email: users.email }).from(users).where(eq(users.id, id)).get();
```

Drizzle stays close to SQL: `select`, `from`, `where`, `join` read like the SQL they produce. When you need something it has no function for, `sql` lets you write that part by hand (Chapter 12).

### createDb, line by line

```ts
export function createDb(path: string) {
  const client = new Database(path, { create: true, strict: true });

  client.run("PRAGMA foreign_keys = ON");
  client.run("PRAGMA journal_mode = WAL");
  client.run("PRAGMA busy_timeout = 5000");

  return drizzle({ client, schema });
}

export type Db = ReturnType<typeof createDb>;
export type Tx = Parameters<Parameters<Db["transaction"]>[0]>[0];
```

A `PRAGMA` is a SQLite setting, changed with SQL. Each of these three has a reason.

**`foreign_keys = ON`.** SQLite does not check foreign keys unless you ask, on every new connection. Without this line, the `references(...)` and `onDelete: "cascade"` from Chapter 9 would be written into the tables and then ignored: a bookmark could point to a user that doesn't exist, and deleting a user would leave their bookmarks behind.

**`journal_mode = WAL`.** WAL (write-ahead logging) changes how SQLite saves changes: new writes go to a side file first, and readers keep reading the main file meanwhile. Readers don't wait for a writer, and a writer doesn't wait for readers. You will see two extra files next to the database, `laci.db-wal` and `laci.db-shm`. They are part of the database: copy or delete all three together, never just one (Chapter 22).

**`busy_timeout = 5000`.** Only one writer can write at a time. If a second connection wants to write while the first is busy (for example `bun run migrate` in another terminal while the server runs), SQLite would fail at once with a "database is locked" error. This line tells it to wait up to 5000 milliseconds for its turn first.

**`strict: true`.** This one is a Bun option, not a pragma. It makes `bun:sqlite` throw when a query's parameters are missing, instead of quietly using `NULL`.

**`drizzle({ client, schema })`.** Wraps the connection. Passing `schema` turns on Drizzle's relational query API, `db.query.users.findFirst(...)`, which the login route uses (Chapter 14).

### Types from the function

The last two lines get types without writing them:

- `Db` is whatever `createDb` returns. Every route takes `deps.db: Db`.
- `Tx` is the type of the `tx` argument inside `db.transaction((tx) => ...)`. Read it from the inside out: `Db["transaction"]` is the method, its first parameter is the callback, and that callback's first parameter is `tx`. Helpers like `linkTags(tx: Tx, ...)` in Chapter 13 use it.

If Drizzle changes those types in a later version, these two lines follow automatically.

### Try it

1. In the `sqlite3` shell, run `PRAGMA foreign_keys;`. It prints `0`, because the shell is a new connection that never turned it on. Now run `PRAGMA journal_mode;`. It prints `wal`, because WAL mode is saved in the file once set.
2. In that same shell (foreign keys still off), insert a bookmark with `user_id` set to `'nobody'`. It works. Then run `PRAGMA foreign_keys = ON;` and try again. Delete the bad row afterwards.
3. Look at the `data/` folder while the server runs. Which files are there? Stop the server and look again.

### Official docs

- [Drizzle: Get started with Bun SQLite](https://orm.drizzle.team/docs/get-started/bun-sqlite-new)
- [Drizzle: Bun SQLite connection](https://orm.drizzle.team/docs/sqlite/connect-bun-sqlite)
- [SQLite: foreign\_keys pragma](https://www.sqlite.org/pragma.html#pragma_foreign_keys)
- [SQLite: journal\_mode pragma](https://www.sqlite.org/pragma.html#pragma_journal_mode)
- [SQLite: busy\_timeout pragma](https://www.sqlite.org/pragma.html#pragma_busy_timeout)
- [SQLite: Write-ahead logging](https://www.sqlite.org/wal.html)
- [Bun: SQLite](https://bun.com/docs/runtime/sqlite) (the `strict` option)

## Chapter 11: Migrations: changing the database safely

The schema changes as an app grows. laci-api started with only `users`, then added bookmarks, tags, a token version, and page details. But a running database already has tables and real data. A **migration** is a small SQL file that changes the database from one version to the next, without losing what is in it. Migrations run in order, each exactly once.

### Five migrations, in order

```text
drizzle/
  0000_users.sql
  0001_bookmarks.sql
  0002_tags.sql
  0003_token_version.sql
  0004_rich_metadata.sql
  meta/
    _journal.json
    0000_snapshot.json … 0004_snapshot.json
```

The first ones create tables. Later ones change existing tables. `0003_token_version.sql` is one line:

```sql
ALTER TABLE `users` ADD `token_version` integer DEFAULT 0 NOT NULL;
```

The `DEFAULT 0` matters: existing users get 0 without anyone touching their rows. `0004_rich_metadata.sql` adds three columns that may be empty (`description`, `image_url`, `favicon_url`), so old bookmarks simply have `NULL` there.

### Generating a migration with drizzle-kit

Nobody writes these files by hand. You change `src/db/schema.ts`, then run drizzle-kit, which compares the schema with the last snapshot in `drizzle/meta/` and writes the SQL for the difference. Its settings are in `drizzle.config.ts`:

```ts
export default defineConfig({
  dialect: "sqlite",
  schema: "./src/db/schema.ts",
  out: "./drizzle",
  dbCredentials: {
    url: process.env.DATABASE_URL ?? DEFAULT_DB_PATH,
  },
});
```

The repo's README and CLAUDE.md give the command:

```sh
bunx drizzle-kit generate
```

(If it fails for you, earlier work on this repo found that `bunx --bun drizzle-kit generate`, which runs drizzle-kit with Bun instead of Node, was needed.)

It adds a new numbered `.sql` file, a new snapshot, and a line in `_journal.json`, the list of migrations in order:

```json
{
  "idx": 3,
  "version": "6",
  "when": 1797162484778,
  "tag": "0003_token_version",
  "breakpoints": true
}
```

Commit all three. They are part of the code.

### Applying migrations at start

`bun run migrate` runs `src/db/migrate.ts`. Its last part runs only when the file is started directly, not when another file imports it:

```ts
if (import.meta.main) {
  const path = process.env.DATABASE_URL ?? DEFAULT_DB_PATH;

  if (path !== ":memory:") {
    mkdirSync(dirname(path), { recursive: true });
  }

  const db = createDb(path);
  migrate(db, { migrationsFolder: "./drizzle" });
  const fixed = normalizeStoredUrls(db);
  console.log(
    `Migrations applied to ${path} (${fixed} stored URLs normalized)`,
  );
  db.$client.close();
}
```

- `mkdirSync(..., { recursive: true })` creates the `data/` folder if it is missing.
- `migrate(db, { migrationsFolder: "./drizzle" })` is Drizzle's migrator. It keeps a table, `__drizzle_migrations`, of what already ran, and runs only the new files, in journal order.
- `import.meta.main` is `true` only for the file Bun was asked to run. The tests import `migrate` from Drizzle themselves (Chapter 21), and they can import `normalizeStoredUrls` from this file without starting a migration.

The `start` and `dev` scripts in `package.json` run `bun run migrate` before the server, so a fresh copy of the app always has an up-to-date database:

```json
"start": "bun run migrate && bun src/index.ts",
```

### Never edit an applied migration

CLAUDE.md says it plainly: "Never edit an applied migration." Once `0002_tags.sql` has run on some database, that database will never run it again, because `__drizzle_migrations` says it is done. If you change the file, your database and everyone else's now disagree with the code, quietly. To fix a mistake, write a new migration that changes things forward.

### A migration for data, not just tables

Some changes are about the rows, not the columns. In commit a1553ab, laci-api started cleaning URLs before saving them (`normalizeUrl`, Chapter 6). But rows saved earlier could still hold, as the code comment says, `"HTTPS://Example.com:443/a"`. `normalizeStoredUrls` in `src/db/migrate.ts` fixes them:

```ts
// Rows saved before URLs were normalized can hold "HTTPS://Example.com:443/a".
// Rewrite them with normalizeUrl. When that makes two of one user's rows
// equal, keep the older one: move the tags over, then delete the newer one.
export function normalizeStoredUrls(db: Db): number {
  return db.transaction((tx) => {
    ...
      if (keptId) {
        tx.run(
          sql`INSERT OR IGNORE INTO bookmark_tags (bookmark_id, tag_id)
              SELECT ${keptId}, tag_id FROM bookmark_tags WHERE bookmark_id = ${row.id}`,
        );
        tx.delete(bookmarks).where(eq(bookmarks.id, row.id)).run();
        changed++;
        continue;
      }
    ...
  });
}
```

The tricky part is the unique index from Chapter 9. Cleaning two URLs can make them equal, and SQLite would refuse the second. So the function first merges duplicates (keeping the older bookmark and moving the newer one's tags to it), and only then rewrites URLs. It runs in one transaction, so a crash halfway leaves the database as it was. Because the cleaned rows are already clean, running it again changes nothing, which is why it is safe to run on every start.

### Try it

1. Run `sqlite3 data/laci.db "SELECT * FROM __drizzle_migrations"`. How many rows are there, and how do they match `_journal.json`?
2. Watch migrations run in steps. Use a separate file so your real data stays safe: `git checkout cfb51d2`, `bun install`, then `DATABASE_URL=./data/steps.db bun run migrate`. Count the rows with `sqlite3 data/steps.db "SELECT count(*) FROM __drizzle_migrations"` (3: migrations 0000 to 0002). Then `git checkout main`, `bun install`, run the same migrate command again and count again (5). Only the two newer migrations ran the second time. (`data/` is in `.gitignore`, so git leaves the file alone.)
3. In a copy of the repo, add `note: text("note")` to `bookmarks` in the schema and run `bunx drizzle-kit generate`. Read the new SQL file. Then delete the copy.

### Official docs

- [Drizzle: Migrations](https://orm.drizzle.team/docs/sqlite/migrations)
- [Drizzle: drizzle-kit generate](https://orm.drizzle.team/docs/sqlite/drizzle-kit-generate)
- [Drizzle: drizzle-kit migrate](https://orm.drizzle.team/docs/sqlite/drizzle-kit-migrate) (the other way: drizzle-kit applies them, instead of the app)
- [Drizzle: Config file](https://orm.drizzle.team/docs/sqlite/drizzle-config-file)

## Chapter 12: Reading data

Most requests read data. This chapter reads the queries behind `GET /api/tags` and `GET /api/bookmarks`, from the simplest to the one that does search, a tag filter and pages. The bookmark routes arrived in commit ce384f8 and grew most of this in cfb51d2.

### select, from, where

The smallest read in the app is `getOwned` in `src/routes/bookmarks.ts`. It loads one bookmark, but only if it belongs to the person asking:

```ts
function getOwned(db: Db | Tx, userId: string, id: string): BookmarkWithTags {
  const row = db
    .select()
    .from(bookmarks)
    .where(and(eq(bookmarks.id, id), eq(bookmarks.userId, userId)))
    .get();
  if (!row) throw new AppError("not_found", "Bookmark not found");
  return toBookmarkWithTags(row, loadTags(db, [row.id]).get(row.id) ?? []);
}
```

The SQL it sends is roughly `SELECT * FROM bookmarks WHERE id = ? AND user_id = ?`.

- `eq(a, b)` is `a = b`. `and(...)` joins conditions with AND; `or(...)` with OR.
- `.get()` returns the first row or `undefined`; `.all()` returns every row.
- Asking for someone else's bookmark gives the same 404 as a bookmark that doesn't exist. The caller learns nothing about other users' ids. Every query in laci-api is filtered by `userId` like this.

The `?` marks are **parameters**: the values are sent separately from the SQL text, so a value can never change the query itself. Drizzle always does this for you. That is what protects against SQL injection.

### Relational queries: findFirst

The login route uses Drizzle's other style:

```ts
const user = await deps.db.query.users.findFirst({
  where: eq(users.email, email),
});
```

`db.query.<table>.findFirst` is available because `createDb` passed the schema to Drizzle (Chapter 10). It reads more like a description than like SQL. laci-api mostly uses the `select()` style, which maps to SQL one to one.

### A join with a count

Recall the tags route from Chapter 3:

```ts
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
```

- `.select({...})` picks columns and names the result fields.
- `.leftJoin(bookmarkTags, ...)` puts each tag next to its link rows. A **left** join keeps a tag even when it has no links.
- `.groupBy(tags.id)` folds the rows back to one per tag, and `count(...)` counts the links in each group. A tag with no links counts 0, because `count` of a column skips the empty (`NULL`) values the left join produced.

### Tags for many bookmarks at once

A page of 20 bookmarks needs 20 lists of tags. Asking 20 times would be slow. `loadTags` asks once, with `inArray`:

```ts
const rows = db
  .select({
    bookmarkId: bookmarkTags.bookmarkId,
    id: tags.id,
    name: tags.name,
  })
  .from(bookmarkTags)
  .innerJoin(tags, eq(tags.id, bookmarkTags.tagId))
  .where(inArray(bookmarkTags.bookmarkId, ids))
  .orderBy(asc(tags.name))
  .all();
```

`inArray(column, ids)` is SQL's `IN (...)`. An inner join keeps only matching rows. The loop after it groups the rows into a `Map` from bookmark id to its tags. (The function splits very long id lists into chunks of 10,000, as its comment explains, for the export in Chapter 19.)

### The list route: building a WHERE step by step

`GET /api/bookmarks` takes optional `q`, `tag`, `archived`, `limit` and `cursor` (the Zod schema in Chapter 6). It collects conditions in an array and joins them at the end:

```ts
const conditions: SQL[] = [
  eq(bookmarks.userId, c.get("userId")),
  eq(bookmarks.isArchived, query.archived === "true"),
];
```

**Search with LIKE.** For `?q=hono`:

```ts
if (query.q) {
  const pattern = `%${escapeLike(query.q)}%`;
  const match = or(
    sql`${bookmarks.title} LIKE ${pattern} ESCAPE '\\'`,
    sql`${bookmarks.url} LIKE ${pattern} ESCAPE '\\'`,
  );
  if (match) conditions.push(match);
}
```

`LIKE '%hono%'` matches any text that contains `hono` (`%` means "anything"). In LIKE, `%` and `_` are wildcards, so a user searching for `50%` would match far too much. `escapeLike` puts a backslash before them, and `ESCAPE '\'` tells SQLite that backslash means "take the next character literally":

```ts
// % and _ are LIKE wildcards; \ is our escape character.
const escapeLike = (s: string) => s.replace(/[\\%_]/g, (ch) => `\\${ch}`);
```

The `sql` template is Drizzle's way to write raw SQL. `${bookmarks.title}` becomes the column name and `${pattern}` becomes a parameter, never pasted text.

**A tag filter with EXISTS.** For `?tag=news`:

```ts
conditions.push(
  exists(
    db
      .select({ one: sql`1` })
      .from(bookmarkTags)
      .innerJoin(tags, eq(tags.id, bookmarkTags.tagId))
      .where(
        and(
          eq(bookmarkTags.bookmarkId, bookmarks.id),
          eq(tags.name, query.tag),
        ),
      ),
  ),
);
```

Read it as: keep a bookmark if there exists a link row from this bookmark to a tag named `news`. A join would also work but could return a bookmark twice; `EXISTS` only asks yes or no.

### Pages with a cursor

A user may have thousands of bookmarks, so the list comes in pages. The simple way, `OFFSET 40`, gets slower the further you go and skips or repeats items when someone saves a bookmark between two page loads. laci-api uses a **cursor**: the next page starts after the last item you saw.

The list is ordered newest first, by `created_at`, then by `id` for two bookmarks saved in the same millisecond:

```ts
const rows = await db
  .select()
  .from(bookmarks)
  .where(and(...conditions))
  .orderBy(desc(bookmarks.createdAt), desc(bookmarks.id))
  .limit(query.limit + 1); // one extra row tells us if there is a next page
```

The cursor is the last item's `created_at` and `id`, packed into one URL-safe string:

```ts
// Cursor = base64url of "createdAtMs:id" of the last item on the page.
const encodeCursor = (b: BookmarkWithTags) =>
  Buffer.from(`${b.created_at}:${b.id}`).toString("base64url");
```

On the next request, `decodeCursor` unpacks it (and answers 400 if it was tampered with), and one condition does the rest:

```ts
sql`(${bookmarks.createdAt}, ${bookmarks.id}) < (${after.createdAt}, ${after.id})`
```

That is a **row value** comparison: SQLite compares the pairs like words in a dictionary, first `created_at`, then `id` when those are equal. "Everything that comes after the last item, in this order" in one line.

Finally the route asked for `limit + 1` rows. If the extra row came back, there is another page and `next_cursor` is set; otherwise it is `null`:

```ts
const page = rows.slice(0, query.limit);
...
const last = items.at(-1);
const next_cursor =
  rows.length > query.limit && last ? encodeCursor(last) : null;
```

### Why that index exists

The index `bookmarks_user_created_id_idx` from Chapter 9 is on `(user_id, created_at, id)`, which is exactly this query: one user's rows, sorted by `created_at` then `id`, starting after a cursor. SQLite can walk the index in order and stop after `limit + 1` rows, without sorting the whole table.

### Try it

1. Save four bookmarks, then call `GET /api/bookmarks?limit=2`. Copy `next_cursor` into `?limit=2&cursor=...`, and repeat until it is `null`.
2. Decode a cursor yourself: `bun -e 'console.log(Buffer.from(process.argv[1], "base64url").toString())' <cursor>`.
3. In the `sqlite3` shell, run `EXPLAIN QUERY PLAN SELECT * FROM bookmarks WHERE user_id = 'x' AND is_archived = 0 ORDER BY created_at DESC, id DESC LIMIT 21;` and find the index name in the answer.

### Official docs

- [Drizzle: Select](https://orm.drizzle.team/docs/sqlite/select)
- [Drizzle: Filters](https://orm.drizzle.team/docs/sqlite/operators) (`eq`, `and`, `or`, `inArray`, `exists`)
- [Drizzle: Joins](https://orm.drizzle.team/docs/sqlite/joins)
- [Drizzle: Relational queries](https://orm.drizzle.team/docs/sqlite/rqb) (`findFirst`)
- [Drizzle: sql operator](https://orm.drizzle.team/docs/sqlite/sql)
- [SQLite: SELECT](https://www.sqlite.org/lang_select.html)
- [SQLite: Expressions and LIKE](https://www.sqlite.org/lang_expr.html) (LIKE, ESCAPE, EXISTS)
- [SQLite: Row values](https://www.sqlite.org/rowvalue.html)
- [SQLite: Query optimizer overview](https://www.sqlite.org/optoverview.html) (how indexes are chosen)

## Chapter 13: Writing data safely

Reading wrong data shows a wrong page. Writing wrong data stays wrong. Saving a bookmark touches three tables (the bookmark, its tags, the links), and either all of that must happen or none of it. This chapter reads the three write routes, `POST /`, `PATCH /:id` and `DELETE /:id` in `src/routes/bookmarks.ts`, and the helpers they share.

### Transactions: all or nothing

A **transaction** groups several writes. If anything inside fails, SQLite undoes all of them, as if none happened. In Drizzle:

```ts
const id = db.transaction((tx) => {
  // every write here uses tx, not db
  ...
  return row.id;
});
```

Whatever the callback returns, `db.transaction` returns. If it throws, the transaction is rolled back and the error goes on to `onError` (Chapter 7).

### Saving a bookmark, in four steps

The create route has numbered comments. Here they are in order.

**Step 0: a quick duplicate check.**

```ts
// 0. A saved URL fails fast, before DNS and the page fetch. The unique index still guards races.
const saved = db
  .select({ id: bookmarks.id })
  .from(bookmarks)
  .where(and(eq(bookmarks.userId, userId), eq(bookmarks.url, body.url)))
  .get();
if (saved) throw new AppError("bookmark_exists", "Bookmark already saved");
```

This saves a slow page fetch when the URL is already saved. But the comment is honest: two requests can both pass this check at the same moment. The unique index from Chapter 9 is the real guard. When the second insert hits it, SQLite throws `UNIQUE constraint failed: bookmarks.user_id, bookmarks.url`, and `toAppError` turns that into the same 409 `bookmark_exists` (Chapter 7).

**Step 1: refuse passwords in URLs** (`https://user:pass@site`), because the URL is shown in every list.

**Step 2: slow work before the transaction.**

```ts
// 2. Slow async work happens BEFORE the transaction. scrapeMetadata runs
// the SSRF check right before fetching; a blocked URL gets the hostname.
let title = body.title;
let page = null;
if (title === undefined) {
  scrapeLimit.hit(userId); // counts the DNS lookup too, blocked or not
  page = await scrapeMetadata(body.url, net, scrapeTimeoutMs);
  title = page?.title ?? parsed.hostname;
}
```

If you don't send a title, the server fetches the page to read one (Chapter 18). That can take seconds. It happens here, outside the transaction, so the database is never held while waiting on the network.

**Step 3: a synchronous transaction.**

```ts
// 3. Synchronous transaction: no await inside (bun:sqlite is sync).
const id = db.transaction((tx) => {
  const [row] = tx
    .insert(bookmarks)
    .values({
      userId,
      url: body.url,
      title,
      description: page?.description ?? null,
      imageUrl: page?.image_url ?? null,
      faviconUrl: page?.favicon_url ?? null,
    })
    .returning({ id: bookmarks.id })
    .all();
  if (!row)
    throw new AppError("internal_error", "Insert returned no row");
  linkTags(tx, userId, row.id, body.tags ?? []);
  return row.id;
});

return c.json({ bookmark: getOwned(db, userId, id) }, 201);
```

- `.insert(bookmarks).values({...})` writes one row. `id`, `createdAt` and `updatedAt` are filled by the `$defaultFn`s from Chapter 9.
- `.returning({ id: bookmarks.id })` asks SQLite to send back the new row's id, so no second query is needed.
- **No `await` inside.** `bun:sqlite` is synchronous (Chapter 8), and so is Drizzle's transaction on it. If the callback were `async` and awaited something, the function would return a promise at the first `await`, and the transaction would finish before the rest of the code ran. Keeping everything synchronous inside, and the slow `await` in step 2 before it, avoids that trap.
- The answer is 201 (Created), with the bookmark as `getOwned` reads it back.

### Tags: insert or ignore

`linkTags` makes sure each tag exists, then links it:

```ts
function linkTags(
  tx: Tx,
  userId: string,
  bookmarkId: string,
  names: string[],
): void {
  if (names.length === 0) return;
  tx.insert(tags)
    .values(names.map((name) => ({ userId, name })))
    .onConflictDoNothing()
    .run();
  const rows = tx
    .select({ id: tags.id })
    .from(tags)
    .where(and(eq(tags.userId, userId), inArray(tags.name, names)))
    .all();
  tx.insert(bookmarkTags)
    .values(rows.map((r) => ({ bookmarkId, tagId: r.id })))
    .run();
}
```

`.onConflictDoNothing()` becomes `ON CONFLICT DO NOTHING`, SQLite's version of "insert or ignore": a tag the user already has hits the unique index on `(user_id, name)` and is quietly skipped. Then one select fetches the ids of all the tags, old and new, and one insert writes all the links. It takes `tx`, so it is part of the same transaction as the bookmark.

### Updating: PATCH

```ts
const updated = tx
  .update(bookmarks)
  .set({
    title: body.title, // undefined → column left unchanged
    isArchived: body.is_archived,
    updatedAt: new Date(),
  })
  .where(and(eq(bookmarks.id, id), eq(bookmarks.userId, userId)))
  .returning({ id: bookmarks.id })
  .all();
if (updated.length === 0)
  throw new AppError("not_found", "Bookmark not found");
```

The comment points out a handy Drizzle rule: a field set to `undefined` is left out of the `UPDATE`, so a PATCH that only sends `is_archived` leaves the title alone. The `where` includes `userId`, so updating someone else's bookmark changes zero rows, and the route answers 404, exactly like a missing one (the rule from Chapter 12).

When `tags` is sent, it replaces the whole set:

```ts
if (body.tags !== undefined) {
  // tags replaces the whole set; [] removes every tag
  tx.delete(bookmarkTags)
    .where(eq(bookmarkTags.bookmarkId, id))
    .run();
  linkTags(tx, userId, id, body.tags);
  deleteOrphanTags(tx, userId);
}
```

### Deleting, and cleaning up tags

```ts
const deleted = tx
  .delete(bookmarks)
  .where(and(eq(bookmarks.id, id), eq(bookmarks.userId, userId)))
  .returning({ id: bookmarks.id })
  .all();
if (deleted.length === 0)
  throw new AppError("not_found", "Bookmark not found");
deleteOrphanTags(tx, userId); // its links went with it (ON DELETE CASCADE)
```

The answer is `c.body(null, 204)`: success, nothing to send. The link rows disappear on their own, thanks to the cascade from Chapter 9. But a tag whose last bookmark is gone would stay in `GET /api/tags` with a count of 0. `deleteOrphanTags` removes those, in the same transaction:

```ts
// A tag with no bookmarks left is deleted in the same transaction.
function deleteOrphanTags(tx: Tx, userId: string): void {
  tx.delete(tags)
    .where(
      and(
        eq(tags.userId, userId),
        notExists(
          tx
            .select({ one: sql`1` })
            .from(bookmarkTags)
            .where(eq(bookmarkTags.tagId, tags.id)),
        ),
      ),
    )
    .run();
}
```

It is the `EXISTS` idea from Chapter 12, turned around: delete this user's tags for which no link row exists.

### Writing many rows: a preview

Importing a bookmark file can mean thousands of rows. `importEntries` uses the same ideas (one transaction, `onConflictDoNothing` for tags) and adds one more: it inserts in chunks of 500 rows, because SQLite limits how many parameters one statement may have. Chapter 19 reads it in full.

### Try it

1. Save the same URL twice. Then save it once more with `#section` at the end (Chapter 6 removes the fragment). What does each attempt return?
2. PATCH a bookmark with `{"tags": []}`, then call `GET /api/tags`. Is the tag gone?
3. Predict, then try. In a copy of the code, make the transaction callback `async` and add `await Bun.sleep(10)` before `linkTags`. Before running anything, write down what you expect to go wrong, using the "No await inside" note above. Then run `bun test` and compare what happens with your guess. Undo the change afterwards.

### Official docs

- [Drizzle: Insert](https://orm.drizzle.team/docs/sqlite/insert) (`returning`, `onConflictDoNothing`)
- [Drizzle: Update](https://orm.drizzle.team/docs/sqlite/update)
- [Drizzle: Delete](https://orm.drizzle.team/docs/sqlite/delete)
- [Drizzle: Transactions](https://orm.drizzle.team/docs/sqlite/transactions)
- [SQLite: INSERT](https://www.sqlite.org/lang_insert.html)
- [SQLite: RETURNING](https://www.sqlite.org/lang_returning.html)
- [SQLite: ON CONFLICT](https://www.sqlite.org/lang_conflict.html)
- [SQLite: Transactions](https://www.sqlite.org/lang_transaction.html)
- [SQLite: Isolation](https://www.sqlite.org/isolation.html) (what other connections see while you write)
