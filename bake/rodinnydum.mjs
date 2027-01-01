/**
 * Builds a family house in Parník from its measured sizes: -> assets/rodinnydum/rodinnydum.glb.
 *   node bake/rodinnydum.mjs
 * The plan is the one of the register. What can be seen from the street (walls, windows, doors, the front of the roof, the fence) is measured
 * on four photos taken there in December 2026, with an error of a few centimetres. The back is known only from above: where the roof ends
 * and how high the flat part is says the surface of June 2024, its walls are plain because nobody has seen them.
 * Axes of the house, in metres: x along the street, y up from the floor of the garage, z towards the street.
 */
import fs from 'node:fs'
import path from 'node:path'
import sharp from 'sharp'
import { ShapeUtils, Vector2 } from 'three'
import { ROOT, ground } from './map.mjs'
import { bin, face, write } from './glb.mjs'

/** the corner of the garage wall and the house in the town, the floor of the garage over the zero of the town, the direction of the street */
const AT = [-810.37, 220.48], FLOOR = 12.05, ALONG = [0.2592, 0.9658]
const place = ([x, y, z]) => [AT[0] + x * ALONG[0] + z * ALONG[1], AT[1] + x * ALONG[1] - z * ALONG[0], y]
const W = 8.373, D = 5.368, BACK = -5.99, LEFT = -5.6, WING = -2.13, TOP = 4.16, FLAT = 3.05, RIDGE = 8.25
const garage = { l: -4.846, r: -2.532, b: 0, t: 1.917 }, door = { l: -1.322, r: -0.426, b: -0.12, t: 2.055, arch: 1.61 }
const linear = (hex) => [1, 3, 5].map((i) => { const v = Number.parseInt(hex.slice(i, i + 2), 16) / 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4 })
const parts = {}, part = (name) => (parts[name] ??= bin())
const WHITE = '#e9e8e4', BAND = '#f2f1ee', TRIM = '#30373d', FRAME = '#fbfbf9', GLASS = '#3b464e', GREY = '#77736c'

/** A flat polygon which looks along `look`. Without a picture it has a colour; with one, `uv` says where on it a corner lies, or the picture repeats each `tile` metres. */
function poly(pts, look, { colour, picture, tile, uv, holes = [] }) {
  const d = [0, 1, 2].map((k) => Math.abs(look[k])), drop = d.indexOf(Math.max(...d)), keep = [0, 1, 2].filter((k) => k !== drop), flat = (p) => new Vector2(p[keep[0]], p[keep[1]]), all = [pts, ...holes].flat(), n = Math.hypot(...look)
  const b = part(picture ?? 'Walls'), c = [...linear(colour ?? '#ffffff'), 1], q = place(look), o = place([0, 0, 0]), towards = q.map((v, k) => v - o[k])
  // along the face and up it, so that bricks and tiles lie level
  const u = drop === 1 && d[1] / n > 0.999 ? [1, 0, 0] : [look[2], 0, -look[0]].map((v, _, a) => v / Math.hypot(...a)), v = [look[1] * u[2] - look[2] * u[1], look[2] * u[0] - look[0] * u[2], look[0] * u[1] - look[1] * u[0]].map((e) => e / n), dot = (a, e) => a[0] * e[0] + a[1] * e[1] + a[2] * e[2]
  if (picture === 'Shingles') poly(pts, look.map((c) => -c), { colour: TRIM })   // the roof seen from below
  const map = uv ?? ((p) => [dot(p, u) / tile[0], dot(p, v) / tile[1]])
  for (const t of ShapeUtils.triangulateShape(pts.map(flat), holes.map((h) => h.map(flat)))) face(b, t.map((i) => place(all[i])), towards, picture ? t.map((i) => map(all[i])) : null, picture ? null : t.map(() => c))
}
function box(x0, x1, y0, y1, z0, z1, colour) {
  const s = { colour }
  for (const [a, e] of [[z1, 1], [z0, -1]]) poly([[x0, y0, a], [x1, y0, a], [x1, y1, a], [x0, y1, a]], [0, 0, e], s)
  for (const [a, e] of [[x1, 1], [x0, -1]]) poly([[a, y0, z0], [a, y0, z1], [a, y1, z1], [a, y1, z0]], [e, 0, 0], s)
  for (const [a, e] of [[y1, 1], [y0, -1]]) poly([[x0, a, z0], [x1, a, z0], [x1, a, z1], [x0, a, z1]], [0, e, 0], s)
}
/** the edge of an opening, with a round head when it has one */
const edge = ({ l, r, b, t, arch }) => [[l, b], [r, b], ...(arch === undefined ? [[r, t], [l, t]] : Array.from({ length: 17 }, (_, i) => { const a = (i / 16) * Math.PI; return [(l + r) / 2 + ((r - l) / 2) * Math.cos(a), arch + (t - arch) * Math.sin(a)] }))]
/** a wall with openings; `at` turns (along, up, how deep inside) into a place, `look` is where the wall looks */
function wall(outline, openings, at, look, skin) { poly(outline.map(([a, y]) => at(a, y, 0)), look, { ...skin, holes: openings.map((h) => edge(h).map(([a, y]) => at(a, y, 0))) }) }
/** the sides of an opening between the face of the wall and what closes it */
function reveal(h, at, deep, colour) {
  const e = edge(h), mid = [(h.l + h.r) / 2, (h.b + h.t) / 2]
  e.forEach((p, i) => { const q = e[(i + 1) % e.length], a = at(...p, 0), c = at((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, 0), m = at(...mid, 0), n = [q[1] - p[1], p[0] - q[0]], s = Math.sign((mid[0] - p[0]) * n[0] + (mid[1] - p[1]) * n[1]), to = at(p[0] + n[0] * s, p[1] + n[1] * s, 0); if (c && m) poly([a, at(...q, 0), at(...q, deep), at(...p, deep)], to.map((v, k) => v - a[k]), { colour }) })
}
function window(h, at, look, { deep = 0.17, cross = true, band = 0.16 } = {}) {
  const { l, r, b, t } = h, f = 0.075, bar = (a0, a1, y0, y1, d0, d1, colour) => { const p = at(a0, y0, d0), q = at(a1, y1, d1); box(Math.min(p[0], q[0]), Math.max(p[0], q[0]), y0, y1, Math.min(p[2], q[2]), Math.max(p[2], q[2]), colour) }
  reveal(h, at, deep, BAND); poly([at(l, b, deep), at(r, b, deep), at(r, t, deep), at(l, t, deep)], look, { colour: GLASS })
  bar(l - 0.03, r + 0.03, b - 0.02, b + 0.02, -0.05, deep - 0.05, TRIM)
  for (const [a0, a1, y0, y1] of [[l, l + f, b, t], [r - f, r, b, t], [l, r, b, b + f + 0.03], [l, r, t - f, t]]) bar(a0, a1, y0, y1, deep - 0.05, deep, FRAME)
  if (cross) for (const [a0, a1, y0, y1] of [[(l + r) / 2 - 0.016, (l + r) / 2 + 0.016, b, t], [l, r, (b + t) / 2 - 0.016, (b + t) / 2 + 0.016]]) bar(a0, a1, y0, y1, deep - 0.03, deep, FRAME)
  if (band) for (const [a0, a1, y0, y1] of [[l - band, l, b - band, t + band], [r, r + band, b - band, t + band], [l, r, t, t + band], [l, r, b - band, b]]) bar(a0, a1, y0, y1, -0.018, 0, BAND)
}

// ---- the front and the side of the house ----
const STONE = { picture: 'Stone', tile: [1.7, 0.85] }, TILES = { picture: 'Shingles', tile: [0.42, 0.42] }
const front = (a, y, d) => [a, y, D - d], low = (a, y, d) => [a, y, D - 0.05 - d], side = (a, y, d) => [d, y, a], out = [0, 0, 1], left = [-1, 0, 0]
const rooms = [[2.209, 3.269], [4.782, 5.858], [6.295, 7.377]].map(([l, r]) => ({ l, r, b: 1.126, t: 2.639 })), attic = { l: 1.699, r: 2.466, b: 4.006, t: 5.459 }, cellar = { l: 2.02, r: 2.75, b: -0.52, t: -0.1 }, slits = [{ l: 0.02, r: 0.38, b: 1.69, t: 2.75 }, { l: 1.7, r: 2.15, b: 1.627, t: 2.72 }]
wall([[0, 0.12], [W, 0.12], [W, 3.5], [0, 3.5]], rooms, front, out, { colour: WHITE }); rooms.forEach((h) => window(h, front, out))
wall([[-0.02, 3.7], [4.16, 3.7], [3.48, 5.33], [2.12, 6.62], [0.62, 5.33]], [attic], front, out, { colour: WHITE }); window(attic, front, out)
wall([[0, -1.3], [W, -1.3], [W, 0.12], [0, 0.12]], [cellar], low, out, STONE); window(cellar, low, out, { deep: 0.14, cross: false, band: 0 })
poly([[0, 0.12, D], [W, 0.12, D], [W, 0.12, D - 0.06], [0, 0.12, D - 0.06]], [0, -1, 0], { colour: WHITE })
wall([[0, 0.1], [D, 0.12], [D, 3.5], [0, 3.5]], slits, side, left, { colour: WHITE }); slits.forEach((h) => window(h, side, left, { deep: 0.2, cross: false, band: 0.07 }))
poly([[0.04, -1.3, 0], [0.04, -1.3, D - 0.05], [0.04, 0.12, D - 0.05], [0.04, 0.12, 0]], left, STONE)

// ---- the wall with the garage and the entrance ----
const back = (a, y, d) => [a, y, -d], FOOT = -0.45, onWall = (p) => [(p[0] - LEFT) / -LEFT, (TOP - p[1]) / (TOP - FOOT)], onto = (h) => (p) => [(p[0] - h.l) / (h.r - h.l), (h.t - p[1]) / (h.t - h.b)]
wall([[LEFT, FOOT], [0, FOOT], [0, 3.6], [WING, 3.6], [WING, TOP], [LEFT, TOP]], [garage, door], back, out, { picture: 'Brick', uv: onWall })
for (const [h, picture, deep] of [[garage, 'GarageDoor', 0.16], [door, 'EntranceDoor', 0.14]]) { reveal(h, back, deep, '#93876f'); poly(edge(h).map(([a, y]) => [a, y, -deep]), out, { picture, uv: onto(h) }) }
box(LEFT - 0.03, WING, TOP, TOP + 0.06, -0.28, 0.05, TRIM); poly([[LEFT, FLAT, -0.25], [WING, FLAT, -0.25], [WING, TOP, -0.25], [LEFT, TOP, -0.25]], [0, 0, -1], { colour: GREY })
box(-0.94, -0.76, 2.28, 2.56, 0, 0.16, TRIM)

// ---- the roof: a broken gable towards the street, crossed by the taller roof along it ----
const f = D + 0.12, e = D + 0.46, K = 0.8, zAt = (y) => e - (y - 3.52) / K, zr = zAt(RIDGE), knL = [0.6, 5.37], apex = [2.12, 6.7], knR = [3.5, 5.37], foot = [4.17, 3.86], up = [0, 1, 0.01]
const hip = apex[0] + (RIDGE - apex[1]) * ((apex[0] - knL[0]) / (apex[1] - knL[1])), wr = [[0.34, 3.6], [-0.44, 5.4], [-1.29, 6.32], [-2.14, 5.4], [-2.92, 3.6]], zw = wr[2][0]
/** how far along the street the left side of the roof is at a height */
const xl = (y) => (y < knL[1] ? -0.42 + ((y - 3.52) / (knL[1] - 3.52)) * (knL[0] + 0.42) : knL[0] + ((y - knL[1]) / (apex[1] - knL[1])) * (apex[0] - knL[0])), xw = xl(6.32)
poly([[-0.42, 3.52, e], [...knL, f], [...knL, zw], [-0.42, 3.52, zw]], [-1.85, 1.02, 0], TILES)
poly([[...knL, f], [...apex, f], [...apex, zAt(apex[1])], [hip, RIDGE, zr], [xw, 6.32, zw], [...knL, zw]], [-1.33, 1.52, 0], TILES)
poly([[...apex, f], [...knR, f], [...knR, zAt(knR[1])], [...apex, zAt(apex[1])]], [1.33, 1.38, 0], TILES)
poly([[...knR, f], [...foot, f], [...foot, zAt(foot[1])], [...knR, zAt(knR[1])]], [1.51, 0.67, 0], TILES)
poly([[...foot, zAt(foot[1])], [4.3, 3.52, e], [W, 3.52, e], [W, RIDGE, zr], [hip, RIDGE, zr], [...apex, zAt(apex[1])], [...knR, zAt(knR[1])]], [0, 1, K], TILES)
poly([[-0.42, 3.52, e], [4.3, 3.52, e], [4.18, 3.88, D], [-0.1, 3.88, D]], [0, 0.46, 0.36], TILES)
for (const q of [1, -1]) for (const t of [[[-0.42, 3.52, e], [...knL, f], [knL[0], knL[1], D]], [[-0.42, 3.52, e], [knL[0], knL[1], D], [-0.1, 3.88, D]]]) poly(t, [0.3 * q, -0.2 * q, q], { colour: TRIM })   // the edge of the roof beside the gable
// behind the ridge the roof goes down only in a corner at the neighbour's, the rest is cut off over the flat part
const cut = [8.1, 3.9], yb = RIDGE + K * (BACK - zr), plain = { colour: '#d9d7d1' }
poly([[cut[0], RIDGE, zr], [W, RIDGE, zr], [W, yb, BACK], [cut[1], yb, BACK]], [0, 1, -K], TILES)
poly([[cut[0], RIDGE, zr], [cut[1], yb, BACK], [cut[1], FLAT, BACK], [cut[0], FLAT, zr]], [BACK - zr, 0, cut[0] - cut[1]], plain)
poly([[hip, RIDGE, zr], [cut[0], RIDGE, zr], [cut[0], FLAT, zr], [hip, FLAT, zr]], [0, 0, -1], plain)
poly([[hip, RIDGE, zr], [xw, 6.32, zw], [xw, FLAT, zw], [hip, FLAT, zr]], [zr - zw, 0, xw - hip], plain)
// the small roof over the entrance
for (let i = 0; i < 4; i++) { const [a, c] = [wr[i], wr[i + 1]], x = (y) => (i < 2 ? xl(y) + 0.05 : xw); poly([[WING, a[1], a[0]], [x(a[1]), a[1], a[0]], [x(c[1]), c[1], c[0]], [WING, c[1], c[0]]], [0, Math.abs(c[0] - a[0]), (i < 2 ? 1 : -1) * Math.abs(c[1] - a[1])], TILES) }
poly(wr.map(([z, y]) => [WING, y, z]), left, { colour: WHITE }); poly(wr.slice(2).concat([[zw, 3.6]]).map(([z, y]) => [xw, y, z]), [1, 0, 0], plain)
for (const x of [WING, xw]) poly([[x, FLAT, -2.92], [x, FLAT, x === xw ? zw : -0.25], [x, 3.6, x === xw ? zw : -0.25], [x, 3.6, -2.92]], [x === xw ? 1 : -1, 0, 0], plain)
poly([[WING, FLAT, -2.92], [xw, FLAT, -2.92], [xw, 3.6, -2.92], [WING, 3.6, -2.92]], [0, 0, -1], plain)
// the flat part and the walls at the back
poly([[LEFT, FLAT, -0.25], [0, FLAT, -0.25], [cut[0], FLAT, zr], [cut[1], FLAT, BACK], [-2, FLAT, BACK], [-2, FLAT, -6.87], [-5.77, FLAT, -6.87]], up, { colour: '#7d7a78' })
poly([[-2, -1, BACK], [W, -1, BACK], [W, yb, BACK], [cut[1], yb, BACK], [cut[1], FLAT, BACK], [-2, FLAT, BACK]], [0, 0, -1], plain)
poly([[W, -1, D], [W, -1, BACK], [W, yb, BACK], [W, RIDGE, zr], [W, 3.52, e], [W, 3.52, D]], [1, 0, 0], plain)
poly([[-2, -1, BACK], [-2, -1, -6.87], [-2, FLAT, -6.87], [-2, FLAT, BACK]], [1, 0, 0], plain); poly([[-2, -1, -6.87], [-5.77, -1, -6.87], [-5.77, FLAT, -6.87], [-2, FLAT, -6.87]], [0, 0, -1], plain)
poly([[-5.77, -1, -6.87], [LEFT, -1, -0.25], [LEFT, FLAT, -0.25], [-5.77, FLAT, -6.87]], left, { colour: GREY }); poly([[LEFT, -1, -0.25], [LEFT, -1, 0], [LEFT, TOP, 0], [LEFT, TOP, -0.25]], left, { colour: GREY })
// the boards of the gable, soffits, gutters, the pipe, roof windows, the chimney, the guard against snow
for (const [a, c] of [[[-0.02, 3.78], [0.64, 5.3]], [[0.64, 5.3], [2.12, 6.6]], [[2.12, 6.6], [3.46, 5.3]], [[3.46, 5.3], [4.12, 3.78]]]) {
  const l = Math.hypot(c[0] - a[0], c[1] - a[1]), n = [-(c[1] - a[1]) / l, (c[0] - a[0]) / l], q = [[a, 1], [c, 1], [c, -1], [a, -1]].map(([p, s]) => [p[0] + n[0] * 0.095 * s, p[1] + n[1] * 0.095 * s]); poly(q.map((p) => [...p, D + 0.14]), out, { colour: TRIM }); poly([[...q[3], D], [...q[2], D], [...q[2], D + 0.14], [...q[3], D + 0.14]], [-n[0], -n[1], 0], { colour: TRIM })
}
box(-0.4, W, 3.42, 3.52, D, e, TRIM); box(-0.4, 0, 3.42, 3.52, 0, D, TRIM); box(-0.52, W, 3.46, 3.58, e, e + 0.12, TRIM); box(-0.54, -0.42, 3.46, 3.58, 0.3, e + 0.12, TRIM); box(WING - 0.03, -0.42, 3.52, 3.64, 0.32, 0.44, TRIM); box(WING, 0, 3.45, 3.55, 0, 0.34, TRIM)
box(0.22, 0.32, -0.8, 3.45, D + 0.04, D + 0.14, TRIM)
for (const x of [5.05, 6.0]) for (const [w, h, d, colour] of [[0.39, 0.55, 0.07, TRIM], [0.31, 0.47, 0.09, GLASS]]) {
  const at = (s, t, o) => [x + s, 3.52 + (e - 3) * K + t * 0.625 + o * 0.781, 3 - t * 0.781 + o * 0.625], q = [[-w, -h], [w, -h], [w, h], [-w, h]]; poly(q.map(([s, t]) => at(s, t, d)), [0, 1, K], { colour }); q.forEach(([s, t], i) => { const [u, v] = q[(i + 1) % 4]; poly([at(s, t, 0), at(u, v, 0), at(u, v, d), at(s, t, d)], at(s + u, t + v, 0).map((c, k) => c - at(0, 0, 0)[k]), { colour }) })
}
box(3.52, 4.6, FLAT, 8.8, -0.75, -0.1, '#8a5138'); box(3.42, 4.7, 8.8, 8.87, -0.85, 0, TRIM)
for (const y of [3.88, 4]) box(4.6, W - 0.1, y, y + 0.02, D + 0.02, D + 0.04, TRIM)

// ---- what is in front: the paved yard falls towards the street; the fence on a low stone wall, as high over the ground of the town as over the real one ----
const fall = (z) => (z < 0.4 ? -0.3 * z : z < 1.5 ? -0.12 - 0.218 * (z - 0.4) : -0.36 - 0.16 * (z - 1.5)), SETTS = { picture: 'Setts', tile: [0.8, 0.8] }
for (const [a, c] of [[0, 0.4], [0.4, 1.5], [1.5, 2.6]]) { const l = c > 1.5 ? [-4.85, -2.4] : [-5.1, -0.1]; poly([[l[0], fall(a), a], [l[1], fall(a), a], [l[1], fall(c), c], [l[0], fall(c), c]], [0, 1, 0.2], SETTS); for (const s of [0, 1]) poly([[l[s], fall(a), a], [l[s], fall(c), c], [l[s], -1.2, c], [l[s], -1.2, a]], [s ? 1 : -1, 0, 0], STONE) }
const Z = 8.55, lift = (x) => { const [a, b] = place([x, 0, Z]); return ground(a, b) - FLOOR + 1.3 }, IRON = '#3a2a25', posts = [-2.572, -1.673, 0.25, 2.29, 4.3, 6.3, 8.35]
posts.forEach((x, i) => {
  const o = lift(x); box(x - 0.035, x + 0.035, -1.3 + o, -0.1 + o, Z - 0.035, Z + 0.035, IRON); if (!i) return
  const a = posts[i - 1], m = lift((a + x) / 2); for (const y of [-0.13, -0.86]) box(a, x, y + m, y + 0.025 + m, Z - 0.012, Z + 0.012, IRON)
  // thin bars, each leaning a little another way
  for (let q = a + 0.1, k = 0; q < x - 0.06; q += 0.125, k++) { const t = 0.08 * Math.sin(k * 2.4 + i * 1.7); poly([[q - 0.008 - t, -0.9 + m, Z], [q + 0.008 - t, -0.9 + m, Z], [q + 0.008 + t, -0.1 + m, Z], [q - 0.008 + t, -0.1 + m, Z]], out, { colour: IRON }); poly([[q - 0.008 - t, -0.9 + m, Z], [q + 0.008 - t, -0.9 + m, Z], [q + 0.008 + t, -0.1 + m, Z], [q - 0.008 + t, -0.1 + m, Z]], [0, 0, -1], { colour: IRON }) }
  const z0 = 8.62, z1 = 8.93, y0 = -1.7 + m, y1 = -0.95 + m; for (const [pts, look] of [[[[a, y0, z1], [x, y0, z1], [x, y1, z1], [a, y1, z1]], out], [[[a, y1, z0], [x, y1, z0], [x, y1, z1], [a, y1, z1]], [0, 1, 0]], [[[a, y0, z0], [x, y0, z0], [x, y1, z0], [a, y1, z0]], [0, 0, -1]]]) poly(pts, look, STONE)
})
for (const [x, s] of [[posts[0], -1], [posts.at(-1), 1]]) { const m = lift(x); poly([[x, -1.7 + m, 8.62], [x, -1.7 + m, 8.93], [x, -0.95 + m, 8.93], [x, -0.95 + m, 8.62]], [s, 0, 0], STONE) }

// ---- the pictures, drawn after the photos ----
let seed = 7; const rnd = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646, mix = (a, c, t) => a + (c - a) * t, rgb = (c, v = 1) => `rgb(${c.map((q) => Math.min(255, Math.round(q * v))).join()})`
const draw = (w, h, body, quality = 82) => sharp(Buffer.from(`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}">${body}</svg>`)).removeAlpha().webp({ quality }).toBuffer(), rect = (x, y, w, h, fill, more = '') => `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" fill="${fill}" ${more}/>`
function bricks() {
  const R = 180, w = Math.round(-LEFT * R), h = Math.round((TOP - FOOT) * R), X = (m) => (m - LEFT) * R, Y = (m) => (TOP - m) * R, tones = [[164, 152, 130], [152, 142, 123], [138, 131, 119], [172, 161, 140], [146, 140, 130], [132, 127, 119], [158, 144, 119]], MORTAR = '#988b74', H = 0.0706 * R, L = 0.218 * R; let s = rect(0, 0, w, h, MORTAR)
  const brick = (x, y, a, c) => rect(x + 0.8, y + 0.8, a - 1.8, c - 1.8, rgb(tones[Math.floor(rnd() * tones.length)], mix(0.9, 1.06, rnd())))
  for (let r = 0; r * H < h; r++) for (let i = -1; i * L < w; i++) s += brick(i * L + (r % 2) * L * 0.5, r * H, L, H)
  const upright = (l, r, y) => { s += rect(X(l), Y(y + 0.215), (r - l) * R, 0.215 * R, MORTAR); for (let m = l; m < r - 0.03; m += 0.071) s += brick(X(m), Y(y + 0.215), 0.071 * R, 0.215 * R) }
  upright(garage.l - 0.05, garage.r + 0.02, garage.t); upright(LEFT, 0, 3.36)
  const cx = X((door.l + door.r) / 2), cy = Y(door.arch), rad = (door.r - door.l) / 2
  for (let i = 0; i < 24; i++) s += `<g transform="translate(${cx} ${cy}) rotate(${-90 + ((i + 0.5) / 24) * 180})">${rect(-0.045 * R, -(rad + 0.215) * R, 0.09 * R, 0.215 * R, MORTAR)}${brick(-0.036 * R, -(rad + 0.21) * R, 0.074 * R, 0.21 * R)}</g>`
  return draw(w, h, s)
}
function shingles() {
  const n = 128, base = [70, 74, 78]; let s = `<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${rgb(base, 0.86)}"/><stop offset="1" stop-color="${rgb(base, 1.14)}"/></linearGradient></defs>` + rect(0, 0, n, n, rgb(base))
  for (const [x, y] of [[0, 0], [n, 0], [0, n], [n, n], [n / 2, n / 2]]) s += `<path d="M${x} ${y - n / 2}L${x + n / 2} ${y}L${x} ${y + n / 2}L${x - n / 2} ${y}Z" fill="url(#g)" stroke="#1b1f23" stroke-width="3.5"/>`
  return draw(n, n, s, 90)
}
function stones() { let s = rect(0, 0, 256, 128, '#6d6456'); for (let r = 0; r < 4; r++) for (let i = 0; i < 5; i++) { const x = i * 51.2 + (r % 2) * 25, w = 46 + rnd() * 3, c = rgb([150, 136, 110], mix(0.8, 1.15, rnd())), y = r * 32 + 2 + rnd() * 2; for (const o of [0, -256]) s += rect(x + o, y, w, 27, c, 'rx="6"') } return draw(256, 128, s) }
function setts() { let s = rect(0, 0, 128, 128, '#4f4a43'); for (let r = 0; r < 8; r++) for (let i = 0; i < 8; i++) { const c = rgb(rnd() < 0.2 ? [150, 118, 104] : [136, 130, 124], mix(0.75, 1.15, rnd())), x = i * 16 + (r % 2) * 8 + 1; for (const o of [0, -128]) s += rect(x + o, r * 16 + 1, 14, 14, c, 'rx="3.5"') } return draw(128, 128, s) }
function garageDoor() {
  let s = rect(0, 0, 384, 320, '#5f3823'); const h = 320 / 4.5
  for (let r = 0; r < 5; r++) { const y = 320 - (r + 1) * h; s += rect(0, y, 384, 2, '#2c180d'); for (let i = 0; i < 3; i++) { const x = 20 + i * 122; s += `<rect x="${x}" y="${y + h * 0.26}" width="99" height="${h * 0.5}" fill="none" stroke="#3c2213" stroke-width="2.5"/><rect x="${x + 2.5}" y="${y + h * 0.26 + 2.5}" width="94" height="${h * 0.5 - 5}" fill="none" stroke="#80543a" stroke-width="1"/>` } }
  return draw(384, 320, s + rect(0, 315, 384, 5, '#c9c7c2'))
}
function entranceDoor() {
  let s = `${rect(0, 0, 192, 448, '#6b3a20')}<path d="M25 123V98A71 71 0 0 1 167 98V123Q96 141 25 123Z" fill="#8fa0a6" stroke="#26282a" stroke-width="3"/><path d="M96 27V131" stroke="#26282a" stroke-width="2.5"/>`
  for (const q of [63, 129]) for (const r of [29, 20, 12]) s += `<circle cx="${q}" cy="95" r="${r}" fill="none" stroke="#26282a" stroke-width="2"/>`
  for (const [x, y, w, h] of [[24, 165, 144, 120], [24, 310, 67, 115], [101, 310, 67, 115]]) s += `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="none" stroke="#43230f" stroke-width="3.5"/><rect x="${x + 3}" y="${y + 3}" width="${w - 6}" height="${h - 6}" fill="none" stroke="#8d5535" stroke-width="1.5"/>`
  return draw(192, 448, s)
}
const images = { Brick: await bricks(), Shingles: await shingles(), Stone: await stones(), Setts: await setts(), GarageDoor: await garageDoor(), EntranceDoor: await entranceDoor() }

const dir = path.join(ROOT, 'assets/rodinnydum'); fs.mkdirSync(dir, { recursive: true })
console.log(await write(path.join(dir, 'rodinnydum.glb'), parts, AT, images), 'zero', FLOOR, 'origin', AT)
