/** Attributes for a block of text that may be Urdu. Spread onto the element that holds it. */
export function langProps(text) {
  const urdu = (text.match(/[\u0600-\u06FF]/g) ?? []).length;
  const latin = (text.match(/[A-Za-z]/g) ?? []).length;
  return urdu > latin ? { lang: 'ur', dir: 'rtl' } : {};
}
