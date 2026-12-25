// Draft FreeSewing v4 designs for standard size models and export every visible part's seam outline
// (net stitching line, sa = 0), its grain angle, its cut-on-fold line and the FreeSewing cut list.
//
//   node export_freesewing.mjs <jobs.json> <out_dir>
//
// jobs.json: [{"key": "hugo_m40", "design": "hugo", "group": "cisMaleAdult", "size": "40",
//              "options": {...}}, ...]
// Output: <out_dir>/<key>.json (one file per job). Coordinates are FreeSewing's own (mm, y axis down).
import fs from 'node:fs'
import path from 'node:path'
import * as models from '@freesewing/models'

const [, , jobsPath, outDir] = process.argv
const jobs = JSON.parse(fs.readFileSync(jobsPath, 'utf8').replace(/^\uFEFF/, ''))
fs.mkdirSync(outDir, { recursive: true })

const pt = (p) => (p ? [p.x, p.y] : null)

function exportOps(pathObj) {
  return pathObj.ops.map((op) => {
    if (op.type === 'curve') return { type: 'curve', cp1: pt(op.cp1), cp2: pt(op.cp2), to: pt(op.to) }
    if (op.type === 'close') return { type: 'close' }
    return { type: op.type, to: pt(op.to) }
  })
}

const designCache = {}
async function loadDesign(name) {
  if (!designCache[name]) {
    const mod = await import(`@freesewing/${name}`)
    const cls = Object.values(mod).find((v) => typeof v === 'function' && v.designConfig)
      || mod[name.charAt(0).toUpperCase() + name.slice(1)]
    const version = JSON.parse(
      fs.readFileSync(path.join('node_modules', '@freesewing', name, 'package.json'), 'utf8')
    ).version
    designCache[name] = { cls, version }
  }
  return designCache[name]
}

for (const job of jobs) {
  const { cls, version } = await loadDesign(job.design)
  const measurements = job.measurements || (job.group ? models[job.group][job.size] : {})
  const settings = {
    measurements,
    sa: 0,
    expand: true,
    complete: true,
    paperless: false,
    units: 'metric',
    options: job.options || {},
  }
  const record = { key: job.key, design: job.design, version, group: job.group || null,
    size: job.size || null, measurements, options: job.options || {}, parts: [], errors: [] }
  try {
    const pattern = new cls(settings)
    pattern.draft()
    const store = pattern.setStores[0]
    record.errors = store.logs.error.map(String)
    record.warnings = store.logs.warn.map(String).slice(0, 20)
    const cut = store.cutlist || {}
    for (const [name, part] of Object.entries(pattern.parts[0])) {
      if (part.hidden) continue
      const seam = part.paths.seam
      if (!seam || seam.hidden) continue
      const grainPath = Object.entries(part.paths).find(([k]) => k.startsWith('__macro_grainline'))
      const foldPath = Object.entries(part.paths).find(([k]) => k.startsWith('__macro_cutonfold'))
      record.parts.push({
        name,
        seam: exportOps(seam),
        cutlist: cut[name] || null,
        grainline: grainPath ? [pt(grainPath[1].ops[0].to), pt(grainPath[1].ops[grainPath[1].ops.length - 1].to)] : null,
        foldline: foldPath ? exportOps(foldPath[1]) : null,
      })
    }
  } catch (err) {
    record.errors.push(String(err && err.stack ? err.stack : err))
  }
  fs.writeFileSync(path.join(outDir, `${job.key}.json`), JSON.stringify(record))
  console.log(`${job.key}: parts=${record.parts.length} errors=${record.errors.length}`)
}
