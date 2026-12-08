// v3.9.14 — one presentation for every screen: field labels, column headers
// and headings in Title Case, and no CSS that shouts text in capitals (status
// badges excepted). Fails when a new sentence-case label or uppercase rule slips in.
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';

const SRC = new URL('../src/', import.meta.url).pathname;
const SMALL = new Set(['a', 'an', 'and', 'as', 'at', 'but', 'by', 'for', 'from', 'in', 'into', 'nor', 'of', 'on', 'or',
  'per', 'the', 'to', 'vs', 'via', 'with', 'than', 'over', 'up', 'x', 'e.g.', 'i.e.']);
const UNITS = /^\((pt|px|mm|cm|%|in|days?|kb|mb)\)$/;

function files(dir) {
  return readdirSync(dir).flatMap((n) => {
    const p = join(dir, n);
    return statSync(p).isDirectory() ? files(p) : (/\.tsx$/.test(n) ? [p] : []);
  });
}
const sentenceCase = (s) => {
  if (s.length > 64 || /[.?!:;]\s|[.?!]$/.test(s.replace('e.g.', '').replace('…', ''))) return false;
  if (/^[—–\s]*(No |Nothing|Every |Pick a|Choose a|Choose the|Select a|Loading|Add a|Click|Drop |Type |Enter )/.test(s)) return false;
  if (s.endsWith('…') || /,\S/.test(s) || /^[a-z]/.test(s)) return false;
  const head = s.split(' — ')[0];
  const words = head.split(/\s+/).filter((w) => /[A-Za-z]/.test(w));
  return words.slice(1).some((w) => /^[a-z]/.test(w) && !SMALL.has(w.toLowerCase()) && !UNITS.test(w) && !/\d/.test(w));
};

const bad = [];
const LABEL = [/className="flbl"[^>]*>\s*\{t\('([^']+)'\)\}/g, /<th\b[^>]*>\s*\{t\('([^']+)'\)\}/g, /<h[1-4]\b[^>]*>\s*\{t\('([^']+)'\)\}/g];
for (const f of files(SRC)) {
  const s = readFileSync(f, 'utf8');
  for (const rx of LABEL) for (const m of s.matchAll(rx)) if (sentenceCase(m[1])) bad.push(`${f.slice(SRC.length)}: ${m[1]}`);
}
assert.deepEqual(bad, [], 'labels not in Title Case:\n' + bad.join('\n'));

// capitals only for small status badges
const css = readFileSync(join(SRC, 'index.css'), 'utf8');
const BADGE = /(badge|pill|sev|pri\b|tag|kind)/;
const shouting = [...css.matchAll(/([^{}]+)\{[^{}]*text-transform\s*:\s*uppercase/g)]
  .map((m) => m[1].trim().split('\n').pop().trim()).filter((sel) => !BADGE.test(sel));
assert.deepEqual(shouting, [], 'uppercase outside badges: ' + shouting.join(', '));
assert.match(css, /\.flbl \{[^}]*font-size: var\(--label-size\)/);
console.log('labels: passed');
