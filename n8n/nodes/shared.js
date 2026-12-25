// Used by check.js and finish.js. sync.py puts it above their code. The same rules as in evidence.py.
const linkKey = (link) => String(link || '').trim().replace(/\/+$/, '').toLowerCase();
const plainDashes = (text) => String(text).replace(/[\u2010-\u2015\u2212]/g, '-');
const ids = (findings) => new Set(findings.filter((f) => f.id).map((f) => plainDashes(f.id)));
const linksIn = (text) => (text.match(/https?:\/\/[^\s<>|"'`*\])]+/g) || []).map((l) => l.replace(/\\/g, '').replace(/[.,;:]+$/, ''));

// Takes out every line with a link that no tool returned, or with the id of a finding that was cut.
function clean(text, links, madeUp, names = new Set()) {
  return text.split('\n').filter((line) => {
    const strangers = linksIn(line).filter((link) => !(linkKey(link) in links));
    for (const link of strangers) madeUp[linkKey(link)] ??= link;
    const words = plainDashes(line).match(/[\p{L}\p{N}_-]+/gu) || [];
    return !strangers.length && !words.some((word) => names.has(word));
  }).join('\n').trim();
}

