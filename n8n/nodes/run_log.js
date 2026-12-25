// Node "Run log". One summary for each run. n8n itself keeps the input and output of every node.
const { title, numbers } = $('Add what code measured').first().json;
const doc = $('Create the Google Doc').first().json;
return [{ json: {
  finished: new Date().toISOString(), run: $execution.id, title, numbers,
  google_doc: doc.id && !doc.error ? `https://docs.google.com/document/d/${doc.id}/edit` : 'not made, Google is not connected',
} }];
