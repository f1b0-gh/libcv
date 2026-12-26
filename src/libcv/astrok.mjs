// Read the site in memory. Never publish raw files, assets or a search index.
import { loadSite } from '@astrokjs/okf/site';

const { bundle } = await loadSite({ root: process.argv[2] });
const byPath = new Map(bundle.documents.map(doc => [doc.path, doc]));
const index = byPath.get('index.md');
const paths = index ? new Set(index.links.map(link => link.targetPath)) : byPath.keys();

const documents = [];
for (const path of paths) {
  const doc = byPath.get(path);
  if (doc?.kind === 'concept' && ['CV', 'Section', 'Entry'].includes(doc.type)) {
    // Preserve the original spacing between a heading and its date line.
    documents.push([doc.path, doc.metadata, doc.body]);
  }
}
process.stdout.write(JSON.stringify({ documents, warnings: bundle.warnings }));
