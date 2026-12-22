import { existsSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { changedPart } from '../src/lib/changedPart.js';
import { decide, sampleRequests } from '../src/features/officer-console/review.js';
import { langProps } from '../src/lib/language.js';
import { sampleAnswers, sampleDocuments } from '../src/features/assistant/sampleAnswers.js';

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8');
const tokens = (css) => Object.fromEntries([...css.matchAll(/--([\w-]+): (#[0-9A-F]{6})/g)].map((m) => [m[1], m[2]]));
const [light, dark] = read('../src/styles/themes.css').split("[data-theme='dark']").map(tokens);

function luminance(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
function contrast(a, b) {
  const [low, high] = [luminance(a), luminance(b)].sort((x, y) => x - y);
  return (high + 0.05) / (low + 0.05);
}

const grounds = ['paper', 'surface', 'surface-sunken'];
const minimums = [
  ...['ink', 'ink-muted', 'link'].flatMap((text) => grounds.map((ground) => [text, ground, 7])),
  ['ink', 'sabz-tint', 7], ['sabz', 'surface', 7], ['on-sabz', 'sabz', 7], ['on-sabz', 'sabz-hover', 7],
  ['pending-ink', 'pending-bg', 7], ['info-ink', 'info-bg', 7],
  // 6.93:1 in the light theme: the styling sheet's own values.
  ['danger-ink', 'danger-bg', 6.9], ['success-ink', 'success-bg', 6.9],
  ...['line-strong', 'focus'].flatMap((line) => grounds.map((ground) => [line, ground, 3])),
  ['pending-line', 'pending-bg', 3],
  ['on-brand', 'brand-bg', 7], ['on-brand', 'brand-deep', 7], ['on-accent', 'brand-accent', 7], ['on-mark', 'mark-bg', 7],
  // Bold text on the decorative amber block, and links and small text on the source panel.
  ['on-accent', 'brand-amber', 4.5], ['link', 'sabz-tint', 4.5], ['ink-muted', 'sabz-tint', 4.5],
  ['brand-accent', 'brand-bg', 3], ['line-strong', 'sabz-tint', 3],
];

describe.each([['light', light], ['dark', dark]])('%s theme', (name, theme) => {
  // The styling sheet is not in Git, so a fresh clone does not have it.
  it.skipIf(!existsSync(new URL('../sahulat-agent-styling.md', import.meta.url)))('matches the styling sheet', () => {
    const rows = [...read('../sahulat-agent-styling.md').matchAll(/\| `([\w-]+)` \| `(#\w+)` \|[^|]*\| `(#\w+)`/g)];
    expect(rows).toHaveLength(32);
    expect(theme).toEqual(Object.fromEntries(rows.map((row) => [row[1], row[name === 'light' ? 2 : 3]])));
  });
  it.each(minimums)('%s on %s is at least %d:1', (text, ground, minimum) => {
    expect(contrast(theme[text], theme[ground])).toBeGreaterThanOrEqual(minimum);
  });
});

describe('langProps', () => {
  it('marks Urdu as right-to-left and leaves English alone', () => {
    expect(langProps('ڈومیسائل کے لیے CNIC درکار ہے')).toEqual({ lang: 'ur', dir: 'rtl' });
    expect(langProps('Domicile (ڈومیسائل) certificate')).toEqual({});
    expect(langProps('')).toEqual({});
  });
});

describe('sample answers', () => {
  it('cite only documents that exist', () => {
    const cited = sampleAnswers.flatMap((answer) => answer.blocks.flatMap((block) => block.cites ?? []));
    expect(cited.filter((id) => !sampleDocuments[id])).toEqual([]);
  });
});

describe('changedPart', () => {
  it.each([
    ['Demo Citzen', 'Demo Citizen', ['Demo Cit', '', 'i', 'zen']],
    ['12 Sample Road', '21 Sample Road', ['', '12', '21', ' Sample Road']],
    ['aa', 'a', ['a', 'a', '', '']],
    ['same', 'same', ['same', '', '', '']],
  ])('%s to %s', (from, to, [before, removed, added, after]) => {
    expect(changedPart(from, to)).toEqual({ before, removed, added, after });
  });
});

describe('officer decision', () => {
  const [pending] = sampleRequests;
  it('approves a pending request once', () => {
    const approved = decide(pending, 'approved');
    expect(approved.status).toBe('approved');
    expect(() => decide(approved, 'rejected', 'Changed my mind')).toThrow('already been decided');
  });
  it('needs a reason to reject', () => {
    expect(() => decide(pending, 'rejected', '  ')).toThrow('Write a reason first.');
    expect(decide(pending, 'rejected', ' No proof ').reason).toBe('No proof');
  });
});
