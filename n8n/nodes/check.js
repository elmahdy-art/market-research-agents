// Nodes "Check" and "Check the second look": the same rules as evidence.py.
// The researcher hands on everything its tools returned ("Return Intermediate Steps" is on), so this code can
// compare the links in the answer with the links the researcher was really given. No model is asked here.
const FIRST_CHECK = '';        // sync.py writes the name of the first check here for the second look

const research = $input.first().json;
const before = FIRST_CHECK ? $(FIRST_CHECK).first().json : { kept: [], cut: [], links: {}, made_up: {}, texts: [], rounds: 0 };

const number = (question) => { const d = String(question ?? '').match(/\d+/); return d ? Number(d[0]) : null; };
const hasLink = (finding) => /^\s*https?:\/\//i.test(String(finding.link || ''));        // models also write "not found" there

// The list at the end of an answer: the last json block, if it is a list of objects.
function listed(answer) {
  const blocks = [...String(answer || '').matchAll(/```json\s*([\s\S]*?)```/gi)];
  try {
    const found = blocks.length ? JSON.parse(blocks.at(-1)[1]) : [];
    return Array.isArray(found) ? found.filter((x) => x && typeof x === 'object' && !Array.isArray(x)) : [];
  } catch { return []; }
}

// Every link a tool returned, with its rating. The results come wrapped in different ways, so look everywhere.
const links = { ...before.links };
(function look(thing) {
  if (typeof thing === 'string') {
    if (/^\s*[[{]/.test(thing)) { try { look(JSON.parse(thing)); } catch { /* ordinary text */ } }
  } else if (Array.isArray(thing)) {
    thing.forEach(look);
  } else if (thing && typeof thing === 'object') {
    if (thing.link && thing.rating && !('returned_by_a_tool' in thing)) links[linkKey(thing.link)] = thing.rating;
    Object.values(thing).forEach(look);
  }
})((research.intermediateSteps || []).map((step) => step.observation));

// Both rounds may start counting at 1, so an id that is taken gets a letter.
let answer = String(research.output || '');
const taken = ids(before.kept);
for (const id of ids(listed(answer))) {
  if (taken.has(id)) answer = answer.replace(new RegExp(`(?<![\\w-])${id.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?![\\w-])`, 'g'), id + 'b');
}

const now = listed(answer).map((f) => ({ ...f, rating: links[linkKey(f.link)] || null }));
const kept = now.filter((f) => f.rating);
const cut = now.filter((f) => !f.rating);

const madeUp = { ...before.made_up };
for (const f of cut.filter(hasLink)) madeUp[linkKey(f.link)] ??= f.link.trim();

// The answer without its list, and without any line that rests on something that was cut.
const good = ids(kept);
const text = clean(answer.replace(/```json[\s\S]*?```/gi, ''), links, madeUp, new Set([...ids(cut)].filter((id) => !good.has(id))));

const all = { kept: [...before.kept, ...kept], cut: [...before.cut, ...cut], texts: [...before.texts, text] };
const questions = [...new Set(listed($('Planner').first().json.text).map((q) => number(q.question)).filter((q) => q !== null))]
  .sort((a, b) => a - b);
const answeredBy = new Set(all.kept.map((f) => number(f.question)));
const answered = questions.filter((q) => answeredBy.has(q));
const trusted = all.kept.filter((f) => f.rating !== 'other').length;
const share = (part, whole) => (whole ? part / whole : 0);
const rounded = (x) => Math.round(x * 1000) / 1000;

const numbers = {
  questions: questions.length, answered: answered.length, answered_share: rounded(share(answered.length, questions.length)),
  open_questions: questions.filter((q) => !answeredBy.has(q)),
  findings: all.kept.length, trusted, trusted_share: rounded(share(trusted, all.kept.length)),
  made_up_links: Object.values(madeUp),
  without_link: all.cut.filter((f) => !hasLink(f)).length,
  unknown_ids: [],
  rounds: before.rounds + 1, seconds: null,
  met: {
    answered: share(answered.length, questions.length) >= 0.9,
    trusted: share(trusted, all.kept.length) >= 0.8,
    links: !Object.keys(madeUp).length,
  },
};

const note = all.cut.length ? `(Findings that code removed, because they had no link that a tool had returned: ${all.cut.length}.)\n\n` : '';
const findings = all.kept.map(({ id = null, question = null, claim = null, link = null }) => ({ id, question, claim, link }));

const open = numbers.open_questions.map((q) => 'Q' + String(q).padStart(2, '0')).join(', ');

return [{ json: {
  numbers, ...all, links, made_up: madeUp, rounds: numbers.rounds, open,
  // What the planner is told about the check. The made up links are left out, so it can't repeat them.
  summary: `${numbers.answered} of ${numbers.questions} questions have a finding with a real link. Still open: ${open || 'none'}. `
    + `${trusted} of ${all.kept.length} findings come from official or well known sources.`,
  checked_research: `${all.texts.join('\n\n')}\n\n${note}\`\`\`json\n${JSON.stringify(findings, null, 1)}\n\`\`\``,
} }];
