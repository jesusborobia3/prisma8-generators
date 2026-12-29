import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { parseGenerators, providerToPackage, resolve, report, anchor, formatMarkdown } from '../src/lib.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..');
const index = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'index.json'), 'utf8'));
const cases = JSON.parse(fs.readFileSync(path.join(HERE, 'provider_cases.json'), 'utf8'));

test('provider strings map to packages (shared cases with Python)', () => {
  for (const [input, want] of cases) assert.equal(providerToPackage(input), want, input);
});

test('parses generator blocks, skips comments and the client', () => {
  const s = `// generator old { provider = "x" }
generator client {
  provider = "prisma-client-js" // the client
}
generator json {
  provider = "prisma-json-types-generator"
}
/// doc comment
generator erd {
  provider = "npx prisma-erd-generator"
  output   = "../erd.svg"
}
generator envp {
  provider = env("GEN")
}`;
  const g = parseGenerators(s);
  assert.deepEqual(g.map((x) => [x.name, x.provider, x.line]), [
    ['client', 'prisma-client-js', 2], ['json', 'prisma-json-types-generator', 5],
    ['erd', 'npx prisma-erd-generator', 9], ['envp', 'env:GEN', 13]]);
});

test('resolves bins shared by forks to the installed package', () => {
  const r = resolve('prisma-generator-nestjs-dto', index, ['@brakebein/prisma-generator-nestjs-dto']);
  assert.equal(r.row.name, '@brakebein/prisma-generator-nestjs-dto');
  const r2 = resolve('prisma-fabbrica', index, []);
  assert.equal(r2.row.name, '@quramy/prisma-fabbrica');
});

test('report skips the client and links each generator to its row', () => {
  const items = report([{ file: 'schema.prisma', generators: [
    { name: 'client', provider: 'prisma-client', line: 1 },
    { name: 'j', provider: 'prisma-json-types-generator', line: 5 },
    { name: 'x', provider: 'some-unknown-gen', line: 9 }] }], index);
  assert.equal(items.length, 2);
  assert.equal(items[0].verdict, 'replacement');
  assert.ok(items[0].use.some((u) => u.package === 'prisma-orm-extension-typed-json'));
  assert.ok(items[0].url.endsWith('#prisma-json-types-generator'));
  assert.equal(items[1].verdict, 'unknown');
});

test('anchors are stable and unique in the index', () => {
  assert.equal(anchor('@pothos/plugin-prisma'), 'pothos-plugin-prisma');
  const a = index.generators.map((g) => anchor(g.name));
  assert.equal(new Set(a).size, a.length);
});

test('CLI: text, json and --strict', () => {
  const dir = fs.mkdtempSync(path.join(HERE, '..', '.tmp-'));
  try {
    fs.mkdirSync(path.join(dir, 'prisma'));
    fs.writeFileSync(path.join(dir, 'prisma', 'schema.prisma'),
      'generator client {\n provider = "prisma-client-js"\n}\ngenerator erd {\n provider = "prisma-erd-generator"\n}\n');
    const bin = path.join(ROOT, 'bin', 'prisma8-generators.mjs');
    const t = spawnSync(process.execPath, [bin, dir], { encoding: 'utf8' });
    assert.equal(t.status, 0);
    assert.match(t.stdout, /prisma-erd-generator: no Prisma 8 path yet/);
    const j = spawnSync(process.execPath, [bin, dir, '--format', 'json'], { encoding: 'utf8' });
    assert.equal(j.status, 0);
    const json = JSON.parse(j.stdout);
    assert.deepEqual(json.prisma7, index.prisma7);
    assert.equal(json.items.length, 1);
    assert.equal(json.items[0].package, 'prisma-erd-generator');
    const markdown = spawnSync(process.execPath, [bin, dir, '--format', 'markdown'], { encoding: 'utf8' });
    assert.equal(markdown.status, 0);
    assert.ok(markdown.stdout.includes(index.prisma7.until));
    assert.ok(markdown.stdout.includes(index.prisma7.source));
    const strictJson = spawnSync(process.execPath, [bin, dir, '--format', 'json', '--strict'], { encoding: 'utf8' });
    assert.equal(strictJson.status, 1);
    assert.deepEqual(JSON.parse(strictJson.stdout), json);
    const s = spawnSync(process.execPath, [bin, dir, '--strict'], { encoding: 'utf8' });
    assert.equal(s.status, 1);
    const none = spawnSync(process.execPath, [bin, path.join(dir, 'nope')], { encoding: 'utf8' });
    assert.equal(none.status, 2);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test('text report tells you to stay on Prisma 7 when something has no path', async () => {
  const { formatText } = await import('../src/lib.mjs');
  const index = { date: 'd', checked: 'c', prisma7: { until: '2028-06-22', source: 'https://www.prisma.io/docs/orm/release-status' } };
  const none = [{ file: 's', line: 1, generator: 'g', package: 'p', verdict: 'none', use: [], note: '', issue: '', source: 'https://x', url: 'u' }];
  const out = formatText(none, index);
  assert.match(out, /prisma@7/);
  assert.match(out, /2028-06-22/);
  assert.match(out, /source: https:\/\/x/);
  const ok = formatText([{ ...none[0], verdict: 'replacement', source: '' }], index);
  assert.doesNotMatch(ok, /prisma@7/);
});

test('markdown includes the same Prisma 7 advice as text only for blocked reports', async () => {
  const { formatText } = await import('../src/lib.mjs');
  const index = { date: 'd', checked: 'c', prisma7: { until: '2030-01-02', source: 'https://www.prisma.io/docs/orm/release-status' } };
  const entry = { file: 's', line: 1, generator: 'g', package: 'p', verdict: 'none', use: [], note: '', issue: '', source: '', url: 'u' };
  const advice = formatText([entry], index).split('\n').find((line) => line.startsWith('Stay on Prisma 7'));
  assert.ok(advice);
  assert.ok(formatMarkdown([entry], index).includes(advice));
  for (const verdict of ['replacement', 'partial', 'unknown', 'unchecked']) {
    assert.doesNotMatch(formatMarkdown([{ ...entry, verdict }], index), /prisma@7/);
  }
  assert.doesNotMatch(formatMarkdown([], index), /prisma@7/);
  assert.doesNotMatch(formatMarkdown([entry], { date: 'd', checked: 'c' }), /prisma@7/);
});

test('CLI JSON includes support metadata even without third-party generators', () => {
  const dir = fs.mkdtempSync(path.join(HERE, '..', '.tmp-'));
  try {
    const schema = path.join(dir, 'schema.prisma');
    fs.writeFileSync(schema, 'generator client {\n provider = "prisma-client-js"\n}\n');
    const bin = path.join(ROOT, 'bin', 'prisma8-generators.mjs');
    const result = spawnSync(process.execPath, [bin, schema, '--format', 'json', '--strict'], { encoding: 'utf8' });
    assert.equal(result.status, 0);
    assert.deepEqual(JSON.parse(result.stdout), { items: [], prisma7: index.prisma7 });
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});
