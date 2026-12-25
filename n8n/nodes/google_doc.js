// Node "Prepare the Google Doc". Google Drive turns an uploaded web page into a formatted document, with real
// headings and tables. This builds that upload: the name of the document, and the page.
const edge = 'part' + Date.now();
const name = { name: $('Add what code measured').first().json.title, mimeType: 'application/vnd.google-apps.document' };
const page = `<html><head><meta charset="utf-8"></head><body>${$json.html}</body></html>`;
const body = [
  `--${edge}`, 'Content-Type: application/json; charset=UTF-8', '', JSON.stringify(name),
  `--${edge}`, 'Content-Type: text/html; charset=UTF-8', '', page, `--${edge}--`,
].join('\r\n');
return [{ json: { edge, body } }];
