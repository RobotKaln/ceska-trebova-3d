/**
 * The map of the town (map/) and questions about it. The frame of the map: x east, y north, z up, metres from the middle
 * of Staré náměstí. Files for the browser are y up: a point (x, y, z) of the map stands at (x, z, −y) there.
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { HANDMADE } from './places.list.mjs'

export const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..'), OUT = path.join(ROOT, 'web/public/town')
const read = (f) => JSON.parse(fs.readFileSync(path.join(ROOT, f), 'utf8'))
export const town = read('map/town.json'), trees = read('map/trees.json'), looks = read('map/looks.json'), lean = read('map/lean.json')
// a reservoir buried under the trees of Javorka is a building only for the register
town.houses = town.houses.filter((h) => h.id !== 'w279713459')

// ---- measured, but not the house: over a small building the laser saw the crown of a tree or the eaves of a neighbour ----
const sizeOf = (r) => Math.abs(r.reduce((s, a, i) => { const b = r[(i + 1) % r.length]; return s + a[0] * b[1] - b[0] * a[1] }, 0)) / 2
for (const h of town.houses) {
  const garage = /^garages?$/.test(h.tags.building), most = garage ? 4.5 : 6
  if (HANDMADE.has(h.id) || !(h.h > most) || sizeOf(h.pts) > 48 || !(looks[h.id]?.leaves || h.h > 2.2 * h.hm || (garage && h.hm <= 4) || (!h.roof && h.h > 7 && h.h > 1.3 * h.hm))) continue
  h.h = h.hm >= 2.2 && h.hm <= most - 0.5 ? h.hm : 2.8; h.hm = h.h; h.roof = null; h.guessed = true
}

export const TILE = 128, BOX = { x0: -1280, y0: -1024, x1: 896, y1: 768 }
export const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), round = (v, k = 100) => Math.round(v * k) / k
export const middle = (r) => [0, 1].map((k) => r.reduce((s, p) => s + p[k], 0) / r.length)
export const inBox = (x, y) => x >= BOX.x0 && x < BOX.x1 && y >= BOX.y0 && y < BOX.y1
export const tileOf = (x, y) => [Math.floor(x / TILE), Math.floor(y / TILE)]

const info = read('map/ground.json'), file = fs.readFileSync(path.join(ROOT, 'map/ground.i16')), lidar = new Int16Array(file.buffer.slice(file.byteOffset, file.byteOffset + file.byteLength))
/** the measured height of the ground */
export function ground(x, y) {
  const gx = clamp((x - info.x0) / info.step, 0, info.nx - 1.001), gy = clamp((y - info.y0) / info.step, 0, info.ny - 1.001), i = Math.floor(gx), j = Math.floor(gy), u = gx - i, v = gy - j, k = j * info.nx + i
  return ((lidar[k] * (1 - u) + lidar[k + 1] * u) * (1 - v) + (lidar[k + info.nx] * (1 - u) + lidar[k + info.nx + 1] * u) * v) * info.unit
}

// ---- which house stands where ----
const S = 0.5, cols = (BOX.x1 - BOX.x0) / S, rows = (BOX.y1 - BOX.y0) / S, owner = new Int16Array(cols * rows).fill(-1)
town.houses.forEach((h, n) => {
  if (h.tags.building === 'roof') return
  const r = h.pts, ys = r.map((p) => p[1])
  for (let j = Math.max(0, Math.ceil((Math.min(...ys) - BOX.y0) / S - 0.5)); j < rows && BOX.y0 + (j + 0.5) * S <= Math.max(...ys); j++) {
    const y = BOX.y0 + (j + 0.5) * S, xs = []
    for (let i = 0; i < r.length; i++) { const a = r[i], b = r[(i + 1) % r.length]; if ((a[1] > y) !== (b[1] > y)) xs.push(a[0] + ((y - a[1]) * (b[0] - a[0])) / (b[1] - a[1])) }
    xs.sort((a, b) => a - b)
    for (let k = 0; k + 1 < xs.length; k += 2) for (let i = Math.max(0, Math.ceil((xs[k] - BOX.x0) / S - 0.5)); i < cols && BOX.x0 + (i + 0.5) * S <= xs[k + 1]; i++) owner[j * cols + i] = n
  }
})
/** index of the house at a place, or −1 */
export const who = (x, y) => { const i = Math.floor((x - BOX.x0) / S), j = Math.floor((y - BOX.y0) / S); return i < 0 || j < 0 || i >= cols || j >= rows ? -1 : owner[j * cols + i] }
/** height of the eaves of a house, over the square */
export const eave = (n) => { const h = town.houses[n]; return h.roof ? (h.roof[0] > 0.5 ? (h.roof[3] + h.roof[4]) / 2 : h.roof[3]) : h.base + (h.h ?? 3) * 0.66 }

// ---- how the photo leans ----
const placed = town.houses.map((h, n) => [n, middle(h.pts)]).filter(([n]) => town.houses[n].id in lean.houses)
/** how far aside the photo draws a point one metre above the ground of this place: [east, north] */
export function leanAt(x, y, id) {
  let pic = lean.houses[id]
  if (pic === undefined) { let best = Infinity; for (const [n, [a, b]] of placed) { const d = (a - x) ** 2 + (b - y) ** 2; if (d < best) { best = d; pic = lean.houses[town.houses[n].id] } } }
  const [a, b] = lean.places[pic]
  return [(x - a) / lean.height, (y - b) / lean.height]
}

// ---- addresses: the number of a house and its street ----
export const address = new Map()
for (const p of town.points) { const n = p.tags['addr:housenumber'] && who(...p.at); if (n >= 0 && n !== '') { const s = [p.tags['addr:housenumber'], p.tags['addr:street'] ?? '']; if (!address.has(n)) address.set(n, []); address.get(n).push(s) } }
