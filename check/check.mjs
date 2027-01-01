/**
 * What must hold before anything of this repository is published: only the real town, nothing of somebody else's, no
 * private details, and nothing missing.
 *   npm run check
 * Words which may not appear and are themselves private stand in check/private.txt (one a line, not in the repository).
 */
import fs from 'node:fs'
import path from 'node:path'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..'), at = (f) => path.join(ROOT, f), read = (f) => JSON.parse(fs.readFileSync(at(f), 'utf8')), TOWN = 'web/public/town'
const faults = [], fault = (s) => faults.push(s), walk = (d) => (fs.existsSync(at(d)) ? fs.readdirSync(at(d), { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(`${d}/${e.name}`) : [`${d}/${e.name}`])) : [])
const glb = (f) => { const b = fs.readFileSync(at(f)); return JSON.parse(b.subarray(20, 20 + b.readUInt32LE(12))) }

// ---- the models: nothing from the games, no statue under copyright ----
const GAME = /dungeon|tunnel|stola|adit|boss|npc|enemy|weapon|quest|darkplate|interior|sbrat|(^|_)sen(_|$)|hero/i
for (const f of [...walk('assets'), ...walk(`${TOWN}/places`)].filter((f) => f.endsWith('.glb'))) { const j = glb(f); for (const k of ['nodes', 'meshes', 'materials', 'images']) for (const { name } of j[k] ?? []) if (GAME.test(name ?? '')) fault(`${f}: ${k} ${name}`) }
// what stands here is measured or modelled after photos: no lamp by guess, no plan which is not built (the rotunda has a lantern of its own, Lantern_post.001)
for (const f of [...walk('assets'), ...walk(`${TOWN}/places`)]) {
  if (f.endsWith('.glb')) for (const { name } of glb(f).nodes ?? []) if (/^Lantern_(post|head|nn)_|_nn_/.test(name ?? '') || (f.startsWith(TOWN) && /^Portal_/.test(name ?? ''))) fault(`${f}: ${name} is not real`)
  if (f.endsWith('/world.json')) { const n = read(f).lamps?.length; if (n) fault(`${f}: ${n} lamps nobody has mapped`) }
}

// ---- the map: places, not people ----
const TITLE = /(^|[\s,])(Ing|Mgr|Bc|MUDr|MVDr|MDDr|JUDr|PhDr|PharmDr|RNDr|DiS)\./
for (const [f, list] of [['map/town.json', Object.values(read('map/town.json')).filter(Array.isArray).flat()], [`${TOWN}/names.json`, fs.existsSync(at(`${TOWN}/names.json`)) ? read(`${TOWN}/names.json`).places.map((p) => ({ tags: { name: p.name } })) : []]])
  for (const { tags = {} } of list) for (const [k, v] of Object.entries(tags)) { if (/phone|email|website|^contact|operator|^owner|^note|^fixme/.test(k)) fault(`${f}: ${k}=${v}`); if (k === 'name' && TITLE.test(v)) fault(`${f}: a person's name: ${v}`) }

// ---- the baked town is whole ----
if (fs.existsSync(at(TOWN))) {
  const need = ['ground.bin.gz', 'around.bin.gz', 'around.webp', 'houses/far.glb', 'trees.json', 'houses.json', 'bridges.json', 'power.json', 'names.json', 'squares.json', 'places.json']; for (const f of need) if (!fs.existsSync(at(`${TOWN}/${f}`))) fault(`${TOWN}/${f} is missing`)
  if (!faults.length) {
    const { land, houses: built } = read(`${TOWN}/squares.json`); for (const [i, j] of built) for (const e of ['glb', 'webp']) if (!fs.existsSync(at(`${TOWN}/houses/${i}_${j}.${e}`))) fault(`houses/${i}_${j}.${e} is missing`)
    for (const p of read(`${TOWN}/places.json`)) for (const f of [`${p.zone}.glb`, ...(p.roof ? [`${p.zone}_roof.glb`, `${p.zone}_roof.webp`] : [])]) if (!fs.existsSync(at(`${TOWN}/places/${f}`))) fault(`places/${f} is missing`)
    for (const [i, j] of land) for (const f of [`ground/${i}_${j}.webp`, `wide/${i >> 3}_${j >> 3}.webp`]) if (!fs.existsSync(at(`${TOWN}/${f}`))) fault(`${f} is missing`)
    if (land.length < 591) fault(`only ${land.length} squares`)
    const houses = read(`${TOWN}/houses.json`); if (houses.length < 7350) fault(`only ${houses.length} houses`);
    // what no longer stands is not built, and a house newer than the survey says so on its card
    const surface = read('map/surface.json'); for (const h of houses) { const q = surface[h.id] ?? {}; if (q.gone) fault(`house ${h.id} does not stand any more`); if (!!q.new !== !!(h.src & 16) && !(h.src & 4)) fault(`house ${h.id}: newer than the survey or not?`) }
    // every measured bridge is built, lies over something and does not lead through a house
    const spans = read(`${TOWN}/bridges.json`), ids = (l) => l.map((b) => b.id).sort().join(); if (ids(spans) !== ids(read('map/bridges.json'))) fault('bridges.json is not the same as map/bridges.json')
    const inside = (p, x, y) => { let odd = false; for (let i = 0, j = p.length - 2; i < p.length; j = i, i += 2) if (p[i + 1] > y !== p[j + 1] > y && x < ((p[j] - p[i]) * (y - p[i + 1])) / (p[j + 1] - p[i + 1]) + p[i]) odd = !odd; return odd }
    for (const b of spans) {
      if (!(b.high >= 1 && b.high < 12) || !(b.wide >= 1.5 && b.wide < 40) || !(b.long > 3 && b.long < 150)) fault(`bridge ${b.id}: ${b.wide} × ${b.long} m, ${b.high} m high`)
      for (const c of b.cuts) for (const k of [0.1, 0.3, 0.5, 0.7, 0.9]) { const x = c[0] + (c[3] - c[0]) * k, y = c[1] + (c[4] - c[1]) * k, h = houses.find((q) => !(q.src & 32) && Math.abs(q.pts[0] - x) < 200 && Math.abs(q.pts[1] - y) < 200 && inside(q.pts, x, y)); if (h) fault(`bridge ${b.id} leads through the house ${h.id}`) }
    }
    // the power lines are those of the map, and no tree grows in a house which the map of the trees did not know, nor in the yard of a substation
    const lines = read(`${TOWN}/power.json`); if (JSON.stringify(lines) !== JSON.stringify(read('map/power.json'))) fault('power.json is not the same as map/power.json')
    if (lines.poles.length < 300 || lines.spans.length < 270) fault(`only ${lines.poles.length} poles and ${lines.spans.length} spans`)
    for (const [a, b] of lines.spans) { const p = lines.poles[a], q = lines.poles[b]; if (!p || !q || Math.hypot(p.at[0] - q.at[0], p.at[1] - q.at[1]) > 450) fault(`a wire from pole ${p?.id} to ${q?.id}`) }
    for (const p of lines.poles) if (!(p.h > 5 && p.h < 45)) fault(`pole ${p.id} is ${p.h} m high`)
    const late = [...houses.filter((h) => !h.what && (/^[bz]/.test(h.id) || h.src & 16)).map((h) => [h.id, h.pts]), ...lines.yards.map((y) => ['a substation', y.flat()])].map(([id, p]) => { const xs = p.filter((_, i) => !(i % 2)), ys = p.filter((_, i) => i % 2); return [id, p, Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)] })
    for (const [x, y] of read(`${TOWN}/trees.json`)) for (const [id, p, x0, x1, y0, y1] of late) if (x > x0 && x < x1 && y > y0 && y < y1 && inside(p, x, y)) fault(`a tree at ${x}, ${y} grows in ${id}`)
    for (const c of read('map/chimneys.json')) if (!houses.some((h) => h.id === c.id && h.what)) fault(`chimney ${c.id} is not built`)
    for (const h of houses) if (!(h.src & 12) && h.high > 60) fault(`house ${h.id} is ${h.high} m high`)
  }
}

// ---- words of the private list and keys, in everything git knows and in what goes to the web ----
const files = [...new Set([...execFileSync('git', ['ls-files', '-co', '--exclude-standard'], { cwd: ROOT, encoding: 'utf8' }).split('\n').filter(Boolean), ...walk('dist').filter((f) => !/\.(webp|gz)$/.test(f))])], words = fs.existsSync(at('check/private.txt')) ? fs.readFileSync(at('check/private.txt'), 'utf8').split('\n').map((w) => w.trim()).filter(Boolean) : []
const KEY = /-----BEGIN [A-Z ]*PRIVATE KEY|\bgh[pousr]_\w{30,}|\bsk-[\w-]{20,}|\bAKIA[0-9A-Z]{16}\b|\/home\/[a-z]+\//
for (const f of files) {
  if (!fs.existsSync(at(f)) || f === 'check/private.txt') continue
  const text = fs.readFileSync(at(f), 'latin1'), k = KEY.exec(text); if (k) fault(`${f}: ${k[0].slice(0, 24)}`)
  const plain = Buffer.from(text, 'latin1').toString('utf8'); for (const w of words) if (plain.includes(w)) fault(`${f}: a word of the private list`)
}

if (faults.length) { console.error(`${faults.length} faults\n${faults.slice(0, 40).join('\n')}`); process.exit(1) }
console.log(`fit to be published: ${files.length} files read, ${words.length} private words watched${words.length ? '' : ' (check/private.txt is missing)'}`)
