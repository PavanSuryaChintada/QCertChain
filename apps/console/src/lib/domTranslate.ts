/**
 * Screen-wide translation (R5 §1). Every screen's English text is swapped for Telugu / Hindi as it renders, from a
 * dictionary keyed by the English string — so no screen is left in English, without threading t() through every
 * component. Numbers inside a sentence are kept ("Grouped into 3 campaigns" matches the key "Grouped into # campaigns").
 * Data stays as it is: mono text (domains, hashes, ids), code and form values are never touched. Switching back to
 * English restores the original text. React keeps ownership of the nodes: when it writes new English, it is re-translated.
 */
export type Dict = Record<string, string>;

const ORIG = new WeakMap<Text, string>();
const MINE = new WeakMap<Text, string>();
const ATTRS = ["title", "aria-label", "placeholder"] as const;
const ORIG_ATTR = new WeakMap<Element, Map<string, string>>();
const MINE_ATTR = new WeakMap<Element, Map<string, string>>();
const NUM = /\d[\d,.]*/g;

/** The translation of one string, or null when the dictionary has none. Exported for tests. */
export function translate(s: string, dict: Dict): string | null {
  const key = s.trim();
  if (!key) return null;
  let out = dict[key];
  if (out === undefined) {
    const nums = key.match(NUM);
    if (!nums) return null;
    const tpl = dict[key.replace(NUM, "#")];
    if (tpl === undefined) return null;
    let i = 0;
    out = tpl.replace(/#/g, () => nums[i++] ?? "#");
  }
  const lead = s.match(/^\s*/)![0], trail = s.match(/\s*$/)![0];
  return lead + out + trail;
}

function skip(el: Element | null): boolean {
  return !!el?.closest(".mono, code, pre, script, style, textarea, [data-no-translate]");
}

function text(node: Text, dict: Dict | null) {
  const cur = node.nodeValue ?? "";
  if (MINE.get(node) !== cur) ORIG.set(node, cur);  // React (or anyone) wrote new English since our last write
  const en = ORIG.get(node) ?? cur;
  const out = dict ? translate(en, dict) ?? en : en;
  if (out !== cur) node.nodeValue = out;
  MINE.set(node, out);
}

function attrs(el: Element, dict: Dict | null) {
  for (const a of ATTRS) {
    const cur = el.getAttribute(a);
    if (cur === null) continue;
    const orig = ORIG_ATTR.get(el) ?? new Map<string, string>(), mine = MINE_ATTR.get(el) ?? new Map<string, string>();
    if (mine.get(a) !== cur) orig.set(a, cur);
    const en = orig.get(a) ?? cur;
    const out = dict ? translate(en, dict) ?? en : en;
    if (out !== cur) el.setAttribute(a, out);
    mine.set(a, out);
    ORIG_ATTR.set(el, orig);
    MINE_ATTR.set(el, mine);
  }
}

function walk(root: Node, dict: Dict | null) {
  if (root.nodeType === Node.TEXT_NODE) {
    if (!skip(root.parentElement)) text(root as Text, dict);
    return;
  }
  if (root.nodeType !== Node.ELEMENT_NODE || skip(root as Element)) return;
  attrs(root as Element, dict);
  const tw = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    if (n.nodeType === Node.TEXT_NODE) { if (!skip(n.parentElement)) text(n as Text, dict); }
    else if (!skip(n as Element)) attrs(n as Element, dict);
  }
}

/** Translate everything under `root` now and keep translating what React renders next. `dict` null = English
 *  (restores the originals once, then stops watching). Returns the stop function. */
export function watchTranslation(root: HTMLElement, dict: Dict | null): () => void {
  walk(root, dict);
  if (!dict) return () => {};
  const mo = new MutationObserver((records) => {
    for (const r of records) {
      if (r.type === "characterData") walk(r.target, dict);
      else if (r.type === "attributes") { if (!skip(r.target as Element)) attrs(r.target as Element, dict); }
      else r.addedNodes.forEach((n) => walk(n, dict));
    }
  });
  mo.observe(root, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: [...ATTRS] });
  return () => mo.disconnect();
}
