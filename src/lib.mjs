// Pure helpers for the CLI (tested in test/lib.test.mjs).

const BUILTIN = new Set(['prisma-client-js', 'prisma-client', '']);
const RUNNERS = ['npx ', 'pnpm exec ', 'pnpm dlx ', 'yarn ', 'bunx ', 'bun x '];

/** Strip // comments that are not inside a string. */
function stripComment(line) {
  let inStr = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (c === '"' && line[i - 1] !== '\\') inStr = !inStr;
    if (!inStr && c === '/' && line[i + 1] === '/') return line.slice(0, i);
  }
  return line;
}

/** Return [{name, provider, line}] for every `generator` block in a schema.prisma text. */
export function parseGenerators(text) {
  const out = [];
  const lines = text.split(/\r?\n/);
  let cur = null;
  lines.forEach((raw, i) => {
    const line = stripComment(raw).trim();
    if (!cur) {
      const m = line.match(/^generator\s+(\w+)\s*\{/);
      if (m) cur = { name: m[1], provider: null, line: i + 1 };
      return;
    }
    if (line.startsWith('}')) {
      out.push(cur);
      cur = null;
      return;
    }
    const p = line.match(/^provider\s*=\s*(?:"([^"]*)"|env\("([^"]*)"\))/);
    if (p) cur.provider = p[1] !== undefined ? p[1] : `env:${p[2]}`;
  });
  return out;
}

/** Map a provider string to the npm package (or bin) it runs; null for built-ins and local scripts. */
export function providerToPackage(provider) {
  let p = (provider || '').trim().replace(/^["']|["']$/g, '');
  if (BUILTIN.has(p) || p.startsWith('env:')) return null;
  for (const r of RUNNERS) if (p.startsWith(r)) p = p.slice(r.length).trim();
  if (/^(node|tsx|ts-node)\s/.test(p)) p = p.split(/\s+/)[1] || '';
  if (p.includes('node_modules/')) {
    const rest = p.split('node_modules/')[1].split('/');
    return rest[0].startsWith('@') ? rest.slice(0, 2).join('/') : rest[0];
  }
  if (p.startsWith('.') || p.startsWith('/')) return null;
  p = p.split(/\s+/)[0];
  let base = p.startsWith('@') ? p.split('/').slice(0, 2).join('/') : p.split('/')[0];
  const at = base.lastIndexOf('@');
  if (at > 0) base = base.slice(0, at);
  return base || null;
}

/**
 * Resolve a provider to an index row. `deps` are the names in package.json; when a bin is shared
 * by several packages (forks), the installed one wins.
 */
export function resolve(provider, index, deps = []) {
  const key = providerToPackage(provider);
  if (!key) return { key: null, row: null };
  const byName = new Map(index.generators.map((g) => [g.name, g]));
  const cands = index.providers[key] || [];
  const installed = cands.find((n) => deps.includes(n));
  if (installed) return { key, row: byName.get(installed) };
  if (byName.has(key)) return { key, row: byName.get(key) };
  const pick = cands[0];
  return { key, row: pick ? byName.get(pick) : null, ambiguous: !installed && cands.length > 1 ? cands : undefined };
}

export const SITE = 'https://jesusborobia3.github.io/prisma8-generators/';

export function anchor(name) {
  return name.replace(/^@/, '').replace(/[^a-zA-Z0-9]+/g, '-').toLowerCase();
}

/** Build the report for a list of {file, generators}. */
export function report(files, index, deps = []) {
  const items = [];
  for (const f of files) {
    for (const g of f.generators) {
      const { key, row, ambiguous } = resolve(g.provider, index, deps);
      if (key === null) continue;
      items.push({
        file: f.file,
        line: g.line,
        generator: g.name,
        provider: g.provider,
        package: row ? row.name : key,
        verdict: row ? row.verdict : 'unknown',
        use: row ? row.use : [],
        note: row ? row.note : '',
        issue: row ? row.issue : '',
        source: row ? row.source || '' : '',
        ambiguous,
        url: SITE + '#' + anchor(row ? row.name : key),
      });
    }
  }
  return items;
}

const LABEL = {
  replacement: 'has a Prisma 8 replacement',
  partial: 'partly covered on Prisma 8',
  none: 'no Prisma 8 path yet',
  unchecked: 'not checked yet',
  unknown: 'not in the index',
};

function prisma7Advice(items, index) {
  if (items.some((i) => i.verdict === 'none') && index.prisma7 && index.prisma7.until) {
    return `Stay on Prisma 7 for now: npm install --save-dev prisma@7 (fixes until ${index.prisma7.until}, ${index.prisma7.source}).`;
  }
  return '';
}

export function formatText(items, index) {
  if (!items.length) return 'No third-party generators found. Nothing to replace for Prisma 8.\n';
  const lines = [];
  for (const it of items) {
    lines.push(`${it.file}:${it.line}  generator ${it.generator} -> ${it.package}: ${LABEL[it.verdict]}`);
    for (const u of it.use) lines.push(`    use ${u.package}${u.version ? '@' + u.version : ''}: ${u.note}`);
    if (it.note) lines.push(`    ${it.note}`);
    if (it.issue) lines.push(`    tracking issue: ${it.issue}`);
    if (it.source) lines.push(`    source: ${it.source}`);
    if (it.ambiguous) lines.push(`    (provider shared by ${it.ambiguous.join(', ')}; showing the first)`);
    lines.push(`    ${it.url}`);
  }
  const blocking = items.filter((i) => i.verdict === 'none').length;
  lines.push('');
  lines.push(`${items.length} generator(s); ${blocking} with no Prisma 8 path. Index from ${index.date}, map checked ${index.checked}.`);
  const advice = prisma7Advice(items, index);
  if (advice) lines.push(advice);
  return lines.join('\n') + '\n';
}

export function formatMarkdown(items, index) {
  if (!items.length) return 'No third-party generators found.\n';
  const rows = items.map((it) => {
    const use = it.use.map((u) => `\`${u.package}\``).join(', ') || '—';
    return `| \`${it.generator}\` | [\`${it.package}\`](${it.url}) | ${LABEL[it.verdict]} | ${use} |`;
  });
  const lines = ['| Generator | Package | Prisma 8 | Use instead |', '|---|---|---|---|', ...rows, '',
    `Index from ${index.date}, map checked ${index.checked}.`];
  const advice = prisma7Advice(items, index);
  if (advice) lines.push('', advice);
  return lines.join('\n') + '\n';
}
