# prisma8-generators

Prisma 8 (stable since 8.0.1, 22 December 2026) has no `generator` blocks. `prisma contract emit` writes `contract.json` and `contract.d.ts`, and that's all it generates. So every community generator in your `schema.prisma` stops running when you upgrade.

This repo answers one question for each of them: **what do I use instead on Prisma 8?**

The table, with one anchor per generator and filters, is at **https://jesusborobia3.github.io/prisma8-generators/**. An [RSS feed](https://jesusborobia3.github.io/prisma8-generators/feed.xml) lists verdict changes and new Prisma 8 packages on npm. The index is rebuilt every Tuesday; when new Prisma 8 packages appear, the workflow opens an issue so someone checks whether they replace a generator.

```sh
npx github:jesusborobia3/prisma8-generators            # looks for schema.prisma, prisma/schema.prisma, prisma/schema/
npx github:jesusborobia3/prisma8-generators path/to/schema.prisma --format markdown
npx github:jesusborobia3/prisma8-generators --strict   # exit 1 if a generator has no Prisma 8 path (for CI)
```

Example output (Documenso's schema):

```
packages/prisma/schema.prisma:1  generator kysely -> prisma-kysely: no Prisma 8 path yet
packages/prisma/schema.prisma:9  generator json -> prisma-json-types-generator: has a Prisma 8 replacement
    use prisma-orm-extension-typed-json@8.0.0-rc.5: ...
    use @prisma/orm-extension-arktype-json@8.0.1: Official. Typed jsonb validated with Arktype.
packages/prisma/schema.prisma:13  generator zod -> zod-prisma-types: partly covered on Prisma 8
    use prisma-extension-autozod@1.1.0: ...
```

## What's in the index (27-12-2026)

All 60 most downloaded generators on npm (2.65 M downloads a week together), checked by hand:

| Verdict | Generators | Weekly downloads |
|---|---|---|
| replacement: another package does the job on Prisma 8 | 6 | 0.91 M |
| partial: something covers part of it | 15 | 0.64 M |
| none: no Prisma 8 path found | 39 | 1.10 M |

Among the ones with no Prisma 8 path: `prisma-kysely`, `prisma-erd-generator`, `prisma-dbml-generator`, `prisma-markdown`, `@quramy/prisma-fabbrica`, `prisma-nestjs-graphql`, `typegraphql-prisma` and `prisma-generator-drizzle`. If you rely on one of these, stay on Prisma 7 for now: `npm install --save-dev prisma@7`, pinned, because `npm install prisma` now gives you Prisma 8. Prisma's [release status page](https://www.prisma.io/docs/orm/release-status#prisma-orm-7-is-supported-for-18-months-after-release-80) says Prisma 7 gets bug fixes and security updates until 22 June 2028. The CLI prints that line when it finds a generator with no path.

The mapping lives in [`data/map.yaml`](data/map.yaml). Each replacement links to the page that backs it.

## Data

- `data/generators.json`: packages on npm that use `@prisma/generator-helper` (or appear on Prisma's community generators page), with weekly downloads, their bin names (what goes in `provider = "..."`) and Prisma 8 issues in their repo.
- `data/extensions.json`: packages built for Prisma 8 (`@prisma/orm-extension-*`, `prisma-orm-extension-*`, or a peer on `@prisma/orm-framework`).
- `data/index.json`: both joined with `map.yaml`. The CLI ships this file and works offline.

Rebuild:

```sh
python3 scripts/fetch.py    # ~12 min, npm registry only
python3 scripts/enrich.py   # README and GitHub issue signals for the top 60 (uses $GH_TOKEN if set)
python3 scripts/build.py    # validates map.yaml and writes data/index.json
python3 scripts/site.py     # writes site/ (index.html, feed.xml, index.json)
npm test
```

## Contributing

Found a replacement, or a generator that now supports Prisma 8? Edit `data/map.yaml` with a link to the README, release or issue that says so, and run `python3 scripts/build.py`. Entries without a source fail validation.

Not affiliated with Prisma. MIT licence.
