/** Splits two values into what they share and the middle part that differs. */
export function changedPart(from, to) {
  const a = [...from];
  const b = [...to];
  const shorter = Math.min(a.length, b.length);
  let start = 0;
  while (start < shorter && a[start] === b[start]) start += 1;
  let end = 0;
  while (end < shorter - start && a.at(-1 - end) === b.at(-1 - end)) end += 1;
  return {
    before: b.slice(0, start).join(''),
    removed: a.slice(start, a.length - end).join(''),
    added: b.slice(start, b.length - end).join(''),
    after: b.slice(b.length - end).join(''),
  };
}
