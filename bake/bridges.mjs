/**
 * Draws the bridges of map/bridges.json. Measured are the edges of the deck and its height; the photo lies on it. Nobody has
 * measured how thick a deck is, what carries it and what its sides look like: they are a sketch in plain concrete, kept as a guess, and so
 * are the walls on which it lies at both banks. Nothing else is added: no railing, no pillar.
 */
import fs from 'node:fs'
import path from 'node:path'
import { ROOT } from './map.mjs'

export const bridges = JSON.parse(fs.readFileSync(path.join(ROOT, 'map/bridges.json'), 'utf8')), THICK = { foot: 0.4, road: 0.8, rail: 1.1 }
/** the deck is a guess, yet the photo shows its surface */
const SEEN = new Set(['w62206245'])
export const hidden = (b) => !!b.guess && !SEEN.has(b.id)
export const CONCRETE = [0.4, 0.385, 0.355]
const UP = 0.05, DEEP = 0.5       // over the ground of the banks; how deep the walls go into it

export const middleOf = (b) => { const p = [...b.left, ...b.right]; return [0, 1].map((k) => p.reduce((s, v) => s + v[k], 0) / p.length) }
/** the deck cut across: [{ left, right, open }], each piece of it from one cut to the next; `open`: one can pass under the piece which begins here */
export function cuts(b) {
  const n = b.left.length - 1, [from, to] = b.open, at = (edge, t) => { const i = Math.min(n - 1, Math.floor(t * n)), u = t * n - i; return edge[i].map((v, k) => v + (edge[i + 1][k] - v) * u + (k === 2 ? UP : 0)) }
  const t = [...new Set([...b.left.map((_, i) => i / n), from, to])].sort((p, q) => p - q).filter((v, i, a) => !i || v - a[i - 1] > 1e-6)
  return t.map((v) => ({ left: at(b.left, v), right: at(b.right, v), open: v >= from - 1e-6 && v < to - 1e-6 }))
}
/** gives the faces of a bridge to `add(kind, corners, where it looks, colour)`; kind is roof (the deck) or wall */
export function bridge(b, ground, add) {
  const c = cuts(b), thick = THICK[b.for], low = (p, d = thick) => [p[0], p[1], p[2] - d], foot = (p) => [p[0], p[1], Math.min(p[2] - thick, ground(p[0], p[1]) - DEEP)], tint = (k) => [0, 0, 0, 0].map(() => CONCRETE.map((v) => v * k))
  for (let i = 0; i + 1 < c.length; i++) {
    const a = c[i], e = c[i + 1], on = [e.left[0] - a.left[0], e.left[1] - a.left[1]], side = [-on[1], on[0], 0]
    add('roof', [a.left, e.left, e.right, a.right], [0, 0, 1])
    if (a.open) add('wall', [low(a.left), low(e.left), low(e.right), low(a.right)], [0, 0, -1], tint(0.6))
    for (const [p, q, out] of [[a.left, e.left, side], [a.right, e.right, side.map((v) => -v)]]) add('wall', [p, q, a.open ? low(q) : foot(q), a.open ? low(p) : foot(p)], out, tint(1))
  }
  // the walls under both ends of the opening, and the ends of the deck itself where the bank is lower
  const along = [c.at(-1).left[0] - c[0].left[0], c.at(-1).left[1] - c[0].left[1], 0], back = along.map((v) => -v), across = (q, look, top, k) => {
    const w = Math.hypot(q.left[0] - q.right[0], q.left[1] - q.right[1]), n = Math.max(1, Math.round(w / 3)), at = (i) => q.left.map((v, j) => v + (q.right[j] - v) * (i / n))
    for (let i = 0; i < n; i++) { const p = at(i), r = at(i + 1); add('wall', [low(p, top), low(r, top), foot(r), foot(p)], look, tint(k)) }
  }
  const first = c.findIndex((q) => q.open), last = c.findLastIndex((q) => q.open) + 1
  across(c[first], along, thick, 0.8); across(c[last], back, thick, 0.8); if (first > 0) across(c[0], back, 0, 1); if (last < c.length - 1) across(c.at(-1), along, 0, 1)
}
