#!/usr/bin/env node
// Lists the generators in your schema.prisma and what replaces each one on Prisma 8.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseGenerators, report, formatText, formatMarkdown } from '../src/lib.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const opt = (n) => args.includes(n);
const val = (n, d) => { const i = args.indexOf(n); return i >= 0 ? args[i + 1] : d; };

if (opt('--help') || opt('-h')) {
  process.stdout.write(`Usage: prisma8-generators [path] [--format text|json|markdown] [--strict]

path      a schema.prisma, a folder of .prisma files, or a project root (default: .)
--strict  exit 1 if a generator has no Prisma 8 path
`);
  process.exit(0);
}

const index = JSON.parse(fs.readFileSync(path.join(HERE, '..', 'data', 'index.json'), 'utf8'));
const target = args.find((a, i) => !a.startsWith('--') && !['--format'].includes(args[i - 1])) || '.';

function schemaFiles(p) {
  const st = fs.existsSync(p) ? fs.statSync(p) : null;
  if (!st) return [];
  if (st.isFile()) return [p];
  const found = [];
  const pkgPath = path.join(p, 'package.json');
  if (fs.existsSync(pkgPath)) {
    try {
      const s = JSON.parse(fs.readFileSync(pkgPath, 'utf8')).prisma?.schema;
      if (s) found.push(...schemaFiles(path.join(p, s)));
    } catch { /* ignore */ }
  }
  for (const c of ['schema.prisma', 'prisma/schema.prisma', 'prisma/schema']) {
    const full = path.join(p, c);
    if (fs.existsSync(full) && !found.includes(full)) found.push(...schemaFiles(full));
  }
  if (!found.length && st.isDirectory()) {
    for (const f of fs.readdirSync(p)) if (f.endsWith('.prisma')) found.push(path.join(p, f));
  }
  return [...new Set(found)];
}

function installedDeps(p) {
  let dir = fs.existsSync(p) && fs.statSync(p).isFile() ? path.dirname(p) : p;
  for (let i = 0; i < 4; i++) {
    const f = path.join(dir, 'package.json');
    if (fs.existsSync(f)) {
      try {
        const j = JSON.parse(fs.readFileSync(f, 'utf8'));
        return Object.keys({ ...j.dependencies, ...j.devDependencies });
      } catch { return []; }
    }
    dir = path.dirname(dir);
  }
  return [];
}

const files = schemaFiles(target);
if (!files.length) {
  process.stderr.write(`No schema.prisma found under ${target}\n`);
  process.exit(2);
}
const parsed = files.map((f) => ({ file: path.relative(process.cwd(), f) || f, generators: parseGenerators(fs.readFileSync(f, 'utf8')) }));
const items = report(parsed, index, installedDeps(target));
const fmt = val('--format', 'text');
if (fmt === 'json') process.stdout.write(JSON.stringify({ items, prisma7: index.prisma7 }, null, 2) + '\n');
else if (fmt === 'markdown') process.stdout.write(formatMarkdown(items, index));
else process.stdout.write(formatText(items, index));
if (opt('--strict') && items.some((i) => i.verdict === 'none')) process.exit(1);
