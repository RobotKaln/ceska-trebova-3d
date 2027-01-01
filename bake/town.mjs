/**
 * Bakes the houses of the whole town: map/ and the photo in cache/ -> web/public/town/.
 *   node bake/town.mjs [i,j …]       only these squares
 * One file for each square of 128 m with its roofs (the photo laid on them), walls and sketched windows.
 */
import fs from 'node:fs'
import path from 'node:path'
import { OUT, TILE, address, eave, ground, inTown, leanAt, looks, middle, round, tileOf, town, who } from './map.mjs'
import { PLAIN, house } from './houses.mjs'
import { bin, face, write } from './glb.mjs'
import { picture } from './picture.mjs'
import { BEHIND, HANDMADE, behind } from './places.list.mjs'

const only = process.argv.slice(2), t0 = Date.now(), squares = new Map(), cards = []
const linear = (hex) => [1, 3, 5].map((i) => (Number.parseInt(hex.slice(i, i + 2), 16) / 255) ** 2.2)
town.houses.forEach((h, n) => { const m = middle(h.pts); if (!inTown(...m)) return; const k = tileOf(...m).join(); if (!squares.has(k)) squares.set(k, []); squares.get(k).push(n) })

// ---- the cards of the houses, the streets and the places one can look for ----
town.houses.forEach((h, n) => {
  const look = looks[h.id] ?? {}, byHand = HANDMADE.has(h.id); if (!inTown(...middle(h.pts))) return
  const card = { id: h.id, pts: h.pts.flat().map((v) => round(v, 10)), base: round(h.base, 10) }
  const a = address.get(n); if (a) { card.no = [...new Set(a.map((q) => q[0]))].join(', '); card.street = [...new Set(a.map((q) => q[1]).filter(Boolean))].join(', ') }
  // the register often says one storey where there are more: what the height rules out is left out
  const levels = +h.tags['building:levels']; if (levels && !(h.h > levels * 3.7 + 6.5)) card.levels = levels; if (h.tags.start_date) card.since = since(h.tags.start_date); if (h.h) card.high = round(h.h, 10)
  card.src = (h.roof ? 1 : 0) | (look.wall ? 2 : 0) | (byHand || BEHIND[h.id] ? 4 : 0) | (h.guessed ? 8 : 0); cards.push(card)
})
/** the register sorts older houses into periods and writes the last day of the period, which is not a year of building */
function since(date) { const ends = [1919, 1945, 1960, 1970, 1980, 1990, 2000], y = +date.slice(0, 4), k = date.slice(4) === '-12-31' ? ends.indexOf(y) : -1; return k < 0 ? String(y) : k ? `${ends[k - 1] + 1} až ${y}` : '1919 nebo dříve' }
const streets = new Map(), PUBLIC = /^(school|library|townhall|clinic|hospital|place_of_worship|post_office|bus_station|social_facility|theatre|community_centre|kindergarten)$/, places = new Map()
for (const s of town.streets) if (s.tags.name) { if (!streets.has(s.tags.name)) streets.set(s.tags.name, []); streets.get(s.tags.name).push(s.pts) }
for (const { tags, at, pts } of [...town.points, ...town.houses, ...town.areas]) {
  const p = at ?? middle(pts); if (!tags.name || !inTown(...p) || tags.information || !(tags.historic || tags.railway === 'station' || tags.tourism === 'artwork' || tags.tourism === 'museum' || tags.leisure === 'park' || PUBLIC.test(tags.amenity ?? ''))) continue
  if (!places.has(tags.name)) places.set(tags.name, p.map((v) => round(v, 10)))
}
if (!only.length) {
  fs.mkdirSync(OUT, { recursive: true }); fs.writeFileSync(path.join(OUT, 'houses.json'), JSON.stringify(cards))
  fs.writeFileSync(path.join(OUT, 'names.json'), JSON.stringify({ streets: [...streets].map(([name, lines]) => ({ name, lines: lines.map((l) => l.flat().map((v) => Math.round(v))) })), places: [...places].map(([name, at]) => ({ name, at })) }))
}

const SHARE = process.env.SHARE?.split('/').map(Number), index = []; let triangles = 0, bytes = 0, built = 0
if (!only.length && !SHARE) fs.rmSync(path.join(OUT, 'houses'), { recursive: true, force: true })
let turn = 0
for (const [key, list] of squares) {
  const skip = (only.length && !only.includes(key)) || (SHARE && turn++ % SHARE[1] !== SHARE[0])
  if (skip) continue
  const parts = { roof: bin(), wall: bin(), window: bin() }, rings = [], box = [Infinity, Infinity, -Infinity, -Infinity], [i, j] = key.split(',').map(Number)
  for (const n of list) {
    const half = BEHIND[town.houses[n].id], whole = town.houses[n], h = half ? { ...whole, pts: behind(whole.pts, half), roof: [0, whole.roof?.[1] ?? 0, whole.roof?.[2] ?? null, half.eave, half.ridge] } : whole, look = looks[h.id] ?? {}, m = middle(h.pts), byHand = HANDMADE.has(h.id)
    if (byHand) continue
    const lean = leanAt(...m, h.id), wall = look.wall ? linear(look.wall) : PLAIN, known = look.wall ? 1 : 0.5, sure = h.roof ? 1 : 0.5
    const on = ([x, y, z]) => { const up = z - ground(x, y), q = [x + lean[0] * up, y + lean[1] * up]; box[0] = Math.min(box[0], q[0]); box[1] = Math.min(box[1], q[1]); box[2] = Math.max(box[2], q[0]); box[3] = Math.max(box[3], q[1]); return q }
    const got = house(h, n, { ground, who, eave }, wall, look.roof ? linear(look.roof) : [0.3, 0.28, 0.27], (kind, pts, dir, colour) => {
      if (kind === 'roof') { const q = pts.map(on); rings.push(q); face(parts.roof, pts, dir, q, pts.map(() => [1, 1, 1, sure])) }
      else if (kind === 'window') face(parts.window, pts, dir, [[0, 1], [1, 1], [1, 0], [0, 0]])
      else face(parts.wall, pts, dir, null, colour.map((c) => [...c, known]))
    })
    if (got) built++
  }
  if (!parts.roof.p.length) continue
  const b = [box[0] - 0.5, box[1] - 0.5, box[2] + 0.5, box[3] + 0.5], uv = parts.roof.uv
  for (let k = 0; k < uv.length; k += 2) { uv[k] = (uv[k] - b[0]) / (b[2] - b[0]); uv[k + 1] = (b[3] - uv[k + 1]) / (b[3] - b[1]) }
  const made = await write(path.join(OUT, `houses/${i}_${j}.glb`), parts, [(i + 0.5) * TILE, (j + 0.5) * TILE])
  fs.writeFileSync(path.join(OUT, `houses/${i}_${j}.webp`), await picture(b, rings))
  triangles += made.count; bytes += made.bytes + fs.statSync(path.join(OUT, `houses/${i}_${j}.webp`)).size; index.push([i, j])
}
// the squares which have a file: one with nothing but hand-made houses has none. Of several shares the last one to finish sees them all
if (!only.length) fs.writeFileSync(path.join(OUT, 'squares.json'), JSON.stringify([...squares.keys()].filter((k) => fs.existsSync(path.join(OUT, `houses/${k.replace(',', '_')}.glb`))).map((k) => k.split(',').map(Number)).sort((a, b) => a[0] - b[0] || a[1] - b[1])))
console.log(`${built} houses in ${index.length} squares, ${triangles} triangles, ${(bytes / 1e6).toFixed(1)} MB, ${Math.round((Date.now() - t0) / 1000)} s`)
