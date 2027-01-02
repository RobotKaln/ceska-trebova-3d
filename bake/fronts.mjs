/**
 * Houses whose fronts were measured on photographs (map/fronts.json): their arches, windows, cornices and dormers stand where they
 * really are, and one can walk through the arcades. Plans and roofs are measured as everywhere else. What no photograph shows is
 * left plain and marked as a guess: the vaults, the wall at the back of an arcade where it is out of sight, the sides to the yard.
 */
import fs from 'node:fs'
import path from 'node:path'
import { ShapeUtils, Vector2 } from 'three'

const file = JSON.parse(fs.readFileSync(path.join(import.meta.dirname, '../map/fronts.json'), 'utf8'))
const linear = (hex) => [1, 3, 5].map((i) => (Number.parseInt(hex.slice(i, i + 2), 16) / 255) ** 2.2), dark = (c, k) => c.map((v) => v * k), lerp = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k), len = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1])
const SHEET = linear('#3a3638'), GLASS = linear('#3d474f'), GUTTER = linear('#4b4648'), WHITE = linear('#f1f0ec'), SHOP = linear('#1f2327'), GOLD = linear('#a98a4a'), PAVING = linear('#9b8a84')

/** every house with its block: id -> { house, block, at(u, v) -> [east, north], way(u, v), top(u, v) } */
export const FRONTS = new Map()
for (const block of file.blocks) {
  const l = len(block.from, block.to), U = [(block.to[0] - block.from[0]) / l, (block.to[1] - block.from[1]) / l], at = (u, v) => [block.from[0] + u * U[0] - v * U[1], block.from[1] + u * U[1] + v * U[0]], way = (u, v) => [u * U[0] - v * U[1], u * U[1] + v * U[0]]
  const faces = block.roof.flatMap((r) => ShapeUtils.triangulateShape(r.map((p) => new Vector2(p[0], p[1])), []).map((t) => t.map((i) => r[i])))
  /** the height of the roof over a place, the highest of its planes */
  const top = (u, v) => {
    let z = null
    for (const [a, b, c] of faces) { const d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]); if (Math.abs(d) < 1e-6) continue; const q = ((u - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (v - a[1])) / d, r = ((b[0] - a[0]) * (v - a[1]) - (u - a[0]) * (b[1] - a[1])) / d; if (q > -0.01 && r > -0.01 && q + r < 1.01) z = Math.max(z ?? -Infinity, a[2] + q * (b[2] - a[2]) + r * (c[2] - a[2])) }
    return z
  }
  for (const house of block.houses) FRONTS.set(house.id, { house, block, at, way, top, year: house.year ?? block.year, first: house === block.houses[0] })
}
/** the walls one cannot walk through: what stands behind the arcade, and each pillar */
export function solid(id) {
  const f = FRONTS.get(id), h = f?.house; if (!h?.inside) return null
  const out = [h.inside.solid.map((p) => f.at(...p))]
  for (const w of h.fronts) if (w.arches) { const [T, N, L] = axes(w), on = (s, d) => f.at(w.a[0] + T[0] * s - N[0] * d, w.a[1] + T[1] * s - N[1] * d); for (const [l, r] of pillars(w, L)) out.push([on(l, 0), on(r, 0), on(r, h.thick), on(l, h.thick)]) }
  return out
}
const axes = ({ a, b }) => { const L = len(a, b), T = [(b[0] - a[0]) / L, (b[1] - a[1]) / L]; return [T, [T[1], -T[0]], L] }
const pillars = (w, L) => { const e = [0, ...w.arches.flat(), L]; return Array.from({ length: e.length / 2 }, (_, i) => [e[2 * i], e[2 * i + 1]]).filter(([l, r]) => r - l > 0.02) }

/** draws the house; `put(kind, points, look, colour, sure)` takes a convex face in the frame of the map */
export function front(id, put, { ground, plain = false }) {
  const { house: h, block, at, way, top } = FRONTS.get(id), here = (u, v) => ground(...at(u, v)), P = ([u, v, z]) => [...at(u, v), z], look3 = ([u, v, z]) => [...way(u, v), z]
  const draw = (pts, look, colour, sure = 1) => put('wall', pts.map(P), look3(look), Array.isArray(colour[0]) ? colour : pts.map(() => colour), sure)
  const shape = (pts, holes, place, look, colour, sure) => { const all = [pts, ...holes].flat(); for (const t of ShapeUtils.triangulateShape(pts.map((p) => new Vector2(...p)), holes.map((q) => q.map((p) => new Vector2(...p))))) draw(t.map((i) => place(...all[i])), look, colour, sure) }
  const inRing = (u, v) => h.ring.reduce((odd, a, i) => { const b = h.ring[(i + 1) % h.ring.length]; return a[1] > v !== b[1] > v && u < ((b[0] - a[0]) * (v - a[1])) / (b[1] - a[1]) + a[0] ? !odd : odd }, false)

  // ---- the roof belongs to the whole block and is drawn with its first house ----
  if (FRONTS.get(id).first) {
    for (const r of block.roof) for (const t of ShapeUtils.triangulateShape(r.map((p) => new Vector2(p[0], p[1])), [])) put('roof', t.map((i) => P(r[i])), [0, 0, 1])
    for (const c of block.cheeks ?? []) draw(c, [-1, 0, 0], linear(block.cheek))
    for (const [u, v, a, b, z, colour] of block.chimneys ?? []) {
      const c = linear(colour), stack = (a, b, z0, z1, c) => { for (const [x, y, p, q] of [[-1, 0, 0, 1], [1, 0, 0, 1], [0, -1, 1, 0], [0, 1, 1, 0]]) draw([[-1, z0], [1, z0], [1, z1], [-1, z1]].map(([s, h]) => [u + ((x + s * p) * a) / 2, v + ((y + s * q) * b) / 2, h]), [x, y, 0], c); draw([[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([x, y]) => [u + (x * a) / 2, v + (y * b) / 2, z1]), [0, 0, 1], c) }
      const foot = Math.min(...[[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([x, y]) => top(u + (x * a) / 2, v + (y * b) / 2) ?? 99)) - 0.1; stack(a, b, foot, z, c); if (!plain) stack(a + 0.16, b + 0.16, z, z + 0.1, SHEET)
    }
  }
  if (plain) {
    for (const [a, b, colour] of [...h.fronts.map((w) => [w.a, w.b, w.wall]), ...h.plain]) { const [, N] = axes({ a, b }), z = (p) => top(...p) ?? h.cornice[1]; draw([[...a, here(...a) - 0.6], [...b, here(...b) - 0.6], [...b, z(b)], [...a, z(a)]], [...N, 0], linear(colour ?? h.wall)) }
    return
  }

  for (const w of h.fronts) facade(w)
  for (const [a, b, colour] of h.plain) yard(a, b, linear(colour ?? h.wall))
  if (h.inside) arcade(h.inside)

  /** a side nobody has photographed: a wall up to the roof with sketched windows */
  function yard(a, b, colour) {
    const [T, N, L] = axes({ a, b }), n = Math.max(1, Math.ceil(L / 1.5)), on = (s, z, d = 0) => [a[0] + T[0] * s + N[0] * d, a[1] + T[1] * s + N[1] * d, z], z = (s) => (top(...on(s, 0).slice(0, 2)) ?? top(...on(s, 0, -0.15).slice(0, 2)) ?? h.cornice[1]) - 0.03, foot = Math.min(here(...a), here(...b))
    for (let i = 0; i < n; i++) { const s = (L * i) / n, e = (L * (i + 1)) / n; draw([on(s, foot - 0.6), on(e, foot - 0.6), on(e, z(e)), on(s, z(s))], [...N, 0], colour, 0.5) }
    if (L < 2.4) return
    const H = Math.min(z(0.1), z(L - 0.1)) - foot, floors = Math.max(1, Math.round(H / 3.3)), count = Math.max(1, Math.floor((L - 1) / 2.7))
    for (let f = 0; f < floors; f++) for (let i = 0; i < count; i++) { const s = 0.5 + ((i + 0.5) * (L - 1)) / count, y = foot + (f * H) / floors + 0.9, q = on(s, 0, 1); if (!inRing(q[0], q[1])) put('window', [on(s - 0.55, y, 0.03), on(s + 0.55, y, 0.03), on(s + 0.55, y + 1.5, 0.03), on(s - 0.55, y + 1.5, 0.03)].map(P), look3([...N, 0])) }
  }

  function facade(w) {
    const [T, N, L] = axes(w), sure = w.guess ? 0.5 : 1, on = (s, d, z) => [w.a[0] + T[0] * s - N[0] * d, w.a[1] + T[1] * s - N[1] * d, z], out = [...N, 0], back = [-N[0], -N[1], 0], up = [0, 0, 1], down = [0, 0, -1], along = [...T, 0], against = [-T[0], -T[1], 0]
    const wall = linear(w.wall ?? h.wall), low = linear(w.low ?? h.low), trim = linear(h.trim), pier = linear(h.pier), spring = w.spring ?? h.spring, [b0, b1] = h.band, deep = h.thick, rim = w.rim ?? h.rim, foot = (s) => here(...on(s, 0, 0).slice(0, 2)) - 0.5
    /** a box on the wall which stands out of it */
    const slab = (l, r, z0, z1, far, colour, near = 0) => { draw([on(l, -far, z0), on(r, -far, z0), on(r, -far, z1), on(l, -far, z1)], out, colour, sure); draw([on(l, -far, z1), on(r, -far, z1), on(r, near, z1), on(l, near, z1)], up, colour, sure); draw([on(l, -far, z0), on(r, -far, z0), on(r, near, z0), on(l, near, z0)], down, dark(colour, 0.7), sure); for (const [s, e] of [[l, against], [r, along]]) draw([on(s, -far, z0), on(s, near, z0), on(s, near, z1), on(s, -far, z1)], e, colour, sure) }
    const arcs = (w.arches ?? []).map(([l, r], i) => { const crown = Array.isArray(w.crown) ? w.crown[i] : w.crown, c = (l + r) / 2, a = (r - l) / 2, e = crown - spring; return { l, r, arc: (more = 0) => Array.from({ length: 17 }, (_, k) => { const t = Math.PI * (1 - k / 16); return [c + (a + more) * Math.cos(t), spring + (e + more) * Math.sin(t)] }) } })

    // ---- the wall with its openings ----
    const under = arcs.length ? [[0, spring], ...arcs.flatMap((q) => q.arc()), [L, spring]] : [[0, foot(0)], [L, foot(L)]], n = Math.max(1, Math.ceil(L / 1)), roof = Array.from({ length: n + 1 }, (_, i) => { const s = L * (1 - i / n), p = on(s, 0.02, 0); return [s, (top(p[0], p[1]) ?? h.cornice[1]) - 0.03] })
    const panes = (w.windows ?? []).flatMap((g) => g.at.map(([l, r]) => ({ l, r, b: g.z[0], t: g.z[1], g }))), flat = (s, z) => on(s, 0, z)
    shape([...under, [L, b0], [0, b0]], [], flat, out, low, sure); shape([[0, b0], [L, b0], ...roof], panes.map((q) => [[q.l, q.b], [q.r, q.b], [q.r, q.t], [q.l, q.t]]), flat, out, wall, sure)
    if (arcs.length) {
      const ceiling = (h.inside?.vault ?? 4.8) + 0.15, white = dark(linear(h.inside.wall), 0.62); shape([[0, spring], ...arcs.flatMap((q) => q.arc()), [L, spring], [L, ceiling], [0, ceiling]], [], (s, z) => on(s, deep, z), back, white, sure)
      for (const q of arcs) {
        const a = q.arc(), e = q.arc(rim)
        a.slice(1).forEach((p, i) => {
          const o = a[i], m = [(o[0] + p[0]) / 2, (o[1] + p[1]) / 2], look = [T[0] * ((q.l + q.r) / 2 - m[0]), T[1] * ((q.l + q.r) / 2 - m[0]), spring - m[1]]; draw([on(o[0], 0, o[1]), on(p[0], 0, p[1]), on(p[0], deep, p[1]), on(o[0], deep, o[1])], look, [WHITE, WHITE, dark(WHITE, 0.62), dark(WHITE, 0.62)].map((c) => dark(c, 0.86)), sure)
          if (rim) { draw([on(o[0], -0.05, o[1]), on(p[0], -0.05, p[1]), on(e[i + 1][0], -0.05, e[i + 1][1]), on(e[i][0], -0.05, e[i][1])], out, trim, sure); draw([on(e[i][0], -0.05, e[i][1]), on(e[i + 1][0], -0.05, e[i + 1][1]), on(e[i + 1][0], 0, e[i + 1][1]), on(e[i][0], 0, e[i][1])], look.map((v) => -v), trim, sure); draw([on(o[0], -0.05, o[1]), on(p[0], -0.05, p[1]), on(p[0], 0, p[1]), on(o[0], 0, o[1])], look, trim, sure) }
        })
      }
      // ---- the pillars, with a cap where the arches begin ----
      for (const [l, r] of pillars(w, L)) {
        const z0 = Math.min(foot(l), foot(r)), block = (l, r, d0, d1, z0, z1) => { for (const [s, e] of [[l, against], [r, along]]) draw([on(s, d0, z0), on(s, d1, z0), on(s, d1, z1), on(s, d0, z1)], e, [1, 0.72, 0.72, 1].map((k) => dark(pier, 0.9 * k)), sure); draw([on(l, d0, z0), on(r, d0, z0), on(r, d0, z1), on(l, d0, z1)], out, pier, sure); draw([on(l, d1, z0), on(r, d1, z0), on(r, d1, z1), on(l, d1, z1)], back, dark(pier, 0.6), sure); draw([on(l, d0, z1), on(r, d0, z1), on(r, d1, z1), on(l, d1, z1)], up, pier, sure) }
        block(l, r, 0, deep, z0, spring); if (w.bare) continue
        block(l - (l ? 0.06 : 0), r + (r < L - 0.01 ? 0.06 : 0), -0.06, deep + 0.05, spring - 0.13, spring); if (h.pier !== h.wall) block(l - (l ? 0.05 : 0), r + (r < L - 0.01 ? 0.05 : 0), -0.05, deep + 0.04, z0, z0 + 0.75)
      }
      for (const [l, r] of w.buttress ?? []) { const z0 = Math.min(foot(l), foot(r)), c = linear('#cfcecb'), q = 0.5, g = 1.0 + z0; draw([on(l, -q, z0), on(r, -q, z0), on(r, -q, g), on(l, -q, g)], out, c); draw([on(l, -q + 0.06, g), on(r, -q + 0.06, g), on(r, 0, w.stay), on(l, 0, w.stay)], [...N, 0.2], c); draw([on(l, -q, g), on(r, -q, g), on(r, -q + 0.06, g), on(l, -q + 0.06, g)], up, c); for (const [s, e] of [[l, against], [r, along]]) { draw([on(s, -q, z0), on(s, 0, z0), on(s, 0, g), on(s, -q, g)], e, c); draw([on(s, -q + 0.06, g), on(s, 0, g), on(s, 0, w.stay)], e, c) } }
    }

    // ---- what stands out of it ----
    const ears = 0.17, [c0, c1] = h.cornice, line = h.eaves ? linear(h.eaves) : trim
    if (!(w.bare && !w.windows)) {
      slab(0, L, b0, b1, 0.07, trim); if (!h.eaves) slab(0, L, b1 - 0.07, b1, 0.14, trim)
      const s = c1 - c0; slab(0, L, c0, c0 + s * 0.35, 0.1, line); slab(0, L, c0 + s * 0.35, c0 + s * 0.7, 0.2, line); slab(0, L, c0 + s * 0.7, c1, 0.34, line); slab(-0.4, L + 0.4, c1, c1 + 0.1, 0.52, GUTTER)
    }
    for (const at of w.quoins ? [0, L - w.quoins] : []) for (let z = b1 + 0.04, i = 0; z + 0.27 < c0; z += 0.31, i++) { const a = i % 2 ? w.quoins * 0.62 : w.quoins; slab(at ? L - a : 0, at ? L : a, z, z + 0.25, 0.03, trim) }
    for (const { l, r, b, t, g } of panes) {
      pane(l, r, b, t, 0.16, on, out, g.bars, WHITE, wall)
      const e = g.flat ? 0.15 : ears
      slab(l - e, l, b, t, 0.03, trim); slab(r, r + e, b, t, 0.03, trim); slab(l - e, r + e, t, t + e, 0.03, trim)
      if (g.flat) { slab(l - e, r + e, b - g.flat, b, 0.03, trim); slab(l - 0.04, r + 0.04, b - 0.05, b, 0.09, linear('#8d7f5c')); continue }
      slab(l - e - 0.06, r + e + 0.06, b - 0.05, b, 0.15, GUTTER); slab(l - e, r + e, b - 0.2, b - 0.05, 0.09, trim)
      if (g.hood === 'eared') { slab(l - e, r + e, t + e, g.over[0], 0.03, trim); slab(l - e - 0.12, r + e + 0.12, g.over[0], (g.over[0] + g.over[1]) / 2, 0.1, trim); slab(l - e - 0.2, r + e + 0.2, (g.over[0] + g.over[1]) / 2, g.over[1], 0.19, trim); for (const s of [l - e, r + e - 0.14]) slab(s, s + 0.14, b - 0.34, b - 0.2, 0.05, trim) }
      if (g.hood === 'apart') { slab(l - e + 0.04, r + e - 0.04, g.over[0], (g.over[0] + g.over[1]) / 2, 0.1, trim); slab(l - e - 0.05, r + e + 0.05, (g.over[0] + g.over[1]) / 2, g.over[1], 0.2, trim) }
    }
    for (const d of w.dormers ?? []) dormer(d, on, out, along, against, wall, trim)
  }

  /** a window: the sides of the opening, glass, a frame with its bars */
  function pane(l, r, b, t, deep, on, out, bars, frame, side) {
    const o = [-out[0], -out[1], 0], T = [-out[1], out[0], 0]
    draw([on(l, 0, b), on(l, 0, t), on(l, deep, t), on(l, deep, b)], T, dark(side, 0.8)); draw([on(r, 0, b), on(r, 0, t), on(r, deep, t), on(r, deep, b)], T.map((v) => -v), dark(side, 0.8)); draw([on(l, 0, t), on(r, 0, t), on(r, deep, t), on(l, deep, t)], [0, 0, -1], dark(side, 0.6)); draw([on(l, 0, b), on(r, 0, b), on(r, deep, b), on(l, deep, b)], [0, 0, 1], side)
    draw([on(l, deep, b), on(r, deep, b), on(r, deep, t), on(l, deep, t)], out, [dark(GLASS, 0.8), dark(GLASS, 0.8), dark(GLASS, 1.3), dark(GLASS, 1.3)])
    const bar = (a, e, z0, z1) => draw([on(a, deep - 0.03, z0), on(e, deep - 0.03, z0), on(e, deep - 0.03, z1), on(a, deep - 0.03, z1)], out, frame), c = (l + r) / 2, f = 0.07
    bar(l, l + f, b, t); bar(r - f, r, b, t); bar(l + f, r - f, b, b + f); bar(l + f, r - f, t - f, t); bar(c - 0.05, c + 0.05, b + f, t - f); if (bars === 'T') { const z = b + (t - b) * 0.68; bar(l + f, r - f, z - 0.05, z + 0.05) }
    return o
  }

  /** a dormer: its front stands on the wall, its roof runs back until it meets the roof of the house */
  function dormer(d, on, out, along, against, wall, trim) {
    const [l, r] = d.at, [z0, z1] = d.z, c = (l + r) / 2, a = (r - l) / 2, rise = d.rise ?? 0, frame = d.frame ? linear(d.frame) : WHITE, face = d.v
    const edge = d.box ? [[l, z0], [l, z1], [r, z1], [r, z0]] : [[l, z0], ...Array.from({ length: 13 }, (_, k) => { const t = Math.PI * (1 - k / 12); return [c + a * Math.cos(t), z1 - a + a * Math.sin(t)] }), [r, z0]]
    const meets = ([s, z]) => { for (let q = face; q < 9; q += 0.05) { const p = on(s, q, 0), y = top(p[0], p[1]); if (y != null && y >= z + rise * (q - face)) return q } return face }
    const ends = edge.map(meets), roofed = d.box ? linear(block.cheek ?? '#5b4242') : SHEET, over = d.box ? 0.15 : 0.06
    for (let i = 0; i + 1 < edge.length; i++) { const [p, q] = [edge[i], edge[i + 1]], n = [q[1] - p[1], p[0] - q[0]], look = [-along[0] * n[0], -along[1] * n[0], -n[1]], top3 = Math.abs(n[1]) > Math.abs(n[0]); draw([on(p[0], face - over, p[1] - rise * over), on(q[0], face - over, q[1] - rise * over), on(q[0], ends[i + 1], q[1] + rise * (ends[i + 1] - face)), on(p[0], ends[i], p[1] + rise * (ends[i] - face))], look[2] || look[0] || look[1] ? look : out, dark(roofed, top3 ? 1.15 : 0.95)) }
    shape(edge, [], (s, z) => on(s, face, z), out, d.box ? wall : SHEET)
    if (d.box) {
      const [b, t] = d.pane, pairs = []; for (let i = 0; i < d.glass.length; i += 2) pairs.push([d.glass[i][0] - 0.17, d.glass[i + 1][1] + 0.17])
      const plate = (s0, s1, y0, y1, f, colour) => draw([on(s0, face - f, y0), on(s1, face - f, y0), on(s1, face - f, y1), on(s0, face - f, y1)], out, colour)
      for (const [s0, s1] of pairs) plate(s0, s1, b - 0.06, t + 0.17, 0.02, trim)
      for (const [s0, s1] of d.glass) { plate(s0, s1, b, t, 0.04, GLASS); for (const [x0, x1, y0, y1] of [[s0, s0 + 0.07, b, t], [s1 - 0.07, s1, b, t], [s0, s1, b, b + 0.07], [s0, s1, t - 0.07, t]]) plate(x0, x1, y0, y1, 0.06, WHITE) }
      plate(l, r, z1 - 0.12, z1, 0.16, GUTTER); draw([on(l, face - 0.02, z0 + 0.02), on(r, face - 0.02, z0 + 0.02), on(r, -0.4, h.cornice[1] + 0.13), on(l, -0.4, h.cornice[1] + 0.13)], [out[0], out[1], 1], linear('#8d7f4a'))
      return
    }
    // a round head with rays of bars, two wings under it
    const [s0, s1] = d.glass, m = (s0 + s1) / 2, g = (s1 - s0) / 2, b = z0 + 0.3, t = Math.max(z1 - a + g * 0.1, b + 0.35), high = z1 - 0.25 - t, arc = (k, e = 0) => Array.from({ length: 13 }, (_, i) => { const q = Math.PI * (i / 12); return [m + (g - e) * k * Math.cos(q), t + (high - e) * k * Math.sin(q)] }), plate = (pts, f, colour) => shape(pts, [], (s, z) => on(s, face - f, z), out, colour)
    plate([[s0, b], [s1, b], ...arc(1)], 0.03, frame); plate([[s0 + 0.08, b + 0.08], [m - 0.04, b + 0.08], [m - 0.04, t - 0.04], [s0 + 0.08, t - 0.04]], 0.05, GLASS); plate([[m + 0.04, b + 0.08], [s1 - 0.08, b + 0.08], [s1 - 0.08, t - 0.04], [m + 0.04, t - 0.04]], 0.05, GLASS); plate([[m + g - 0.08, t + 0.04], ...arc(1, 0.08).slice(1, -1), [m - g + 0.08, t + 0.04]], 0.05, GLASS)
    for (const q of [45, 90, 135]) { const k = (q * Math.PI) / 180, [x, y] = [Math.cos(k), Math.sin(k)], w = 0.025; plate([[m + y * w, t], [m + x * (g - 0.05) + y * w, t + y * (high - 0.05) - x * w], [m + x * (g - 0.05) - y * w, t + y * (high - 0.05) + x * w], [m - y * w, t]], 0.06, frame) }
  }

  /** what is behind the arches: the paving, the vaults, the wall of the house with the glazing one sees on the photographs */
  function arcade(q) {
    const white = linear(q.wall), spring = h.spring
    for (const [a, b, c, d] of q.floor) {
      const nu = Math.max(1, Math.ceil(Math.max(len(a, b), len(d, c)))), nv = Math.max(1, Math.ceil(Math.max(len(b, c), len(a, d)))), p = (i, j) => { const o = lerp(lerp(a, b, i / nu), lerp(d, c, i / nu), j / nv); return [...o, here(...o) + 0.06] }
      for (let i = 0; i < nu; i++) for (let j = 0; j < nv; j++) { const k = [0.95, 0.72][(i + j) % 2 && 0]; draw([p(i, j), p(i + 1, j), p(i + 1, j + 1), p(i, j + 1)], [0, 0, 1], [0, 0, 1, 1].map((e) => dark(PAVING, k * (1 - (0.35 * (j + e)) / nv)))) }
    }
    const N = 8, arc = (t) => spring + (q.vault - spring) * Math.sqrt(Math.max(0, 1 - (2 * t - 1) ** 2))
    for (const [a, b, c, d] of q.bays) { const p = (i, j) => { const s = (1 - Math.cos((Math.PI * i) / N)) / 2, t = (1 - Math.cos((Math.PI * j) / N)) / 2; return [...lerp(lerp(a, b, s), lerp(d, c, s), t), Math.max(arc(s), arc(t))] }; for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) { const r = [p(i, j), p(i + 1, j), p(i + 1, j + 1), p(i, j + 1)], look = [0, 0, -1]; for (const t of [[0, 1, 2], [0, 2, 3]]) draw(t.map((k) => r[k]), look, dark(white, 0.66 - (0.14 * j) / N), 0.5) } }
    for (const w of q.walls) {
      const [T, M, L] = axes(w), out = [...M, 0], on = (s, d, z) => [w.a[0] + T[0] * s + M[0] * d, w.a[1] + T[1] * s + M[1] * d, z], plate = (l, r, z0, z1, d, colour, sure = 1) => draw([on(l, d, z0), on(r, d, z0), on(r, d, z1), on(l, d, z1)], out, colour, sure), g = Math.min(here(...w.a), here(...w.b)) - 0.3, split = q.dado?.[1] ?? g
      if (q.dado) plate(0, L, g, split, 0, dark(linear(q.dado[0]), 0.62)); plate(0, L, split, q.vault + 0.1, 0, dark(white, 0.58))
      ;(w.glass ?? []).forEach(([l, r], i) => {
        const floor = Math.max(here(...on(l, 0, 0).slice(0, 2)), here(...on(r, 0, 0).slice(0, 2))), z0 = floor + 0.12 + (w.sill?.[i] ?? 0), head = w.head ?? 4.15, t = w.head ? head - (r - l) / 2 : 3.32, c = (l + r) / 2, a = (r - l) / 2, e = head - t, n = Math.max(2, Math.round((r - l) / 1.0))
        shape([[l, z0], [r, z0], ...Array.from({ length: 11 }, (_, k) => [c + a * Math.cos((Math.PI * k) / 10), t + e * Math.sin((Math.PI * k) / 10)])], [], (s, z) => on(s, 0.04, z), out, SHOP)
        if (!w.head) plate(l, r, t, t + 0.16, 0.08, GOLD); for (let k = 0; k <= n; k++) { const s = l + ((r - l) * k) / n; plate(s - 0.035, s + 0.035, z0, t, 0.07, dark(SHOP, 0.4)) }
      })
    }
  }
}
