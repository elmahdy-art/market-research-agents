// Node "Add what code measured": the same section as report.py. The model never marks its own work.
let plan = String($input.first().json.text || '');
const brief = $('Brief').first().json;
const seconds = Math.round((Date.now() - brief.started) / 100) / 10;
const research = $('Research done').first().json;

// Take out a section in which the model marks its own work, up to the next heading of the same level.
const verdict = /^(#{1,4})[^\n]*\b(quality (gate|check|report|assurance)s?|how this (plan|report) was checked)\b[^\n]*$/im;
for (let found = plan.match(verdict); found; found = plan.match(verdict)) {
  const rest = plan.slice(found.index + found[0].length);
  const next = rest.search(new RegExp(`^#{1,${found[1].length}} `, 'm'));
  plan = plan.slice(0, found.index) + (next < 0 ? '' : rest.slice(next));
}

// The finished plan goes through the same check, because a model can still make something up at the end.
const madeUp = { ...research.made_up };
plan = clean(plan, research.links, madeUp);
const known = ids(research.kept);
const n = {
  ...research.numbers, seconds, made_up_links: Object.values(madeUp),
  unknown_ids: [...new Set(plainDashes(plan).match(/\bQ\d+-\d+b?\b/g) || [])].filter((id) => !known.has(id)).sort(),
};
n.met = { ...n.met, links: !n.made_up_links.length, time: seconds < 15 * 60 };

const percent = (share) => (share * 100).toFixed(1).replace(/\.0$/, '') + '%';
const row = (name, target, measured, met) => `| ${name} | ${target} | ${measured} | ${met ? 'met' : 'missed'} |`;
const lines = [
  '## 15. How this plan was checked', '',
  'Code wrote this section. It compared the links in the research with the links the search tools returned.', '',
  '| Check | Target | Measured | Result |', '|---|---|---|---|',
  row('Questions answered with a real source', '90% or more', `${n.answered} of ${n.questions} (${percent(n.answered_share)})`, n.met.answered),
  row('Findings from official or well known sources', '80% or more', `${n.trusted} of ${n.findings} (${percent(n.trusted_share)})`, n.met.trusted),
  row('Links that no search had returned', '0', n.made_up_links.length, n.met.links),
  row('Time from the brief to this plan', 'under 15 minutes', `${(seconds / 60).toFixed(1)} minutes`, n.met.time),
];
if (n.open_questions.length) lines.push('', 'Still open: ' + n.open_questions.map((q) => 'Q' + String(q).padStart(2, '0')).join(', ') + '.');
if (n.made_up_links.length) {
  lines.push('', 'The agents wrote these links, but no search had returned them. Code removed them, and the lines they were in:', '',
    ...n.made_up_links.map((link) => '- ' + link));
}
if (n.without_link) lines.push('', `Findings without any link, also removed: ${n.without_link}.`);
if (n.unknown_ids.length) lines.push('', `The plan refers to findings that do not exist: ${n.unknown_ids.join(', ')}.`);

const title = (plan.match(/^# (.+)$/m) || [])[1] || `Launch plan: ${brief.brief.product}`;
return [{ json: { title, plan: `${plan}\n\n${lines.join('\n')}\n`, numbers: n } }];
