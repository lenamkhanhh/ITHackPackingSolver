// Reproduce the public demo's JSON-import behavior using only inspected pure functions.
// This does not run the web application, submit a layout, or invoke an official checker.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const bundle = fs.readFileSync(path.join(__dirname, 'sources', 'demo_bundle.js'), 'utf8');
const names = ['Xt', 'gt', 'sn', 're', 'Se', 'rs'];
const functions = names.map(name => {
  const start = bundle.indexOf(`function ${name}(`);
  if (start < 0) throw new Error(`Missing inspected function ${name}`);
  const bodyStart = bundle.indexOf('{', start);
  let depth = 0;
  for (let i = bodyStart; i < bundle.length; i++) {
    if (bundle[i] === '{') depth++;
    if (bundle[i] === '}' && --depth === 0) return bundle.slice(start, i + 1);
  }
  throw new Error(`Unclosed function ${name}`);
});
const program = `const Nt=new WeakMap();\n${functions.join('\n')}\n` + `
const piece={polygon:[[0,0],[60,0],[60,80],[0,80]]};
JSON.stringify([0,37,90,180,270].map(angle=>({
  angle_degrees:angle,
  standard_vertices_only_accepted:rs(piece,{vertices:re(piece.polygon,angle,100,100)})!==null
})));`;
const results = JSON.parse(vm.runInNewContext(program, {}, {timeout: 1000}));
const report = {scope:'Inspected pure demo import functions only; not the official contest checker.', results};
fs.writeFileSync(path.join(__dirname, 'demo_import_check.json'), JSON.stringify(report, null, 2));
console.log(JSON.stringify(report, null, 2));
