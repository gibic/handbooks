# Learn Payload CMS: a hands-on tutorial

Dec 14, 2026 · @Gin

This tutorial teaches Payload 3.96.0, the latest stable release on npm (published 10 Dec 2026), by building one small app chapter by chapter. Payload 4.0 is in beta (`4.0.0-beta.14`); where the docs already flag a v4 change, the chapter says so.

## How to use this tutorial

You already know React, TypeScript and Next.js, so the chapters skip those and spend the time on Payload itself: its config, its data model, its lifecycle and its three APIs.

**The project: Release Room.** A small music-release site. Editors add releases (title, slug, cover art, release date, a track list, a status), upload media, and edit one settings document for the site. The public frontend lists published releases. Along the way you add roles, a slug hook, a webhook that fires on publish, drafts, live preview, two languages, a small plugin of your own, a background job and tests.

| Collection or global | What it holds | Chapter |
| --- | --- | --- |
| `users` | Editors and admins who log in | 2, 7, 10 |
| `media` | Uploaded images (cover art) | 11 |
| `artists` | Artist name and bio | 4 |
| `releases` | The main content, with tracks | 4, 8, 13 |
| `site-settings` (global) | Site name and nav links | 5 |

**How each chapter works.** A short explanation, the code you add to Release Room, a link to the official docs page for that topic, and two or three exercises. Every docs link points at payloadcms.com and was opened while writing this guide. The code was checked against the documentation source in the Payload repository at tag `v3.96.0`; it was not run end to end, so treat a type error as a sign to check the linked page.

**What you need.** Node.js `^22.23.5`, `^24.22.3` or `>=26.13.1`, pnpm (Payload's preferred package manager; yarn 1 is not supported), and either a MongoDB or a Postgres database. A local Docker container is fine for both. Source: [Installation](https://payloadcms.com/docs/getting-started/installation).

## Chapter 1: How Payload 3 fits inside Next.js

Payload 3 is not a separate server: it installs into your Next.js `app` folder, and its admin panel, REST API and GraphQL API are ordinary Next.js pages and route handlers. Your frontend and the CMS share one process, one deploy and one config.

Three packages do the work:

- **`payload`** is the core. The docs call it "an ORM with superpowers": it holds every operation (`find`, `create`, `update`, `delete`, `login` and so on) and runs access control, hooks and validation for each one. It exposes the **Local API**, which talks to the database with no HTTP layer.
- **`@payloadcms/next`** is the HTTP layer and the admin panel. It provides the page component behind `/admin` and the route handlers behind `/api` and `/api/graphql`, plus the `withPayload` wrapper for `next.config`.
- **A database adapter**, for example `@payloadcms/db-mongodb` or `@payloadcms/db-postgres`. You use exactly one per project.

Optional packages add rich text (`@payloadcms/richtext-lexical`), image resizing (`sharp`) and GraphQL (`graphql`). The docs ask you to keep every official `@payloadcms/*` package on the same version as `payload`, because they are released in sync.

**The route groups.** Payload's files live in an `app/(payload)` route group, separate from your own `app/(frontend)` group. The `(payload)` group has its own `layout.tsx`, which owns the `<html>` tag for the admin, so the two sides never share layouts or CSS.

```plaintext
app/
├─ (frontend)/            your site: layout.tsx, page.tsx, ...
├─ (payload)/
│  ├─ admin/[[...segments]]/page.tsx   the admin panel
│  ├─ api/[...slug]/route.ts           REST API
│  ├─ api/graphql/route.ts             GraphQL API
│  ├─ api/graphql-playground/route.ts
│  ├─ custom.scss
│  └─ layout.tsx
```

**How a request flows.** A browser or another site calls `/api/releases`; the route handler hands it to `payload`, which checks access, runs hooks and queries the database through the adapter. A React Server Component in `(frontend)` skips HTTP and calls `payload.find()` directly. Both paths run the same operation, so the same access rules and hooks apply (with one difference about access, covered in Chapter 9).

**Why this matters for you.** Because Payload is a library inside Next.js, a Payload app is mostly TypeScript you already know: config objects, async functions and React components. The main new ideas are the config shape and the document lifecycle.

Docs: [What is Payload?](https://payloadcms.com/docs/getting-started/what-is-payload), [Concepts](https://payloadcms.com/docs/getting-started/concepts), [Admin panel project structure](https://payloadcms.com/docs/admin/overview)

**Exercises**

1. In your own words, write which package you would look in for (a) the `/admin` page, (b) the `find` operation, (c) the SQL or Mongo query.
2. Read the Concepts page and list the nine concepts it names. Tick each one off as you reach its chapter here.

## Chapter 2: Create the project and tour the folders

One command scaffolds a working Payload app; pick the **blank** template and **MongoDB** for now (Chapter 6 shows the Postgres switch).

```bash
npx create-payload-app
# follow the prompts: project name release-room, template blank, database MongoDB
cd release-room
cp .env.example .env
```

The blank template's `.env.example` has two variables. Point `DATABASE_URL` at your database and set `PAYLOAD_SECRET` to a long random string (Payload uses it for hashing and signing).

```bash
DATABASE_URL=mongodb://127.0.0.1/release-room
PAYLOAD_SECRET=change-me-to-a-long-random-string
```

No local MongoDB? The template ships a `docker-compose.yml` with a `mongo` service (and a commented-out `postgres` one). Then run:

```bash
pnpm install
pnpm dev
```

Open `http://localhost:3000/admin`. Payload asks you to create the first user; that user lives in the `users` collection.

**What the blank template gave you (v3.96.0):**

| Path | What it is |
| --- | --- |
| `src/payload.config.ts` | The Payload config: database, collections, editor, secret |
| `src/collections/Users.ts` | An auth-enabled collection (`auth: true`) used to log in to the admin |
| `src/collections/Media.ts` | An upload-enabled collection (`upload: true`) with a required `alt` field |
| `src/app/(payload)/...` | Admin page and API route handlers; you rarely touch these |
| `src/app/(payload)/admin/importMap.js` | Auto-generated map of custom admin components; never edit by hand |
| `src/app/(frontend)/page.tsx` | A sample page that calls the Local API |
| `src/app/my-route/route.ts` | A sample custom route handler that calls `getPayload` |
| `src/payload-types.ts` | Generated TypeScript types for your collections |
| `next.config.ts` | Wrapped in `withPayload(...)` |
| `tsconfig.json` | Has a `@payload-config` path alias pointing at the config |

**Useful scripts** from the template's `package.json`:

- `pnpm generate:types` runs `payload generate:types` and rewrites `payload-types.ts` from your config. Run it after every schema change.
- `pnpm generate:importmap` rebuilds the admin import map after you add custom components (Chapter 12).
- `pnpm payload` runs the Payload CLI, used for migrations in Chapter 17.
- `pnpm test` runs the Vitest integration tests and Playwright end-to-end tests (Chapter 19).

If you add Payload to an existing Next.js app instead, the docs give a manual route: install `payload` and `@payloadcms/next`, copy the `(payload)` folder from the blank template, wrap `next.config` in `withPayload`, create `payload.config.ts` and add the `@payload-config` path. Your `next.config` must be ESM (`"type": "module"` or a `.mjs` file) because Payload is fully ESM.

Docs: [Installation](https://payloadcms.com/docs/getting-started/installation), [Generating types](https://payloadcms.com/docs/typescript/generating-types)

**Exercises**

1. Log in, create one Media item, then open `http://localhost:3000/api/media`. Note the shape of the JSON (`docs`, `totalDocs`, `page` and so on).
2. Open `src/app/(frontend)/page.tsx` and find the line that reads the logged-in user. What does `payload.auth({ headers })` return when you are logged out?
3. Add `"type": "module"` to a throwaway Next.js app and repeat the manual install steps, to see what the CLI did for you.

## Chapter 3: The Payload config

Everything in Payload comes from one typed object passed to `buildConfig()` in `payload.config.ts`: the database, collections, globals, auth, admin options, plugins and more. Only two options are required: `db` and `secret`.

Here is the blank template's config, which you will grow through the tutorial:

```ts
// src/payload.config.ts
import { mongooseAdapter } from '@payloadcms/db-mongodb'
import { lexicalEditor } from '@payloadcms/richtext-lexical'
import path from 'path'
import { buildConfig } from 'payload'
import { fileURLToPath } from 'url'
import sharp from 'sharp'

import { Users } from './collections/Users'
import { Media } from './collections/Media'

const filename = fileURLToPath(import.meta.url)
const dirname = path.dirname(filename)

export default buildConfig({
  admin: {
    user: Users.slug, // which auth collection can log in to /admin
    importMap: {
      baseDir: path.resolve(dirname),
    },
  },
  collections: [Users, Media],
  editor: lexicalEditor(), // default editor for richText fields
  secret: process.env.PAYLOAD_SECRET || '',
  typescript: {
    outputFile: path.resolve(dirname, 'payload-types.ts'),
  },
  db: mongooseAdapter({
    url: process.env.DATABASE_URL || '',
  }),
  sharp, // enables image resizing and cropping for uploads
  plugins: [],
})
```

**Options you will meet in this tutorial.** The config page lists about 35; these are the ones Release Room uses.

| Option | What it does | Chapter |
| --- | --- | --- |
| `db` (required) | The database adapter | 6 |
| `secret` (required) | Secret for hashing and signing | 2 |
| `collections` / `globals` | Your data model | 4, 5 |
| `editor` | Rich text editor for `richText` fields | 4 |
| `admin` | Admin panel options, custom components, live preview | 12, 14 |
| `serverURL` | Absolute URL of the app, protocol and host only | 14 |
| `cors` / `csrf` | Allowed origins for API calls and cookie auth | 10 |
| `localization` | Content locales | 15 |
| `plugins` | Functions that transform the config | 16 |
| `jobs` | Background tasks and queues | 18 |
| `endpoints` | Custom REST routes | 9 |
| `onInit` | Runs once after Payload starts, receives the Payload instance | 3 |
| `typescript` | Where generated types go | 2 |

**Where the CLI finds your config.** Payload looks in the working directory, then in `tsconfig.json`'s `rootDir` (development) or `outDir` (production), then `dist`. To skip detection, set `PAYLOAD_CONFIG_PATH`.

**A note for v4.** The `typescript.strictDraftTypes` option is off by default in 3.x; the docs say it becomes the default behaviour in 4.0. Turn it on early if you want a smaller jump later.

Add an `onInit` hook now so you can see when Payload boots:

```ts
export default buildConfig({
  // ...everything above
  onInit: async (payload) => {
    payload.logger.info('Release Room is up')
  },
})
```

**A pattern worth adopting.** Keep each collection and global in its own file under `src/collections` and `src/globals`, and keep shared access functions and hooks in `src/access` and `src/hooks`. The docs recommend separate files for collections and globals.

Docs: [The Payload config](https://payloadcms.com/docs/configuration/overview), [Environment variables](https://payloadcms.com/docs/configuration/environment-vars)

**Exercises**

1. Add `onInit` and confirm the log line in your terminal on `pnpm dev`.
2. Set `defaultDepth: 1` in the config. After Chapter 4, compare `/api/releases` with and without `?depth=0`.
3. Find the `telemetry` option on the config page and decide whether you want it on.

## Chapter 4: Collections and fields

A collection is a set of documents that share a schema, and its `fields` array is that schema: from it Payload builds the database shape, the three APIs, the admin form and your TypeScript types. You write the fields once and get all four.

**Field families.** Payload groups its field types three ways:

| Family | Stores data? | Types |
| --- | --- | --- |
| Data | Yes | array, blocks, checkbox, code, date, email, group, json, number, point, radio, relationship, richText, select, tabs (named), text, textarea, upload |
| Presentational | No, only lays out the form | collapsible, row, tabs (unnamed), group (unnamed), ui |
| Virtual | No, computed on read | join; or any field with `virtual: true` or `virtual: 'relation.field'` |

**Step 1: Artists.** Create `src/collections/Artists.ts`:

```ts
import type { CollectionConfig } from 'payload'

export const Artists: CollectionConfig = {
  slug: 'artists',
  admin: {
    useAsTitle: 'name',
  },
  fields: [
    { name: 'name', type: 'text', required: true },
    { name: 'bio', type: 'textarea' },
    {
      // virtual: lists the releases whose `artist` points here
      name: 'releases',
      type: 'join',
      collection: 'releases',
      on: 'artist',
    },
  ],
}
```

**Step 2: Releases.** Create `src/collections/Releases.ts`. It uses most of the common field types:

```ts
import type { CollectionConfig } from 'payload'

export const Releases: CollectionConfig = {
  slug: 'releases',
  admin: {
    useAsTitle: 'title',
    defaultColumns: ['title', 'artist', 'type', 'releaseDate'],
  },
  fields: [
    { name: 'title', type: 'text', required: true },
    {
      name: 'slug',
      type: 'text',
      unique: true,
      index: true,
      admin: { position: 'sidebar' },
    },
    {
      name: 'artist',
      type: 'relationship',
      relationTo: 'artists',
      required: true,
    },
    {
      name: 'type',
      type: 'select',
      defaultValue: 'single',
      options: [
        { label: 'Single', value: 'single' },
        { label: 'EP', value: 'ep' },
        { label: 'Album', value: 'album' },
      ],
    },
    {
      name: 'releaseDate',
      type: 'date',
      admin: { date: { pickerAppearance: 'dayOnly' } },
    },
    { name: 'cover', type: 'upload', relationTo: 'media' },
    {
      name: 'tracks',
      type: 'array',
      minRows: 1,
      fields: [
        { name: 'title', type: 'text', required: true },
        {
          name: 'duration',
          type: 'text',
          // custom validation: return true or an error message
          validate: (value) =>
            !value || /^\d+:\d{2}$/.test(value) || 'Use m:ss, for example 3:42',
        },
      ],
    },
    { name: 'description', type: 'richText' },
  ],
}
```

Register both in the config and regenerate types:

```ts
collections: [Users, Media, Artists, Releases],
```

```bash
pnpm generate:types
```

**What you just got for free:** list and edit views in `/admin`; `GET/POST /api/releases` and `GET/PATCH/DELETE /api/releases/:id`; GraphQL queries and mutations; a `Release` interface in `payload-types.ts`; validation that runs both in the browser form and on the server.

**Field options to know.** Every data field takes `name`, `required`, `defaultValue`, `validate`, `unique`, `index`, `localized`, `hidden`, `access`, `hooks` and `admin`. In `admin`, `position: 'sidebar'` moves a field to the sidebar and `condition: (data, siblingData) => boolean` shows a field only when it returns true.

**Relationships vs joins.** The relationship lives on `releases.artist` and is stored. The join on `artists.releases` is not stored; Payload looks it up when you read an artist at depth 1 or more and returns `{ docs, hasNextPage }`. Use `hasMany: true` on a relationship for many-to-many, and `relationTo: ['a', 'b']` for a polymorphic one.

**Blocks** are the field for page-builder layouts: an array where each row picks a block type with its own fields. Release Room does not need them, but they are worth reading about before you build marketing pages.

Docs: [Collections](https://payloadcms.com/docs/configuration/collections), [Fields overview](https://payloadcms.com/docs/fields/overview), [Relationship](https://payloadcms.com/docs/fields/relationship), [Join](https://payloadcms.com/docs/fields/join), [Array](https://payloadcms.com/docs/fields/array), [Blocks](https://payloadcms.com/docs/fields/blocks), [Select](https://payloadcms.com/docs/fields/select), [Date](https://payloadcms.com/docs/fields/date), [Upload field](https://payloadcms.com/docs/fields/upload)

**Exercises**

1. Create an artist and two releases. Open the artist in the admin and find the joined releases.
2. Add a `featured` checkbox and use `admin.condition` to show a `featuredNote` textarea only when it is ticked.
3. Wrap `type` and `releaseDate` in a `row` field so they sit side by side. Check that the API response shape does not change.
4. Call `/api/artists?depth=0` and `?depth=1` and compare the `releases` key.

## Chapter 5: Globals

A global is a collection with exactly one document: use it for site settings, a header, a footer or a banner. It takes the same fields, access, hooks and admin options as a collection, but its config type is `GlobalConfig` and you read it by slug, not by ID.

Create `src/globals/SiteSettings.ts`:

```ts
import type { GlobalConfig } from 'payload'

export const SiteSettings: GlobalConfig = {
  slug: 'site-settings',
  access: {
    read: () => true, // the public site needs to read this
  },
  fields: [
    { name: 'siteName', type: 'text', required: true, defaultValue: 'Release Room' },
    { name: 'tagline', type: 'text' },
    {
      name: 'nav',
      type: 'array',
      maxRows: 6,
      fields: [
        { name: 'label', type: 'text', required: true },
        { name: 'url', type: 'text', required: true },
      ],
    },
  ],
}
```

Register it with `globals: [SiteSettings]` in the config, then regenerate types. It shows up in the admin nav as a single edit screen, not a list.

**Reading it.** In a server component, use the Local API:

```ts
const settings = await payload.findGlobal({ slug: 'site-settings' })
```

Over REST it lives at `GET /api/globals/site-settings` (and `POST` to update). The Local API also has `payload.updateGlobal({ slug, data })`.

**When to pick a global vs a collection.** The docs' rule of thumb: if a collection would only ever hold one document, use a global; if you have several globals with the same shape, use a collection.

Docs: [Globals](https://payloadcms.com/docs/configuration/globals), [Local API: globals](https://payloadcms.com/docs/local-api/overview)

**Exercises**

1. Render `siteName` and `nav` in `src/app/(frontend)/layout.tsx` using `findGlobal`.
2. Add a `footer` global with a `copyright` text field and render it.
3. Call `/api/globals/site-settings` while logged out, then remove `access.read` and call it again. What changed?

## Chapter 6: Database adapters (MongoDB and Postgres)

Payload talks to the database only through one adapter, so the same collection config runs on MongoDB, Postgres or SQLite. The choice changes how data is stored and whether you need migrations, not how you write collections.

|  | MongoDB (`@payloadcms/db-mongodb`) | Postgres (`@payloadcms/db-postgres`) |
| --- | --- | --- |
| Config | `mongooseAdapter({ url })` | `postgresAdapter({ pool: { connectionString } })` |
| Under the hood | Mongoose | Drizzle ORM and `node-postgres` |
| Storage | One Mongo document per Payload document, close to your field schema | Tables; arrays, blocks, relationships and locales get their own tables (`_rels`, `_locales`, `_v` suffixes) |
| Schema changes | No DDL to keep in sync | Development: Drizzle `push` syncs automatically. Production: migrations |
| Direct access | `payload.db.collections[slug]` (Mongoose models) | `payload.db.drizzle` (after `payload generate:db-schema` for types) |
| Docs suggest it when | Lots of arrays, blocks, localization; you want simplicity | Flat, stable data; you want integrity enforced by the database |

Other adapters exist: `@payloadcms/db-sqlite` and `@payloadcms/db-vercel-postgres`. The only feature the docs list as missing on SQLite is the point field.

**Try Postgres on Release Room.** Install the adapter, start a Postgres container (uncomment the `postgres` service in `docker-compose.yml`), and swap one line:

```bash
pnpm remove @payloadcms/db-mongodb
pnpm add @payloadcms/db-postgres
```

```ts
import { postgresAdapter } from '@payloadcms/db-postgres'

export default buildConfig({
  // ...
  db: postgresAdapter({
    pool: {
      connectionString: process.env.DATABASE_URL,
    },
  }),
})
```

```bash
DATABASE_URL=postgres://postgres:postgres@127.0.0.1:5432/release-room
```

Run `pnpm dev`. In development, `push` creates the tables for you and warns before a change that loses data. The docs say not to mix `push` with running `migrate` commands against the same database; Chapter 17 covers the switch to migrations.

**Dropping to the ORM.** Most of the time the Local API is enough. When you need a raw query, Postgres exposes Drizzle:

```ts
import { eq } from '@payloadcms/db-postgres/drizzle'
import { releases } from './payload-generated-schema'

const rows = await payload.db.drizzle
  .select()
  .from(releases)
  .where(eq(releases.slug, 'night-drive'))
```

Raw queries skip access control, hooks and validation, so keep them for reporting or one-off scripts.

**Transactions.** Payload wraps each data-changing operation in a transaction by default on Postgres, and on MongoDB when it is connected to a replica set (SQLite transactions are off by default). Nested Local API calls in hooks join that transaction only when you pass `req` to them. Chapter 8 shows how.

Docs: [Database overview](https://payloadcms.com/docs/database/overview), [MongoDB](https://payloadcms.com/docs/database/mongodb), [Postgres](https://payloadcms.com/docs/database/postgres), [SQLite](https://payloadcms.com/docs/database/sqlite), [Transactions](https://payloadcms.com/docs/database/transactions), [Indexes](https://payloadcms.com/docs/database/indexes)

**Exercises**

1. Run Release Room on both adapters. In Postgres, list the tables and find where `tracks` rows are stored.
2. Run `pnpm payload generate:db-schema` and read the generated file.
3. Decide which adapter fits the project you work on now, using the table above, and write one sentence on why.

## Chapter 7: Access control

Access control is a set of functions, one per operation, that return `true`, `false` or (for collection reads, updates and deletes) a query that limits which documents match. Payload runs them before every operation, and the admin panel hides what a user cannot do.

**The default.** With no `access` set, Payload allows an operation only when a user is logged in: `({ req: { user } }) => Boolean(user)`. So a new collection is private until you open it.

**The Local API skips access by default.** `payload.find()` on the server runs with `overrideAccess: true` unless you pass `overrideAccess: false` and a `user`. This is the most common surprise; Chapter 9 comes back to it.

**Step 1: add roles to users.**

```ts
// src/collections/Users.ts
import type { CollectionConfig } from 'payload'
import { isAdmin, isAdminFieldLevel } from '../access/roles'

export const Users: CollectionConfig = {
  slug: 'users',
  auth: true,
  admin: { useAsTitle: 'email' },
  access: {
    create: isAdmin,
    delete: isAdmin,
  },
  fields: [
    {
      name: 'role',
      type: 'select',
      required: true,
      defaultValue: 'editor',
      saveToJWT: true, // put the role in the token so access checks need no lookup
      options: ['admin', 'editor'],
      access: {
        update: isAdminFieldLevel, // editors cannot promote themselves
      },
    },
  ],
}
```

**Step 2: write reusable access functions.**

```ts
// src/access/roles.ts
import type { Access, FieldAccess } from 'payload'

export const isAdmin: Access = ({ req: { user } }) => user?.role === 'admin'

export const isAdminFieldLevel: FieldAccess = ({ req: { user } }) =>
  user?.role === 'admin'

export const isLoggedIn: Access = ({ req: { user } }) => Boolean(user)

// anyone can read; we narrow this to published releases in Chapter 13
export const anyone: Access = () => true
```

**Step 3: apply them to Releases and Artists.**

```ts
access: {
  read: anyone,
  create: isLoggedIn,
  update: isLoggedIn,
  delete: isAdmin,
},
```

**Returning a query.** A collection `read`, `update` or `delete` function can return a `where` object instead of a boolean. Payload adds it to the query, so users only ever see matching documents. For example, editors can update only releases they created (assuming a `createdBy` relationship field):

```ts
export const adminOrOwner: Access = ({ req: { user } }) => {
  if (!user) return false
  if (user.role === 'admin') return true
  return { createdBy: { equals: user.id } }
}
```

Field-level access cannot return a query; it is booleans only. When the admin panel asks "what can this user do?" (the access operation), Payload calls your functions without `id`, `data` or `doc`, and treats a returned query as no access. Check those arguments exist before you use them.

**Operations you can control:** `create`, `read`, `update`, `delete` on collections; `admin` (can this user open the admin panel), `unlock`, and `readVersions` when versions are on. Globals take `read`, `update` and `readVersions`.

Docs: [Access control overview](https://payloadcms.com/docs/access-control/overview), [Collection access](https://payloadcms.com/docs/access-control/collections), [Global access](https://payloadcms.com/docs/access-control/globals), [Field access](https://payloadcms.com/docs/access-control/fields)

**Exercises**

1. Create an editor user. Log in as them and confirm you cannot delete a release or change your own role.
2. Add `access.admin` to Users so only admins and editors can open `/admin`, then create a third role, `viewer`, that cannot.
3. Add a `createdBy` field filled by a hook (after Chapter 8) and switch `update` to `adminOrOwner`.

## Chapter 8: Hooks

Hooks are functions Payload calls at fixed points in a document's life, on collections, globals, single fields or the whole app. They are where ingest clean-up, derived fields, webhooks and syncing to other systems belong.

**The order for a create or update** (collection level):

1. `beforeOperation` sees the raw arguments.
2. `beforeValidate` lets you fill or format data before server-side validation.
3. Validation and `beforeChange` run next; `beforeChange` can still reshape the data to save.
4. The adapter writes to the database.
5. `afterChange` gets the saved `doc` and the `previousDoc`.
6. `afterRead` shapes the doc for the response.
7. `afterOperation` sees the final result.

Reads run `beforeOperation`, `beforeRead`, `afterRead`, `afterOperation`; deletes add `beforeDelete` and `afterDelete`. Auth collections get `beforeLogin`, `afterLogin`, `afterLogout`, `afterMe`, `afterRefresh` and `afterForgotPassword`. Root hooks on the config are `afterError`, `afterInit` and `afterHotReload`.

**Field hook: auto-fill the slug.** Field hooks receive `value`, `data`, `siblingData`, `operation`, `req` and more, and return the field's new value.

```ts
// src/hooks/formatSlug.ts
import type { FieldHook } from 'payload'

const slugify = (input: string) =>
  input
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/(^-|-$)/g, '')

export const formatSlug: FieldHook = ({ value, data }) => {
  if (typeof value === 'string' && value.length > 0) return slugify(value)
  if (typeof data?.title === 'string') return slugify(data.title)
  return value
}
```

```ts
// in Releases.ts, the slug field
{
  name: 'slug',
  type: 'text',
  unique: true,
  index: true,
  admin: { position: 'sidebar' },
  hooks: { beforeValidate: [formatSlug] },
},
```

**Collection hook: record who created it.**

```ts
// src/hooks/setCreatedBy.ts
import type { CollectionBeforeChangeHook } from 'payload'

export const setCreatedBy: CollectionBeforeChangeHook = ({ data, operation, req }) => {
  if (operation === 'create' && req.user) {
    return { ...data, createdBy: req.user.id }
  }
  return data
}
```

Add a `createdBy` relationship field to Releases (`relationTo: 'users'`, `admin: { readOnly: true }`) and register the hook with `hooks: { beforeChange: [setCreatedBy] }`.

**Collection hook: a webhook when a release changes.** This one is fire-and-forget: it returns nothing, so Payload does not wait for it.

```ts
// src/hooks/notifyWebhook.ts
import type { CollectionAfterChangeHook } from 'payload'
import type { Release } from '@/payload-types'

export const notifyWebhook: CollectionAfterChangeHook<Release> = ({ doc, operation, req }) => {
  const url = process.env.RELEASE_WEBHOOK_URL
  if (!url) return

  void fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ event: operation, id: doc.id, slug: doc.slug }),
  }).catch((err) => req.payload.logger.error(err))
}
```

A fire-and-forget call is lost if the server stops, and nothing retries it. Chapter 18 moves this into the jobs queue, which is what the docs recommend for long-running side effects.

**Four rules that save hours:**

- **Return the data.** `beforeValidate`, `beforeChange` and field hooks must return the (possibly changed) value; returning nothing from a field hook clears the field.
- **Pass `req` to nested calls.** `await req.payload.create({ req, collection, data })` joins the current transaction, so a failure rolls both back.
- **Don't update your own collection in `afterChange` without a guard.** It triggers the hook again, forever. Pass `context: { skipHook: true }` on the inner call and return early when `context.skipHook` is set.
- **Hooks are server-only.** They never run in the browser, so you can use secrets and Node APIs.

**Async matters.** If a hook returns a Promise (any `async` function does), Payload awaits it before moving on, and hooks at the same stage run in series. Keep slow network calls out of awaited hooks.

Docs: [Hooks overview](https://payloadcms.com/docs/hooks/overview), [Collection hooks](https://payloadcms.com/docs/hooks/collections), [Field hooks](https://payloadcms.com/docs/hooks/fields), [Global hooks](https://payloadcms.com/docs/hooks/globals), [Hook context](https://payloadcms.com/docs/hooks/context)

**Exercises**

1. Point `RELEASE_WEBHOOK_URL` at a request bin and save a release. Check the payload that arrives.
2. Add a field-level `afterRead` hook that returns a virtual `trackCount` (a field with `virtual: true`).
3. Write an `afterChange` hook on Releases that updates the same release, see the loop, then fix it with `context`.

## Chapter 9: Local API, REST and GraphQL

Every operation is available three ways, and all three share one query language (`where`, `sort`, `limit`, `page`, `depth`, `select`). Use the Local API inside your Next.js app and scripts; use REST or GraphQL for anything outside the process, such as another site or a mobile app.

|  | Local API | REST | GraphQL |
| --- | --- | --- | --- |
| Where it runs | Server only: RSCs, route handlers, server functions, hooks, scripts | Any HTTP client | Any GraphQL client |
| Entry point | `getPayload({ config })` or `req.payload` | `/api/{collection-slug}`, `/api/globals/{slug}` | `/api/graphql`, playground at `/api/graphql-playground` |
| Access control | Skipped unless `overrideAccess: false` and `user` | Always applied | Always applied |
| File uploads | Yes (`filePath` or `file`) | Yes | No, REST only |
| Types | Generated types, inferred | Your own, or `@payloadcms/sdk` (beta) | From the schema |

**Local API in a server component.** The public list of releases:

```tsx
// src/app/(frontend)/releases/page.tsx
import config from '@payload-config'
import { getPayload } from 'payload'

export default async function ReleasesPage() {
  const payload = await getPayload({ config })

  const { docs } = await payload.find({
    collection: 'releases',
    where: { type: { not_equals: 'single' } },
    sort: '-releaseDate',
    limit: 20,
    depth: 1, // populate artist and cover
    overrideAccess: false, // apply the same rules as the public API
  })

  return (
    <ul>
      {docs.map((r) => (
        <li key={r.id}>
          {r.title} by {typeof r.artist === 'object' ? r.artist.name : ''}
        </li>
      ))}
    </ul>
  )
}
```

Passing `overrideAccess: false` without a `user` makes the query run as a logged-out visitor. That is the safe default for public pages; leave it out only when you mean "server knows best".

**`depth` controls population.** At `depth: 0`, `artist` is an ID; at `depth: 1` it is the artist document. Generated types reflect both, which is why the code checks `typeof r.artist === 'object'`.

**REST.** The same query over HTTP, built with `qs-esm` as the docs recommend:

```ts
import { stringify } from 'qs-esm'
import type { Where } from 'payload'

const where: Where = { type: { not_equals: 'single' } }
const query = stringify({ where, sort: '-releaseDate', limit: 20 }, { addQueryPrefix: true })
const res = await fetch(`http://localhost:3000/api/releases${query}`)
const { docs, totalDocs, hasNextPage } = await res.json()
```

**GraphQL.** For a collection with slug `releases`, Payload generates queries such as `Releases` (find), `Release` (by ID) and `countReleases`, and mutations `createRelease`, `updateRelease` and `deleteRelease`. Install `graphql` to use it.

```graphql
query {
  Releases(where: { type: { not_equals: single } }, sort: "-releaseDate") {
    docs { id title slug }
    totalDocs
  }
}
```

**Custom endpoints.** Add your own REST routes on the config, a collection or a global. They are not authenticated by default; check `req.user` yourself.

```ts
// in Releases.ts
endpoints: [
  {
    path: '/by-slug/:slug',
    method: 'get',
    handler: async (req) => {
      const { docs } = await req.payload.find({
        collection: 'releases',
        where: { slug: { equals: req.routeParams?.slug } },
        limit: 1,
        overrideAccess: false,
        user: req.user,
      })
      if (!docs[0]) return Response.json({ error: 'not found' }, { status: 404 })
      return Response.json(docs[0])
    },
  },
],
```

This answers at `/api/releases/by-slug/night-drive`.

**Scripts.** For seeding or one-off jobs, import the config, call `getPayload`, and run the file with `payload run src/seed.ts`. Payload is ESM-only, so write scripts as ESM.

**From client components.** The Local API cannot run in the browser. Call it from a Next.js server function (`'use server'`), or call REST. Payload also ships ready-made `login`, `logout` and `refresh` server functions.

Docs: [Local API](https://payloadcms.com/docs/local-api/overview), [Local API access control](https://payloadcms.com/docs/local-api/access-control), [Outside Next.js](https://payloadcms.com/docs/local-api/outside-nextjs), [Server functions](https://payloadcms.com/docs/local-api/server-functions), [REST API](https://payloadcms.com/docs/rest-api/overview), [GraphQL](https://payloadcms.com/docs/graphql/overview), [Queries](https://payloadcms.com/docs/queries/overview), [Depth](https://payloadcms.com/docs/queries/depth), [Select](https://payloadcms.com/docs/queries/select)

**Exercises**

1. Build `src/app/(frontend)/releases/[slug]/page.tsx` that loads one release by slug with the Local API.
2. Use `select: { title: true, slug: true }` on the list query and compare the response size.
3. Write `src/seed.ts` that creates two artists and five releases, and run it with `payload run`.
4. Run the GraphQL query above in the playground.

## Chapter 10: Authentication

Any collection becomes a user collection when you set `auth`; Payload then adds `email`, `hash` and `salt` fields and the operations `login`, `logout`, `me`, `refresh`, `forgotPassword`, `resetPassword`, `verify` and `unlock`. The collection named in `admin.user` is the one that can log in to `/admin`; other auth collections are for your own apps.

**How a request is identified.** Payload checks, in order of what the request carries:

- **HTTP-only cookie**, set automatically by REST and GraphQL login. This is what the admin panel and your same-origin frontend use.
- **JWT** in the header `Authorization: JWT <token>`, using the `token` returned by login. Good for mobile apps and other servers.
- **API key** in the header `Authorization: <collection-slug> API-Key <key>`, for collections with `useAPIKey: true`.
- **Custom strategies**, your own `authenticate({ headers, payload })` function that returns a user, for SSO or signed requests.

All four give you the same `req.user`, so access control works the same for each.

**Tune the users collection:**

```ts
export const Users: CollectionConfig = {
  slug: 'users',
  auth: {
    tokenExpiration: 60 * 60 * 8, // seconds
    maxLoginAttempts: 5,
    lockTime: 10 * 60 * 1000, // milliseconds
  },
  // ...access and fields from Chapter 7
}
```

In 3.96.0, `useSessions` is on by default, which lets Payload revoke logins. Setting it to `false` gives stateless JWTs that stay valid until they expire, even after a password change.

**A machine user for ingest.** If another system pushes releases into Release Room, give it its own auth collection that logs in only with an API key:

```ts
// src/collections/ApiClients.ts
import type { CollectionConfig } from 'payload'
import { isAdmin } from '../access/roles'

export const ApiClients: CollectionConfig = {
  slug: 'api-clients',
  auth: {
    useAPIKey: true,
    disableLocalStrategy: true, // no email and password
  },
  access: { create: isAdmin, read: isAdmin, update: isAdmin, delete: isAdmin },
  fields: [{ name: 'name', type: 'text', required: true }],
}
```

An admin creates a client, enables its API key in the admin panel, and the other system calls:

```ts
await fetch('https://releaseroom.example/api/releases', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    Authorization: `api-clients API-Key ${process.env.RELEASE_ROOM_API_KEY}`,
  },
  body: JSON.stringify({ title: 'Night Drive', artist: artistId, tracks: [{ title: 'Night Drive' }] }),
})
```

Your access functions now see `req.user.collection === 'api-clients'`, so you can allow ingest without giving the client a role in `users`.

**Login from your own frontend.** `POST /api/users/login` with `{ email, password }` returns `{ user, token, exp }` and sets the cookie. In a server component, `payload.auth({ headers })` returns the current user from the incoming cookie or header, as the blank template's home page shows.

**Cookies and CSRF.** When a frontend on another domain uses cookie auth, list it in the config's `csrf` array (and `cors` for cross-origin calls). `serverURL` is added to `csrf` automatically.

```ts
export default buildConfig({
  serverURL: 'https://cms.releaseroom.example',
  csrf: ['https://releaseroom.example'],
  cors: ['https://releaseroom.example'],
  // ...
})
```

**Email flows.** `verify: true` and `forgotPassword` send email, so they need an email adapter in the config's `email` option. Without one, Payload logs a warning at startup and on every send attempt. In development, `nodemailerAdapter()` with no arguments uses the ethereal.email test service.

Docs: [Authentication overview](https://payloadcms.com/docs/authentication/overview), [Operations](https://payloadcms.com/docs/authentication/operations), [Cookies and CSRF](https://payloadcms.com/docs/authentication/cookies), [JWT](https://payloadcms.com/docs/authentication/jwt), [API keys](https://payloadcms.com/docs/authentication/api-keys), [Custom strategies](https://payloadcms.com/docs/authentication/custom-strategies), [Email](https://payloadcms.com/docs/email/overview)

**Exercises**

1. Log in with `curl` against `/api/users/login`, then call `/api/users/me` with `Authorization: JWT <token>`.
2. Create an `api-clients` document, enable its key, and create a release with it. Then make `releases.create` allow `api-clients` users and editors only.
3. Add `loginWithUsername` to a test collection and log in with a username.

## Chapter 11: Uploads and media

Any collection with `upload` set stores files: Payload adds `filename`, `mimeType`, `filesize` (and `url`) fields, a file picker in the admin and multipart support in `create` and `update`. An `upload` field elsewhere (like `releases.cover`) points at it.

**Upgrade the Media collection** with image sizes, a thumbnail for the admin list, a type filter and public reads:

```ts
// src/collections/Media.ts
import type { CollectionConfig } from 'payload'

export const Media: CollectionConfig = {
  slug: 'media',
  access: {
    read: () => true,
  },
  upload: {
    staticDir: 'media', // local folder, used when no storage adapter is set
    mimeTypes: ['image/*'],
    adminThumbnail: 'thumbnail',
    imageSizes: [
      { name: 'thumbnail', width: 400, height: 400, position: 'centre' },
      { name: 'card', width: 800, height: 800, position: 'centre' },
      { name: 'hero', width: 1600, height: undefined, position: 'centre' }, // keeps aspect ratio
    ],
  },
  fields: [{ name: 'alt', type: 'text', required: true }],
}
```

Resizing needs `sharp` passed to the config (the blank template already does). With sizes defined, editors also get crop and focal-point tools; cropping runs before resizing. Turn them off with `crop: false` and `focalPoint: false`.

**Showing a cover on the frontend.** With `depth: 1`, `release.cover` is the media document, so `cover.sizes.card.url` gives you the 800px version. The blank template's `next.config.ts` already allows `next/image` to load `/api/media/file/**`.

**Uploading through the APIs.** GraphQL cannot upload. Over REST, send `multipart/form-data` with a `file` part and the other fields as JSON in a `_payload` part. With the Local API, pass `filePath` or `file` to `payload.create`, which is the easy way to import cover art in a seed or ingest script:

```ts
await payload.create({
  collection: 'media',
  data: { alt: 'Night Drive cover' },
  filePath: path.resolve(dirname, './seed/night-drive.jpg'),
})
```

**Production storage.** Local disk does not survive most serverless or container deploys. Official storage adapters move files to S3, Cloudflare R2, Vercel Blob, Azure, Google Cloud Storage or Uploadthing; each is a plugin that sets `disableLocalStorage` on the collections you list.

```ts
import { s3Storage } from '@payloadcms/storage-s3'

plugins: [
  s3Storage({
    enabled: Boolean(process.env.S3_BUCKET), // skip locally when no bucket is set
    collections: { media: true },
    bucket: process.env.S3_BUCKET || '',
    config: {
      credentials: {
        accessKeyId: process.env.S3_ACCESS_KEY_ID || '',
        secretAccessKey: process.env.S3_SECRET_ACCESS_KEY || '',
      },
      region: process.env.S3_REGION,
    },
  }),
],
```

On Vercel, server uploads are capped at 4.5 MB; the S3 adapter's `clientUploads: true` sends files straight from the browser instead (your bucket must allow CORS `PUT`).

Docs: [Uploads](https://payloadcms.com/docs/upload/overview), [Storage adapters](https://payloadcms.com/docs/upload/storage-adapters), [Upload field](https://payloadcms.com/docs/fields/upload)

**Exercises**

1. Upload a cover, set a focal point, and open each generated size URL.
2. Restrict `mimeTypes` to `image/jpeg` and `image/png` and try uploading a GIF.
3. Add an `audio-previews` upload collection for short MP3 clips and link it from each track row.

## Chapter 12: Customizing the admin panel

The admin panel is a Next.js app built from your config, so most changes are config, and the rest are your own React components plugged in by file path.

**Step 1: config-only polish.** These options alone make the Releases list pleasant to work in:

```ts
// src/collections/Releases.ts
admin: {
  useAsTitle: 'title',
  defaultColumns: ['title', 'artist', 'type', 'releaseDate', '_status'],
  listSearchableFields: ['title', 'slug'], // index these fields
  group: 'Catalog', // nav section; Artists can share it
  description: 'Albums, EPs and singles shown on the public site.',
},
```

And in `payload.config.ts`, `admin.meta.titleSuffix: ' - Release Room'` replaces the default "- Payload" in browser tabs.

**Step 2: understand component paths.** Components are never imported into the config, because the config must stay plain Node.js. You give a path string relative to `admin.importMap.baseDir` (the blank template sets it to `src`), with `#ExportName` for named exports. Payload writes every referenced component into `app/(payload)/admin/importMap.js`. It regenerates that file in dev; run `pnpm generate:importmap` yourself after adding a component if it does not show up, and never edit the file by hand.

Components are React Server Components by default and get `payload` and `i18n` as props. Add `'use client'` for interactivity; then use hooks from `@payloadcms/ui` (`useConfig`, `useDocumentInfo`, `useField` and others) instead of the server props.

**Step 3: a dashboard widget (server component).** Show how many releases are still drafts, right on the dashboard:

```tsx
// src/components/DraftCount.tsx
import type { Payload } from 'payload'

export default async function DraftCount({ payload }: { payload: Payload }) {
  const { totalDocs } = await payload.count({
    collection: 'releases',
    where: { _status: { equals: 'draft' } },
  })
  return <p>{totalDocs} release(s) waiting to be published.</p>
}
```

```ts
// payload.config.ts
admin: {
  components: {
    beforeDashboard: ['/components/DraftCount'],
    graphics: { Logo: '/components/Logo', Icon: '/components/Icon' },
  },
},
```

`_status` exists only once drafts are on (Chapter 13). Other root slots include `afterDashboard`, `beforeLogin`, `afterNavLinks`, `actions`, `header`, `providers` and `views`.

**Step 4: a custom list cell (client component).** Show track durations as `m:ss` in the list view. Field-level slots are `Field`, `Cell`, `Label`, `Description` and others under `admin.components` on the field:

```tsx
// src/components/DurationCell.tsx
'use client'
import type { DefaultCellComponentProps } from 'payload'

export const DurationCell: React.FC<DefaultCellComponentProps> = ({ cellData }) => {
  const s = Number(cellData) || 0
  return <span>{Math.floor(s / 60)}:{String(s % 60).padStart(2, '0')}</span>
}
```

Then on a number field: `admin: { components: { Cell: '/components/DurationCell#DurationCell' } }`. If you replace a field's `Field` component, you own its value: read and write it with `useField()`.

**Step 5: a whole custom view.** `admin.components.views.stats = { Component: '/components/StatsView#StatsView', path: '/stats' }` adds `/admin/stats`. Wrap the content in `DefaultTemplate` from `@payloadcms/next/templates` if you want the normal nav around it; the docs show the exact props it needs. Use `initPageResult.req.user` for access checks, and only pass the read-filtered `user` prop toward client components.

**Styling.** Put global admin CSS in `app/(payload)/custom.scss`, and use Payload's CSS variables (for example `--theme-elevation-500`) so dark mode keeps working. Payload's admin is styled with its own SCSS, not Tailwind. My suggestion (not from the docs): build admin components with `@payloadcms/ui` primitives and keep shadcn/ui for the public site, rather than pulling Tailwind into the admin.

Docs: [Admin overview](https://payloadcms.com/docs/admin/overview), [Custom components](https://payloadcms.com/docs/custom-components/overview), [Root components](https://payloadcms.com/docs/custom-components/root-components), [Custom views](https://payloadcms.com/docs/custom-components/custom-views), [React hooks](https://payloadcms.com/docs/admin/react-hooks), [Customizing CSS](https://payloadcms.com/docs/admin/customizing-css)

**Exercises**

1. Add your own Logo and Icon and check the login page and the nav.
2. Write a client `Description` component for `releaseDate` that warns when the date is in the past.
3. Build the `/admin/stats` view listing release counts per type, using `payload.count` in a server component.

## Chapter 13: Versions and drafts

Versions keep a history of every save. Drafts build on versions: editors can save unfinished work and publish when ready. Three levels exist:

| Setting | What editors get |
| --- | --- |
| `versions: true` | History and restore; every save is live |
| `versions: { drafts: true }` | Save draft vs Publish, a `_status` field, revert to published |
| `drafts: { autosave: true }` | Drafts saved while typing (default every 800 ms) |

**Turn on drafts for releases**, and lock unpublished releases away from the public. This is the read rule promised in Chapter 7:

```ts
// src/collections/Releases.ts
versions: {
  maxPerDoc: 50, // default is 100; 0 keeps everything
  drafts: {
    autosave: true,
    schedulePublish: true, // needs the jobs queue running (Chapter 18)
  },
},
access: {
  read: ({ req }) => {
    if (req.user) return true // staff see drafts
    return { _status: { equals: 'published' } } // public sees published only
  },
  // editors may only change unpublished releases; admins can publish
  update: ({ req: { user } }) => {
    if (!user) return false
    if (user.role === 'admin') return true
    return { _status: { equals: 'draft' } }
  },
  // ...create, delete as before
},
```

When `update` returns a `_status` constraint like this, the admin hides Publish and Unpublish for editors. If the collection already has documents from before drafts, they have no `_status` until re-saved; the docs suggest also allowing `{ _status: { exists: false } }` in the public read rule during that changeover.

**What changes in the database.** Payload adds a `_status` field (`draft` or `published`) and a versions store named `_releases_versions`. On Postgres that means new tables, so this is a schema change (Chapter 17).

**The `draft` flag is not the same as `_status`.** This trips people up, so read it twice:

- `draft: true` on a write skips required-field validation and, for updates, writes only to the versions store; the live document stays as it was.
- Publishing means sending `_status: 'published'` in the data.
- `draft: true` on a read returns the newest version, draft or not. It does not hide drafts; access control does that.

```ts
// Save work in progress without touching the live release
await payload.update({ collection: 'releases', id, data: { title: 'Night Drive (Deluxe)' }, draft: true })

// Publish
await payload.update({ collection: 'releases', id, data: { _status: 'published' } })

// Read the latest draft for a preview page
const preview = await payload.findByID({ collection: 'releases', id, draft: true })
```

Over REST the same flag is `?draft=true`. Version history has its own operations: `payload.findVersions`, `payload.findVersionByID` and `payload.restoreVersion` (and `/api/releases/versions` over REST), guarded by the collection's `readVersions` access.

**Scheduled publish** adds a date picker to the publish button. It works by creating a job, so nothing happens on the scheduled date unless something runs the jobs queue. Chapter 18 sets that up.

Docs: [Versions](https://payloadcms.com/docs/versions/overview), [Drafts](https://payloadcms.com/docs/versions/drafts), [Autosave](https://payloadcms.com/docs/versions/autosave)

**Exercises**

1. Publish a release, change its title as a draft, then fetch it with and without `draft: true` and compare.
2. Log in as an editor and confirm the Publish button is gone; then try `PATCH /api/releases/:id` with `_status: 'published'` as that editor.
3. Turn on `versions: true` (no drafts) for `site-settings` to keep an audit trail of changes.

## Chapter 14: Preview and live preview

Payload has two related features, and it helps to keep them apart:

- **Preview** (`admin.preview`) puts a button on the edit view that opens your frontend in a new tab. Combined with Next.js draft mode, editors see unpublished content there.
- **Live preview** (`admin.livePreview`) renders your frontend in an iframe beside the form. The admin sends `window.postMessage` events; your page refreshes on each save or autosave.

Because Release Room's frontend runs in the same Next.js app, both point at your own routes.

**Step 1: a preview route that turns on draft mode.** This follows the docs' "Draft Preview" recipe: it checks a shared secret, checks that a Payload user is logged in, then enables Next.js draft mode and redirects.

```ts
// src/app/(frontend)/preview/route.ts (shortened from the docs' example)
import { getPayload } from 'payload'
import config from '@payload-config'
import { draftMode } from 'next/headers'
import { redirect } from 'next/navigation'

export async function GET(req: Request) {
  const { searchParams } = new URL(req.url)
  const path = searchParams.get('path')
  if (searchParams.get('previewSecret') !== process.env.PREVIEW_SECRET) {
    return new Response('Not allowed', { status: 403 })
  }
  if (!path?.startsWith('/')) return new Response('Bad path', { status: 400 })

  const payload = await getPayload({ config })
  const { user } = await payload.auth({ headers: req.headers })
  const draft = await draftMode()
  if (!user) {
    draft.disable()
    return new Response('Not allowed', { status: 403 })
  }
  draft.enable()
  redirect(path)
}
```

**Step 2: make the release page draft-aware.** In draft mode, fetch with `draft: true` and pass the logged-in user, so access control (Chapter 13) still decides what they see:

```tsx
// src/app/(frontend)/releases/[slug]/page.tsx
import { draftMode, headers } from 'next/headers'
import { getPayload } from 'payload'
import config from '@payload-config'
import { RefreshRouteOnSave } from '@/components/RefreshRouteOnSave'

export default async function ReleasePage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params
  const { isEnabled: isDraft } = await draftMode()
  const payload = await getPayload({ config })
  const { user } = isDraft ? await payload.auth({ headers: await headers() }) : { user: null }

  const { docs } = await payload.find({
    collection: 'releases',
    where: { slug: { equals: slug } },
    draft: isDraft,
    overrideAccess: false,
    user,
    depth: 1,
    limit: 1,
  })
  const release = docs[0]
  if (!release) return <p>Not found</p>

  return (
    <>
      {isDraft && <RefreshRouteOnSave />}
      <h1>{release.title}</h1>
    </>
  )
}
```

**Step 3: the refresh component.** Install `@payloadcms/live-preview-react` and wrap its `RefreshRouteOnSave` so it calls `router.refresh()`; Next.js then re-runs the server component with fresh data from the Local API. This is the "server-side live preview" pattern for the App Router.

```tsx
// src/components/RefreshRouteOnSave.tsx
'use client'
import { RefreshRouteOnSave as PayloadLivePreview } from '@payloadcms/live-preview-react'
import { useRouter } from 'next/navigation.js'

export const RefreshRouteOnSave = () => {
  const router = useRouter()
  return (
    <PayloadLivePreview
      refresh={() => router.refresh()}
      serverURL={process.env.NEXT_PUBLIC_SERVER_URL || ''}
    />
  )
}
```

**Step 4: wire both buttons in the collection.** Relative URLs are allowed; Payload fills in the browser's origin, which suits preview deployments whose URL you do not know at build time.

```ts
// src/collections/Releases.ts
const previewPath = (slug?: string) =>
  `/preview?path=${encodeURIComponent(`/releases/${slug}`)}&previewSecret=${process.env.PREVIEW_SECRET}`

admin: {
  preview: (doc) => previewPath(doc.slug as string),
  livePreview: {
    url: ({ data }) => previewPath(data.slug),
    breakpoints: [{ label: 'Mobile', name: 'mobile', width: 390, height: 844 }],
  },
},
```

Add `PREVIEW_SECRET` and `NEXT_PUBLIC_SERVER_URL=http://localhost:3000` to `.env`. Autosave (Chapter 13) makes live preview feel instant, since each autosave triggers a refresh. If your frontend is a client-rendered app instead (like a separate SPA), use the `useLivePreview` hook, which merges the form data in the browser; its `depth` must match your initial fetch.

The secret ends up in a URL that logged-in editors can see; that is how the docs' example works. Add an exit route that calls `(await draftMode()).disable()` so editors can leave draft mode.

Docs: [Preview](https://payloadcms.com/docs/admin/preview), [Live preview](https://payloadcms.com/docs/live-preview/overview), [Server-side live preview](https://payloadcms.com/docs/live-preview/server), [Client-side live preview](https://payloadcms.com/docs/live-preview/client)

**Exercises**

1. Open a draft release with live preview, switch to the Mobile breakpoint, and edit the title.
2. Log out, then open the preview URL directly and confirm you get the 403.
3. Add live preview to the `site-settings` global so the homepage banner updates as you type.

## Chapter 15: Localization

Payload separates two things that are easy to mix up:

- **Localization** translates your *content* (a release description in English and Indonesian).
- **I18n** translates the *admin interface* (buttons, labels).

**Step 1: turn on locales.** Release Room will publish in English and Indonesian:

```ts
// payload.config.ts
import { en } from '@payloadcms/translations/languages/en'
import { id } from '@payloadcms/translations/languages/id'

export default buildConfig({
  // ...
  localization: {
    locales: [
      { code: 'en', label: 'English' },
      { code: 'id', label: 'Bahasa Indonesia' },
    ],
    defaultLocale: 'en',
    fallback: true, // missing translations fall back to the default locale
  },
  i18n: {
    supportedLanguages: { en, id }, // admin UI languages; keep this list short
  },
})
```

**Step 2: mark fields as localized.** Only fields you mark change per locale; the rest are shared:

```ts
{ name: 'description', type: 'richText', localized: true },
{ name: 'title', type: 'text', required: true, localized: true },
// slug, releaseDate, artist and cover stay shared across locales
```

A localized field is stored as one value per locale instead of a single value. Arrays and blocks can be localized as a whole, or you can localize only fields inside them. Changing `localized` on a field that already has data changes its storage shape and the existing data for that field is lost, so plan a migration first (Chapter 17).

**Step 3: read in a locale.**

```ts
// Local API
await payload.find({ collection: 'releases', locale: 'id' })
await payload.find({ collection: 'releases', locale: 'id', fallbackLocale: false }) // no fallback
await payload.findByID({ collection: 'releases', id, locale: 'all' }) // every locale at once
```

Over REST: `/api/releases?locale=id&fallback-locale=none`. In GraphQL, pass `locale` and `fallbackLocale` arguments; locale codes become enum values (dashes turn into underscores). Writes take `locale` too, so an ingest script can fill the Indonesian description with `payload.update({ ..., locale: 'id', data: { description } })`.

In the admin, a locale switcher appears at the top of each document. Editors edit one locale at a time.

**Per-locale publishing** (`localizeStatus`) exists but is marked experimental and beta in the 3.96 docs; it needs both `experimental.localizeStatus: true` in the config and `versions.drafts.localizeStatus: true` on the collection. I would leave it off unless you need to publish one language before another.

For the frontend, a common shape is a `[locale]` segment in your App Router routes that you pass straight to `locale` in Local API calls. Live preview can carry the locale too: the `url` function receives `locale`.

Docs: [Localization](https://payloadcms.com/docs/configuration/localization), [I18n](https://payloadcms.com/docs/configuration/i18n)

**Exercises**

1. Add an Indonesian title to one release, then fetch it with `locale: 'id'` and with `locale: 'all'`.
2. Fetch a release that has no Indonesian description with fallback on and off and compare.
3. Switch the admin UI language to Indonesian from your account settings.

## Chapter 16: Plugins, and writing your own

A Payload plugin is just a function that takes the config and returns a changed config. There is no plugin runtime: anything you can write in `payload.config.ts`, a plugin can add.

**Using official plugins.** The 3.96 docs list Form Builder, MCP, Multi-Tenant, Nested Docs, Redirects, Search, Sentry, SEO, Stripe, Import/Export and Ecommerce, plus the storage adapters from Chapter 11. You install the package and add it to `plugins: []`. Two worth trying on Release Room: `@payloadcms/plugin-seo` (meta fields on releases) and `@payloadcms/plugin-search` (a search index collection). Plugins run after your config is validated and before Payload fills defaults, so they see your raw collections.

**Step 1: write a webhook plugin.** In Chapter 8 the `notifyWebhook` hook lived inside Releases. Moving it into a plugin lets any project (or both of your client sites) opt collections in with one line:

```ts
// src/plugins/webhooks/index.ts
import type { CollectionAfterChangeHook, CollectionSlug, Config } from 'payload'

export type WebhookPluginOptions = {
  collections: Partial<Record<CollectionSlug, true>>
  url?: string
  disabled?: boolean
}

export const webhookPlugin =
  (options: WebhookPluginOptions) =>
  (config: Config): Config => {
    if (options.disabled || !options.url) return config

    const notify: CollectionAfterChangeHook = ({ collection, doc, operation, req }) => {
      // fire and forget: do not block the editor's save
      void fetch(options.url!, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ collection: collection.slug, operation, id: doc.id }),
      }).catch((err) => req.payload.logger.error({ err }, 'webhook failed'))
      return doc
    }

    return {
      ...config,
      collections: (config.collections || []).map((c) =>
        options.collections[c.slug as CollectionSlug]
          ? { ...c, hooks: { ...c.hooks, afterChange: [...(c.hooks?.afterChange || []), notify] } }
          : c,
      ),
    }
  }
```

```ts
// payload.config.ts
plugins: [
  webhookPlugin({ collections: { releases: true, artists: true }, url: process.env.RELEASE_WEBHOOK_URL }),
],
```

Remove the old `notifyWebhook` from Releases so it does not fire twice.

**Step 2: follow the rules that keep plugins composable.**

- **Spread, never replace.** Keep existing collections, hooks and endpoints: `[...(config.collections || []), mine]`.
- **Wrap functions.** Functions like `onInit` cannot be spread; save the old one and call it first, then run yours.
- **Keep schema when disabled.** If your plugin adds collections or fields, add them even when `disabled` is true and skip only the behavior. The official template does this so the database schema (and migrations) stay the same either way. My webhook plugin adds no fields, so returning early is safe.
- **Point admin components at the package.** A plugin that adds UI uses paths like `'my-plugin/client#MyComponent'`, which the import map resolves from `node_modules`.

**Step 3: package it (optional).** `npx create-payload-app@latest --template plugin` gives you a package with `src/` (the plugin), `dev/` (a full Payload app to try it in) and tests. In the 3.96 template, tests run with Vitest and Playwright (the docs page still says Jest), `payload` is a peer dependency (`^3.95.0`), and the package is ESM.

**Newer API, marked experimental.** `definePlugin` from `payload` adds a `slug`, an `order` (lower runs first, default 0) and a typed `plugins` map so plugins can adjust each other's options. The docs mark it experimental; the plain function form above is the one they promise will keep working.

Docs: [Plugins overview](https://payloadcms.com/docs/plugins/overview), [Build your own](https://payloadcms.com/docs/plugins/build-your-own), [Plugin API](https://payloadcms.com/docs/plugins/plugin-api)

**Exercises**

1. Add an `events` option (`['create', 'update']`) so the plugin can skip updates.
2. Make the plugin also add an `endpoints` entry `/webhooks/test` that sends a test ping, and keep any existing endpoints.
3. Install `@payloadcms/plugin-seo` for releases and look at the fields it adds.

## Chapter 17: Migrations

Migrations are TypeScript files with an `up` and a `down` function. How much you need them depends on the database:

|  | MongoDB | Postgres / SQLite |
| --- | --- | --- |
| Schema changes | Not needed; documents just gain fields | Required outside development |
| Data changes | Write one when existing data must change shape | Same |
| In development | Nothing to do | Drizzle `push` syncs your local DB automatically |

**The commands** (through your package manager, using the `payload` script the template already has):

```bash
pnpm payload migrate:create add-drafts   # new file in src/migrations
pnpm payload migrate                     # run pending migrations
pnpm payload migrate:status              # what has run
pnpm payload migrate:down                # roll back the last batch
pnpm payload migrate:fresh               # drop everything and re-run (never in production)
```

**The Postgres workflow** from the docs, in order:

1. Develop with `push` on (the default). Do not run migrations against that local database; the docs warn against mixing push and migrations there.
2. When a feature is done, run `pnpm payload migrate:create`. Payload compares your config with the last migration's schema snapshot and writes the SQL. Read the file before committing it.
3. Run migrations before the build in CI, so a failed migration blocks the deploy:

```json
"scripts": {
  "ci": "payload migrate && pnpm build"
}
```

If your build machine cannot reach the database, or you run one long-lived server, pass `prodMigrations` to the adapter instead; Payload then runs pending migrations at startup in production only:

```ts
import { migrations } from './migrations' // index.ts generated by Payload

db: postgresAdapter({
  pool: { connectionString: process.env.DATABASE_URL },
  prodMigrations: migrations,
}),
```

**A data migration for Release Room.** When you added drafts in Chapter 13, older releases had no `_status`, so the public read rule hid them. This migration publishes them. It works on MongoDB and Postgres because it uses the Local API:

```ts
// src/migrations/20261214_publish_legacy_releases.ts
import type { MigrateDownArgs, MigrateUpArgs } from '@payloadcms/db-mongodb' // or '@payloadcms/db-postgres'

export async function up({ payload, req }: MigrateUpArgs): Promise<void> {
  await payload.update({
    collection: 'releases',
    where: { _status: { exists: false } },
    data: { _status: 'published' },
    req, // joins the migration's transaction
  })
}

export async function down(_args: MigrateDownArgs): Promise<void> {
  // Nothing to undo safely: we cannot tell which releases were legacy.
}
```

In a real file, generate it with `migrate:create` so the name and the index entry are right. Passing `req` matters: each migration runs in a transaction where the adapter supports one, and only calls that receive `req` take part, so a failure rolls them back too. SQLite keeps transactions off by default, so a failed migration there can leave partial changes.

For work Payload's API does not cover, the migration args also give direct access: `payload.db.collections.<slug>.collection` with `session` on MongoDB, or `db.execute(sql\`...\`)\` on Postgres.

**Changes that need care:** renaming a field (Payload sees a drop and an add, so copy the data in a migration first), turning `localized` on or off (Chapter 15), and changing a field's type. Always try the migration against a copy of production data first.

Docs: [Migrations](https://payloadcms.com/docs/database/migrations), [Transactions](https://payloadcms.com/docs/database/transactions), [Postgres adapter](https://payloadcms.com/docs/database/postgres)

**Exercises**

1. On a Postgres branch of the project, add a `label` text field to Releases, create a migration and read the SQL it wrote.
2. Run `migrate:status`, then `migrate:down`, and check the column is gone.
3. Write a migration that fills `slug` for any release missing one, using the `formatSlug` helper from Chapter 8.

## Chapter 18: The jobs queue

The fire-and-forget `fetch` in the webhook plugin has a flaw: if the receiving site is down, the ping is lost. The jobs queue fixes that. Jobs are documents in a hidden `payload-jobs` collection, so they survive restarts and can retry.

Three words to keep straight:

- A **task** is a named unit of work with typed input (`jobs.tasks`). A **workflow** chains several tasks.
- **Queuing** writes a job to the database (`payload.jobs.queue`).
- **Running** picks up queued jobs and executes them. Nothing runs by itself: you must set up a runner.

**Step 1: let the plugin register a task and queue it.** Update the Chapter 16 plugin so the hook only queues work:

```ts
// src/plugins/webhooks/index.ts (changed parts)
import type { CollectionAfterChangeHook, Config, TaskConfig } from 'payload'

const sendWebhook = (url: string): TaskConfig => ({
  slug: 'sendWebhook',
  retries: 3,
  inputSchema: [
    { name: 'collection', type: 'text', required: true },
    { name: 'id', type: 'text', required: true },
    { name: 'operation', type: 'text', required: true },
  ],
  handler: async ({ input }) => {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(input),
    })
    if (!res.ok) throw new Error(`Webhook returned ${res.status}`) // throwing triggers a retry
    return { output: {} }
  },
})

// inside webhookPlugin, replacing the old notify hook:
const notify: CollectionAfterChangeHook = async ({ collection, doc, operation, req }) => {
  await req.payload.jobs.queue({
    task: 'sendWebhook',
    input: { collection: collection.slug, id: String(doc.id), operation },
  })
  return doc
}

// and register the task alongside your other config changes:
config.jobs = {
  ...config.jobs,
  tasks: [...(config.jobs?.tasks || []), sendWebhook(options.url)],
}
```

Run `pnpm generate:types` afterwards: task slugs and inputs get generated types, so `jobs.queue` checks the `task` name and `input` shape for you. The docs often write tasks as `{...} as TaskConfig<'sendWebhook'>` once the types exist.

**Step 2: choose how jobs run.** This depends on where you deploy (Chapter 20):

| Where you run | How to run jobs |
| --- | --- |
| Long-running server or container | Separate worker: `pnpm payload jobs:run --cron "*/1 * * * *"` (recommended), or `jobs.autoRun` inside the app |
| Serverless (Vercel and similar) | An external cron calls `GET /api/payload-jobs/run` (and `/api/payload-jobs/handle-schedules` for schedules) |
| Tests and scripts | `await payload.jobs.run()` (default queue, 10 jobs) |

`autoRun` runs inside your Next.js process, and the docs say never to use it on serverless platforms:

```ts
jobs: {
  autoRun: [{ cron: '* * * * *', queue: 'default', limit: 50 }],
},
```

On Vercel, add a cron in `vercel.json` pointing at `/api/payload-jobs/run`, and protect the endpoint with `jobs.access.run`, comparing a `CRON_SECRET` bearer token as the docs show. By default only logged-in users may call it.

**Step 3: recurring jobs and one-offs.**

- `waitUntil: new Date(...)` on `jobs.queue` delays a single job. Scheduled publish (Chapter 13) uses this mechanism.
- A `schedule: [{ cron: '0 2 * * *', queue: 'nightly' }]` on a task queues it on a timetable, but only if something handles schedules: `jobs:run --handle-schedules`, `autoRun` (which handles schedules by default), or the `handle-schedules` endpoint. Use one of these per queue, not two, or you get duplicate jobs.

**Seeing what happened.** `payload-jobs` is hidden and denies access by default because inputs and errors can hold sensitive data. Read jobs with the Local API from trusted server code, or expose them to admins with `jobs.jobsCollectionOverrides` (set `admin.hidden: false` and a read rule for your admin role).

Docs: [Jobs queue overview](https://payloadcms.com/docs/jobs-queue/overview), [Tasks](https://payloadcms.com/docs/jobs-queue/tasks), [Jobs](https://payloadcms.com/docs/jobs-queue/jobs), [Queues](https://payloadcms.com/docs/jobs-queue/queues), [Schedules](https://payloadcms.com/docs/jobs-queue/schedules), [Quick-start example](https://payloadcms.com/docs/jobs-queue/quick-start-example)

**Exercises**

1. Point `RELEASE_WEBHOOK_URL` at a URL that returns 500, save a release, run `payload.jobs.run()` a few times and watch the retries in the job's log.
2. Add a nightly task that lists releases dated tomorrow and logs them, then run it with `pnpm payload jobs:run --handle-schedules`.
3. Make the `payload-jobs` collection visible to admins only.

## Chapter 19: Testing

The 3.96 docs have no dedicated testing page, so this chapter follows what the blank template ships, which is a good signal of what the Payload team expects:

| Script | Tool | Files |
| --- | --- | --- |
| `pnpm test:int` | Vitest (`vitest.config.mts`, jsdom, loads `.env` through `dotenv/config`) | `tests/int/**/*.int.spec.ts` |
| `pnpm test:e2e` | Playwright (Chromium; starts `pnpm dev` for you) | `tests/e2e/*.e2e.spec.ts` |
| `pnpm test` | Both, in that order |  |

**Integration tests use the real Local API.** No HTTP server, no mocks: `getPayload({ config })` boots Payload against a database, so access rules, hooks and validation all run for real. Use a separate database so tests cannot touch your data. Shell variables win over `.env` (dotenv does not override them), so:

```bash
DATABASE_URL=mongodb://127.0.0.1/release-room-test pnpm test:int
```

**Step 1: test the rules that matter most.** For Release Room that is "the public never sees drafts" (Chapter 13) and "slugs are generated" (Chapter 8). Adjust the required fields to match your Chapter 4 collections:

```ts
// tests/int/releases.int.spec.ts
import { getPayload, type Payload } from 'payload'
import config from '@/payload.config'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'

let payload: Payload
let artistId: string | number

describe('releases', () => {
  beforeAll(async () => {
    payload = await getPayload({ config: await config })
    await payload.delete({ collection: 'releases', where: { id: { exists: true } } })
    const artist = await payload.create({ collection: 'artists', data: { name: 'Test Artist' } })
    artistId = artist.id
  })

  afterAll(async () => {
    await payload.delete({ collection: 'releases', where: { id: { exists: true } } })
    await payload.delete({ collection: 'artists', where: { id: { equals: artistId } } })
  })

  it('generates a slug from the title', async () => {
    const r = await payload.create({
      collection: 'releases',
      data: { title: 'Night Drive', artist: artistId, type: 'album', releaseDate: '2026-12-01', _status: 'published' },
    })
    expect(r.slug).toBe('night-drive')
  })

  it('hides drafts from anonymous readers', async () => {
    await payload.create({
      collection: 'releases',
      data: { title: 'Secret EP', artist: artistId, type: 'ep', releaseDate: '2027-01-01' }, // _status defaults to draft
      draft: true,
    })
    const { docs } = await payload.find({ collection: 'releases', overrideAccess: false }) // no user = public
    expect(docs.map((d) => d.title)).not.toContain('Secret EP')
  })
})
```

The key line is `overrideAccess: false`. The Local API skips access control by default, so a test without it proves nothing about your rules. Pass `user` to test as a specific role.

**Step 2: test hooks and jobs the same way.** Queue work through a normal save, then drain the queue yourself with `await payload.jobs.run()` and assert on the result (for the webhook task, point `RELEASE_WEBHOOK_URL` at a small local server or a mocked `fetch`). This is faster and more predictable than waiting for a cron.

**Step 3: a thin layer of end-to-end tests.** The template's Playwright helpers seed a user with the Local API, then log in through `/admin/login` by filling `#field-email` and `#field-password`. Keep e2e tests for things only a browser shows: that a custom component renders (Chapter 12), that editors do not see Publish, that live preview loads. Put everything else in integration tests.

**Typecheck as a test.** Run `pnpm generate:types` and then `tsc --noEmit` in CI. Generated types catch renamed fields across your frontend, hooks and scripts before any test runs.

Docs and sources: the [blank template's tests folder](https://github.com/payloadcms/payload/tree/v3.96.0/templates/blank/tests) at v3.96.0, [Local API: access control](https://payloadcms.com/docs/local-api/access-control), [Vitest](https://vitest.dev/guide/), [Playwright](https://playwright.dev/docs/intro)

**Exercises**

1. Add a test that an editor cannot change a published release (pass `user` with `role: 'editor'` and expect an error).
2. Test the `/api/releases/by-slug/:slug` endpoint from Chapter 9 by calling its handler through `payload.find`, or with `fetch` against `pnpm dev` in an e2e test.
3. Add a Playwright test that the dashboard shows the draft count from Chapter 12.

## Chapter 20: Deployment

Payload deploys anywhere Next.js runs: `pnpm build` then `pnpm start` (`next start`). The questions are the ones the earlier chapters raised: where the database lives, where files live, how migrations run and how jobs run.

**Step 1: pick a shape.**

|  | Serverless (Vercel, Netlify and similar) | Long-running server or container (VPS, Fly, Railway, ECS) |
| --- | --- | --- |
| Uploads | Must use a storage adapter (Ch. 11); mind the 4.5 MB body limit on Vercel, use `clientUploads` | Local disk only if it persists; a storage adapter is still easier |
| Migrations (Postgres) | Run `payload migrate` before `next build` in the build step (Ch. 17) | Build step, or `prodMigrations` at startup |
| Jobs | External cron calls `/api/payload-jobs/run`, secured with `CRON_SECRET` (Ch. 18) | A separate worker running `payload jobs:run --cron ...` |
| Database | Hosted Postgres or MongoDB Atlas, with connection pooling | Any reachable database |

Heroku and DigitalOcean Apps have ephemeral disks, so uploads saved locally disappear on restart. The docs call this out specifically.

**Step 2: a production checklist from the docs.**

- `PAYLOAD_SECRET`: long and random, different per environment. It signs tokens.
- `DATABASE_URL` and every other env var set on the platform (the templates read `process.env.DATABASE_URL`).
- Re-read every access function. The default (when you define none) is "logged-in users only", but any rule you wrote for the public is now live on the internet.
- HTTPS, then secure cookies on auth collections (`auth.cookies.secure: true`).
- Review the built-in abuse limits: failed-login lockout (`maxLoginAttempts`, `lockTime`), `maxDepth` (default 10), GraphQL complexity limits, and the `csrf` and `cors` lists from Chapter 10.
- If you do not use GraphQL, `graphQL.disable: true` removes the endpoint.

**Step 3: Docker.** The blank template includes a multi-stage `Dockerfile` based on Next.js's own example (`node:22.23.5-alpine`). It needs `output: 'standalone'` in `next.config.ts`:

```ts
const nextConfig: NextConfig = {
  output: 'standalone',
}
export default withPayload(nextConfig, { devBundleServerPackages: false })
```

Pair it with a second service for jobs, as the docs show:

```yaml
services:
  web:
    command: pnpm start
  worker:
    command: pnpm payload jobs:run --cron "* * * * *" --queue default --handle-schedules
```

**Step 4: builds without a database.** Next.js prerenders pages at build time, and any page that calls the Local API then needs the database during `next build`, which a Docker build usually cannot reach. The docs give two fixes: build with `next build --experimental-build-mode compile` (then `generate` later when the database is reachable; see the docs for `NEXT_PUBLIC_` variables), or mark those routes `export const dynamic = 'force-dynamic'`.

**Step 5: keep the public site fresh (my suggestion).** If your frontend pages are statically cached, a common approach is to call Next.js `revalidatePath` or `revalidateTag` from an `afterChange` hook on releases. That is a Next.js API, not a Payload one, and hooks also run from scripts and jobs outside a request, so guard it and test it on your platform. The jobs-queue webhook from Chapter 18 is the safer way to tell your other client sites to rebuild.

**Other hosts.** The docs also have Cloudflare Workers guides (video), and the hosted Payload Cloud service; I did not test either.

Docs: [Production deployment](https://payloadcms.com/docs/production/deployment), [Preventing abuse](https://payloadcms.com/docs/production/preventing-abuse), [Building without a DB connection](https://payloadcms.com/docs/production/building-without-a-db-connection), [Next.js deploying](https://nextjs.org/docs/app/getting-started/deploying)

**Exercises**

1. Build the Docker image locally with `output: 'standalone'` and run it against a local MongoDB.
2. Deploy to a Vercel preview with Postgres and S3, run migrations in the build command, and add the jobs cron.
3. Turn off GraphQL and confirm `/api/graphql` is gone.

## Glossary

| Term | Meaning in Payload |
| --- | --- |
| Collection | A set of documents sharing one schema, with its own APIs and admin list (Ch. 4) |
| Global | A single document, like site settings (Ch. 5) |
| Field | One piece of a schema; data fields store values, presentational fields (row, tabs, ui) only shape the admin |
| Local API | Calling Payload directly in server code: `payload.find(...)`. Skips access control unless `overrideAccess: false` (Ch. 9) |
| REST / GraphQL API | HTTP APIs generated under `/api` and `/api/graphql` |
| `req` | The Payload request object; pass it through nested calls to share the user and the transaction |
| `depth` | How many levels of relationships and uploads are populated in a response |
| Access control | Functions returning `true`, `false` or a query constraint, per operation and per field (Ch. 7) |
| Hook | A function run at a lifecycle point, like `beforeChange` or `afterChange` (Ch. 8) |
| Relationship / Join | A stored reference to other documents / a virtual reverse lookup of them (Ch. 4) |
| Upload collection | A collection with `upload` set, storing files plus metadata (Ch. 11) |
| Storage adapter | A plugin that stores uploads in S3, R2, Vercel Blob and others |
| Versions / Drafts / Autosave | History; unpublished changes with `_status`; drafts saved while typing (Ch. 13) |
| Preview / Live preview | A link to the frontend / the frontend in an iframe that refreshes as you edit (Ch. 14) |
| Localization / I18n | Content in several languages / admin UI in several languages (Ch. 15) |
| Plugin | A function `(config) => config` (Ch. 16) |
| Push mode | Drizzle syncing a Postgres or SQLite dev database to your config without migrations (Ch. 6, 17) |
| Migration | A file with `up` and `down` that changes schema or data (Ch. 17) |
| Task / Workflow / Job | A unit of background work / a chain of tasks / one queued run stored in `payload-jobs` (Ch. 18) |
| `autoRun` | Cron-driven job runner inside the app; for long-running servers only |
| Import map | The generated file that maps component path strings to real imports (Ch. 12) |
| `payload-types.ts` | Types generated from your config with `pnpm generate:types` |
| `PAYLOAD_SECRET` | The key used to sign auth tokens; keep it long and private |

## What I checked and what I did not

**Checked:** every API, option and command in this tutorial against the Payload docs source and the blank and plugin templates at the `v3.96.0` tag (the latest stable release on npm as of December 14, 2026; 4.0 is in beta). The Indonesian admin translation (`@payloadcms/translations/languages/id`) was checked in the published 3.96.0 package. Every payloadcms.com docs link matches a page in the 3.96.0 docs source, and I opened a sample of them on the live site; the GitHub links point to folders that exist on the `3.x` branch and the `v3.96.0` tag.

**Not verified:**

- **No code was run.** I did not build or run Release Room end to end, so treat the samples as carefully checked drafts. Expect small type fixes, especially in the tests (Ch. 19), the plugin (Ch. 16 and 18) and the preview route (Ch. 14).
- **My own suggestions,** clearly marked in the text: keeping shadcn/ui out of the admin (Ch. 12), using `revalidatePath` or `revalidateTag` from hooks (Ch. 20), and the testing approach (Payload's docs have no testing page; Ch. 19 follows the template).
- **Experimental features:** `definePlugin` (Ch. 16) and per-locale publishing with `localizeStatus` (Ch. 15) are marked experimental in the 3.96 docs and may change.
- **Small simplifications:** some function signatures are shortened (for example, field `condition` also receives a third argument), and the plugin's `TaskConfig` is written without the generated type parameter the docs often use.
- **Payload 4.0** is in beta on the main branch. When it ships, re-check config options, draft typing and plugin APIs against its upgrade guide.
- Hosting specifics (Vercel limits, Cloudflare Workers, Payload Cloud) are as the docs describe them; I did not deploy anywhere.

**Where to go next:** the official [examples folder](https://github.com/payloadcms/payload/tree/3.x/examples) (including live preview and auth examples) and the [website template](https://github.com/payloadcms/payload/tree/3.x/templates/website), which combines most of these chapters in one real project.
