// Node "Brief". The brief comes from briefs/support-assistant-india.json, or from whoever calls the webhook.
const EXAMPLE = {};        // sync.py fills this in

const sent = $input.first().json.body;
const brief = sent && sent.product ? sent : EXAMPLE;

// The same text as Brief.as_text() in brief.py.
const rivals = (brief.competitors || []).map((c) => (c.site ? `${c.name} (${c.site})` : c.name)).join(', ');
const text = Object.entries({
  Product: brief.product, Market: brief.market, Region: brief.region, Buyers: brief.buyers,
  Goal: brief.goal || 'A launch plan for the first 90 days, built on evidence', Competitors: rivals,
}).map(([name, value]) => `${name}: ${value}`).join('\n');

return [{ json: { brief, text, started: Date.now() } }];
