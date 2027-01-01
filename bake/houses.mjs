/**
 * Builds a house from its plan and the roof measured by the lidar. What is measured: the plan, the height of the eaves
 * and of the ridge, its direction, the photo on the roof, and for some houses the colour of the walls. What is only
 * sketched: the windows. Their rows follow the number of floors, their places along the wall are made up, so they are
 * kept apart and the viewer can hide them. Nothing else is added: no doors, shops, chimneys or dormers.
 */
import { ShapeUtils, Vector2 } from 'three'
import { clamp } from './map.mjs'

const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], lerp = (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k], len = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1])
const unit = ([x, y]) => { const l = Math.hypot(x, y) || 1; return [x / l, y / l] }
export const area = (r) => { let s = 0; for (let i = 0; i < r.length; i++) { const a = r[i], b = r[(i + 1) % r.length]; s += a[0] * b[1] - b[0] * a[1] } return s / 2 }
const inside = (r, x, y) => { let odd = false; for (let i = 0, j = r.length - 1; i < r.length; j = i++) if ((r[i][1] > y) !== (r[j][1] > y) && x < ((r[j][0] - r[i][0]) * (y - r[i][1])) / (r[j][1] - r[i][1]) + r[i][0]) odd = !odd; return odd }
const spread = (r, dir) => { const d = r.map(([x, y]) => -x * Math.sin(dir) + y * Math.cos(dir)); return Math.max(...d) - Math.min(...d) }
const convex = (r) => r.every((b, i) => { const a = r[(i + r.length - 1) % r.length], c = r[(i + 1) % r.length]; return (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) > 0 })
/** a ring without its needless corners: those nearer than `e` to the line between their neighbours */
function simple(ring, e) {
  const r = [...ring]
  for (;;) {
    let best = e, at = -1
    if (r.length > 3) for (let i = 0; i < r.length; i++) {
      const a = r[(i + r.length - 1) % r.length], b = r[i], c = r[(i + 1) % r.length], d = Math.abs((c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])) / (len(a, c) || 1e-6)
      if (d < best) { best = d; at = i }
    }
    if (at < 0) return r
    r.splice(at, 1)
  }
}
/** the ring moved inwards by d */
const inset = (r, d) => r.map((b, i) => {
  const u = unit([b[0] - r[(i + r.length - 1) % r.length][0], b[1] - r[(i + r.length - 1) % r.length][1]]), c = r[(i + 1) % r.length], v = unit([c[0] - b[0], c[1] - b[1]]), k = Math.max(1 + u[0] * v[0] + u[1] * v[1], 0.35)
  return [b[0] - ((u[1] + v[1]) * d) / k, b[1] + ((u[0] + v[0]) * d) / k]
})

/** walls nobody has measured the colour of: one plain plaster for all, so that nobody takes it for the real one */
export const PLAIN = [0.86, 0.83, 0.765]
const THICK = 0.2
const holds = (r, [x, y]) => r.reduce((odd, a, i) => { const b = r[(i + 1) % r.length]; return a[1] > y !== b[1] > y && x < ((b[0] - a[0]) * (y - a[1])) / (b[1] - a[1]) + a[0] ? !odd : odd }, false)

/**
 * `town` answers ground(x, y), who(x, y) and eave(index); `put(kind, points, normal-ish, colour)` takes a convex face,
 * `kind` is roof | wall | window. Answers what the house ended up with, for its card. `plain` leaves only walls and the
 * planes of the roof: the house as one sees it from afar.
 */
export function house(h, me, { ground, who, eave: eaveOf }, wallColour, roofColour, put, plain = false) {
  let ring = h.pts.slice(); if (len(ring[0], ring.at(-1)) < 0.01) ring.pop()
  if (area(ring) < 0) ring.reverse()
  ring = simple(ring, plain ? 0.5 : 0.12)
  const size = area(ring), tag = h.tags.building ?? 'yes'
  if (ring.length < 3 || size < 4) return null
  const garage = /^garages?$|carport/.test(tag), hall = /industrial|warehouse|retail|transportation|manufacture|hangar/.test(tag) && size > 220, small = garage || size < 30
  let [level, hips, dir, eave, ridge] = h.roof ?? [1, 0, null, h.base + clamp((h.hm ?? 2.6) * 0.95, 2.1, 14), h.base + clamp(h.h ?? 2.8, 2.2, 18)]
  const top = Math.max(...ring.map(([x, y]) => Math.min(ground(x, y), h.base + 2.5)))
  // one slope over the whole house rises this way; what the surface of the photo measured on a small house holds even where it is dug into a hill
  const rise = h.roof?.length > 5 ? [Math.cos((h.roof[5] * Math.PI) / 180), Math.sin((h.roof[5] * Math.PI) / 180)] : null, close = h.fine && (small || size < 60 || rise)
  eave = Math.max(eave, h.base + (close ? 1 : small ? 2 : 2.5), top + (close ? 0.15 : small ? 1.9 : 2.2)); ridge = Math.max(ridge, eave)
  const along = (p) => p[0] * rise[0] + p[1] * rise[1], far = rise && ring.map(along), low = rise && Math.min(...far), wide = rise && Math.max(...far) - low, lid1 = (p) => eave + ((ridge - eave) * (along(p) - low)) / wide
  const flat = !rise && (level > 0.5 || ridge - eave < 0.6)
  if (flat) eave = Math.max(eave, (eave + ridge) / 2)
  else if (!rise) {
    // a roof much steeper than 50° is a mistake of the measurement: its eaves are higher
    const half = dir == null ? Math.sqrt(size) / 2 : spread(ring, (dir * Math.PI) / 180) / 2
    eave = Math.max(eave, Math.min(ridge - half * 1.2, eave + 6)); ridge = Math.max(ridge, eave + 0.6)
  }
  const edge = roofColour.map((c) => c * 0.62), under = roofColour.map((c) => c * 0.35), shade = (p) => { const s = clamp((p[2] - ground(p[0], p[1]) + 0.1) / 2.4, 0, 1); return 0.7 + 0.3 * s * s * (3 - 2 * s) }
  const wall = (pts, look) => put('wall', pts, look, pts.map((p) => wallColour.map((c) => c * shade(p)))), trim = (pts, look, c = edge) => plain || put('wall', pts, look, pts.map(() => c)), roof = (pts) => put('roof', pts, [0, 0, 1])
  const lid = (r, z) => { for (const t of ShapeUtils.triangulateShape(r.map(([x, y]) => new Vector2(x, y)), [])) roof(t.map((i) => [...r[i], z])) }
  if (tag === 'roof') {
    // only a roof on posts
    const mean = h.fine ? (h.roof[3] + h.roof[4]) / 2 : h.base + clamp(h.h ?? 3, 2.6, 8), z = (p) => (rise ? lid1(p) : mean) - 0.2, faces = ShapeUtils.triangulateShape(ring.map(([x, y]) => new Vector2(x, y)), [])
    for (const t of faces) { roof(t.map((i) => [...ring[i], z(ring[i]) + 0.2])); trim(t.map((i) => [...ring[i], z(ring[i])]), [0, 0, -1], under) }
    ring.forEach((a, i) => { const b = ring[(i + 1) % ring.length]; trim([[...a, z(a)], [...b, z(b)], [...b, z(b) + 0.2], [...a, z(a) + 0.2]], [b[1] - a[1], a[0] - b[0], 0]) })
    // the posts are a sketch too: one row under a narrow roof, two under a wide one
    if (!plain) {
      const k = ring.reduce((m, p, i) => (len(p, ring[(i + 1) % ring.length]) > len(ring[m], ring[(m + 1) % ring.length]) ? i : m), 0), q = ring[(k + 1) % ring.length], l = len(ring[k], q), u = [(q[0] - ring[k][0]) / l, (q[1] - ring[k][1]) / l], v = [-u[1], u[0]]
      const [[u0, u1], [v0, v1]] = [u, v].map((d) => { const a = ring.map((p) => p[0] * d[0] + p[1] * d[1]); return [Math.min(...a), Math.max(...a)] }), steps = Math.max(1, Math.ceil((u1 - u0 - 1.4) / 7)), w = 0.1
      for (const c of v1 - v0 < 5 ? [(v0 + v1) / 2] : [v0 + 0.7, v1 - 0.7]) for (let i = 0; i <= steps; i++) {
        const d = u1 - u0 < 2 ? (u0 + u1) / 2 : u0 + 0.7 + ((u1 - u0 - 1.4) * i) / steps, p = [u[0] * d + v[0] * c, u[1] * d + v[1] * c]; if (!holds(ring, p) || who(...p) >= 0) continue
        const foot = ground(...p) - 0.2, at = (a, b) => [p[0] + u[0] * a * w + v[0] * b * w, p[1] + u[1] * a * w + v[1] * b * w]
        for (const [a, b, n] of [[[-1, -1], [1, -1], [-v[0], -v[1]]], [[1, -1], [1, 1], u], [[1, 1], [-1, 1], v], [[-1, 1], [-1, -1], [-u[0], -u[1]]]]) { const [e, f] = [at(...a), at(...b)]; trim([[...e, foot], [...f, foot], [...f, z(f)], [...e, z(e)]], [...n, 0]) }
      }
    }
    return { eave: mean, ridge: mean, flat: true }
  }

  // ---- walls ----
  const edges = ring.map((a, i) => {
    const b = ring[(i + 1) % ring.length], l = len(a, b) || 1e-6, n = [(b[1] - a[1]) / l, (a[0] - b[0]) / l]
    const beside = (k, off = 0.5) => { const p = lerp(a, b, k), w = who(p[0] + n[0] * off, p[1] + n[1] * off); return w === me ? -1 : w }
    return { a, b, l, n, beside, hidden: [0.1, 0.35, 0.65, 0.9].every((k) => { const w = beside(k); return w >= 0 && eaveOf(w) > (rise ? Math.max(lid1(a), lid1(b)) : eave) - 0.3 }) }
  })
  for (const { a, b, n, hidden } of edges) {
    if (hidden) continue
    const look = [...n, 0], ga = ground(...a), gb = ground(...b), foot = Math.min(ga, gb, h.base) - 0.6, rim = close ? 0.1 : 0.35, ua = rise ? lid1(a) + 0.03 : eave + (flat ? rim : 0), ub = rise ? lid1(b) + 0.03 : ua
    const strip = (za, zb, ya, yb) => wall([[...a, za], [...b, zb], [...b, yb], [...a, ya]], look)
    if (!plain && Math.min(ua - ga, ub - gb) > 2.8) { strip(foot, foot, ga + 0.9, gb + 0.9); strip(ga + 0.9, gb + 0.9, ga + 2.4, gb + 2.4); strip(ga + 2.4, gb + 2.4, ua, ub) } else strip(foot, foot, ua, ub)
    if ((flat || rise) && !plain) { const o = 0.12, A = [a[0] + n[0] * o, a[1] + n[1] * o], B = [b[0] + n[0] * o, b[1] + n[1] * o]; trim([[...A, ua - 0.22], [...B, ub - 0.22], [...B, ub + 0.03], [...A, ua + 0.03]], look); roof([[...A, ua + 0.03], [...B, ub + 0.03], [...b, ub + 0.03], [...a, ua + 0.03]]) }
  }

  // ---- windows, a sketch ----
  const levels = Number.parseInt(h.tags['building:levels'], 10) || 0
  if (!plain && !small && size > 34) for (const { a, b, l, n, beside, hidden } of edges) {
    if (hidden || l < 2.4) continue
    const g = Math.max(ground(...a), ground(...b)), H = eave - g; if (H < 2.1) continue
    const floors = hall ? Math.max(1, Math.floor(H / 4.5)) : clamp(levels && Math.abs(H / levels - 3.1) < 1 ? levels : Math.round(H / 3), 1, 16), rise = H / floors, tall = hall ? Math.min(1.6, rise * 0.4) : Math.min(1.5, rise - 1.15), wide = hall ? 2.6 : 1.1, step = hall ? 4.6 : 2.7
    const count = Math.max(1, Math.floor((l - 1) / step)), t = [(b[0] - a[0]) / l, (b[1] - a[1]) / l], o = 0.03
    if (tall < 0.5) continue
    for (let f = 0; f < floors; f++) for (let i = 0; i < count; i++) {
      const x = 0.5 + ((i + 0.5) * (l - 1)) / count, z = g + f * rise + (hall ? rise * 0.45 : 0.9)
      if ([0.6, 1.8].some((off) => { const w = beside(x / l, off); return w >= 0 && eaveOf(w) + 0.5 > z })) continue
      const P = (u, v) => [a[0] + t[0] * (x + u) + n[0] * o, a[1] + t[1] * (x + u) + n[1] * o, z + v]
      put('window', [P(-wide / 2, 0), P(wide / 2, 0), P(wide / 2, tall), P(-wide / 2, tall)], [...n, 0])
    }
  }

  // ---- roof ----
  if (flat) { lid(ring, eave); return { eave, ridge: eave, flat } }
  if (rise) { for (const t of ShapeUtils.triangulateShape(ring.map(([x, y]) => new Vector2(x, y)), [])) roof(t.map((i) => [...ring[i], lid1(ring[i])])); return { eave, ridge, flat } }
  const plan = [0.35, 0.8, 1.4].map((e) => simple(ring, e)).find((r) => r.length === 4 && Math.abs(area(r) - size) < size * 0.09 && convex(r))
  // the way the walls run, weighted by their length
  let cx = 0, cy = 0, all = 0; const turn = (e) => Math.atan2(e.n[0], -e.n[1]); for (const e of edges) { cx += e.l * Math.cos(4 * turn(e)); cy += e.l * Math.sin(4 * turn(e)); all += e.l }
  const axis = Math.atan2(cy, cx) / 4, square = edges.reduce((s, e) => s + (Math.abs(Math.sin(2 * (turn(e) - axis))) < 0.42 ? e.l : 0), 0) / all, measured = dir == null ? null : (dir * Math.PI) / 180, hip = hips > 0.3
  if (plan) {
    const L = [0, 1, 2, 3].map((i) => len(plan[i], plan[(i + 1) % 4])), way = (i) => Math.atan2(plan[(i + 1) % 4][1] - plan[i][1], plan[(i + 1) % 4][0] - plan[i][0])
    const first = measured != null ? Math.abs(Math.cos(way(0) - measured)) > Math.abs(Math.cos(way(1) - measured)) : L[0] + L[2] > L[1] + L[3], q = first ? plan : [plan[1], plan[2], plan[3], plan[0]]
    pitched(q[0], q[1], q[3], q[2], eave, ridge, hip)
  } else if (square > 0.74) wings()
  else {
    let d = Math.min(3.2, Math.sqrt(size) * 0.3), r
    for (let i = 0; i < 4; i++, d *= 0.6) { r = inset(simple(ring, 0.5), d); const a = area(r); if (a > size * 0.12 && a < size) break; r = null }
    if (!r) lid(ring, eave + 0.05)
    else {
      const outer = simple(ring, 0.5), eaves = inset(outer, -0.4), high = Math.min(ridge, eave + d * 1.1), low = eave - 0.25
      outer.forEach((p, i) => { const j = (i + 1) % outer.length, c = mid(eaves[i], eaves[j]), k = mid(r[i], r[j]), look = [c[0] - k[0], c[1] - k[1], 0]; roof([[...eaves[i], low + THICK], [...eaves[j], low + THICK], [...r[j], high], [...r[i], high]]); trim([[...eaves[i], low], [...eaves[j], low], [...eaves[j], low + THICK], [...eaves[i], low + THICK]], look); trim([[...eaves[i], low], [...eaves[j], low], [...outer[j], eave], [...p, eave]], [0, 0, -1], under) })
      lid(r, high)
    }
  }
  return { eave, ridge, flat }

  /** an edge of the plan where another house leans on this one */
  function partyOf(a, b) { const l = len(a, b) || 1, n = [(b[1] - a[1]) / l, (a[0] - b[0]) / l]; return [0.25, 0.5, 0.75].filter((k) => { const p = lerp(a, b, k), w = who(p[0] + n[0] * 0.7, p[1] + n[1] * 0.7); return w >= 0 && w !== me }).length > 1 }
  /** A roof over the quadrilateral A0 A1 B1 B0: eaves A0–A1 and B0–B1, the ridge between them; `ends` says which end is an outer wall. */
  function pitched(A0, A1, B0, B1, low, high, hip, ends = [true, true]) {
    high = Math.min(high, low + (len(A0, B0) + len(A1, B1)) * 0.3)      // steeper than 50° is a tree or a chimney
    const R0 = mid(A0, B0), R1 = mid(A1, B1), run = len(R0, R1) || 1, r = [(R1[0] - R0[0]) / run, (R1[1] - R0[1]) / run], half = (len(A0, B0) + len(A1, B1)) / 4, rise = high - low
    const gone = [partyOf(B0, A0), partyOf(A1, B1)], hipped = [0, 1].map((e) => hip && ends[e] && !gone[e]), slope = Math.min(half, run * (hipped[0] && hipped[1] ? 0.46 : 0.8)), over = ends.map((e, i) => (e && !gone[i] && !hipped[i] ? 0.3 : 0.02)), eaves = [partyOf(A0, A1) ? 0.05 : 0.45, partyOf(B1, B0) ? 0.05 : 0.45]
    /** a point of the roof: side, end, how far from the wall towards the ridge (0…1), metres outside */
    const at = (side, end, k, out = 0) => {
      const c = side ? (end ? B1 : B0) : end ? A1 : A0, m = end ? R1 : R0, s = end ? -1 : 1, inward = unit([m[0] - c[0], m[1] - c[1]]), e = hipped[end] ? s * (k * slope - out) : -s * over[end]
      return [c[0] + (m[0] - c[0]) * k - inward[0] * out + r[0] * e, c[1] + (m[1] - c[1]) * k - inward[1] * out + r[1] * e, low + THICK + rise * k - (out * rise) / half]
    }
    const down = (p, d = THICK) => [p[0], p[1], p[2] - d]
    for (const side of [0, 1]) {
      const o = eaves[side], e0 = at(side, 0, 0, o), e1 = at(side, 1, 0, o), t0 = at(side, 0, 1), t1 = at(side, 1, 1), c = mid(side ? B0 : A0, side ? B1 : A1), k = mid(R0, R1), look = [c[0] - k[0], c[1] - k[1], 0]
      roof([e0, e1, t1, t0]); trim([down(e0), down(e1), e1, e0], look); trim([down(e0), down(e1), down(t1), down(t0)], [0, 0, -1], under)
      for (const end of [0, 1]) if (ends[end] && !gone[end] && !hipped[end]) { const [e, t] = end ? [e1, t1] : [e0, t0]; trim([down(e), down(t), t, e], [r[0] * (end ? 1 : -1), r[1] * (end ? 1 : -1), 0]) }
    }
    for (const end of [0, 1]) {
      const [A, B, R] = end ? [A1, B1, R1] : [A0, B0, R0], l = [r[0] * (end ? 1 : -1), r[1] * (end ? 1 : -1), 0]
      if (hipped[end]) { const ea = at(0, end, 0, 0.45), eb = at(1, end, 0, 0.45); roof([ea, eb, at(0, end, 1)]); trim([down(ea), down(eb), eb, ea], l); trim([down(ea), down(eb), [...B, low], [...A, low]], [0, 0, -1], under) }
      else if (ends[end]) wall([[...A, low - 0.02], [...B, low - 0.02], [...R, high + 0.05]], l)
    }
  }
  /** a plan with right angles and more than four corners: roofs over the largest rectangles which fit in, the lower ones run into the higher */
  function wings() {
    const c = Math.cos(axis), s = Math.sin(axis), xy = (u, v) => [u * c - v * s, u * s + v * c], pts = simple(ring, 0.4).map((p) => [p[0] * c + p[1] * s, -p[0] * s + p[1] * c])
    const lines = (k) => pts.map((p) => p[k]).sort((a, b) => a - b).reduce((l, v) => { if (!l.length || v - l.at(-1) > 0.7) l.push(v); return l }, []), U = lines(0), V = lines(1), nu = U.length - 1, nv = V.length - 1, full = [], left = [], fine = [0.2, 0.5, 0.8]
    for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { let k = 0; for (const a of fine) for (const b of fine) if (inside(pts, U[i] + (U[i + 1] - U[i]) * a, V[j] + (V[j + 1] - V[j]) * b)) k++; full[j * nu + i] = k > 4; left[j * nu + i] = k > 4 ? (U[i + 1] - U[i]) * (V[j + 1] - V[j]) : 0 }
    const rects = []
    for (let n = 0; n < 5; n++) {
      let best = null
      for (let i0 = 0; i0 < nu; i0++) for (let j0 = 0; j0 < nv; j0++) {
        let limit = nu
        for (let j1 = j0; j1 < nv && limit > i0; j1++) {
          let i1 = i0; while (i1 < limit && full[j1 * nu + i1]) i1++
          limit = i1; if (limit <= i0) break
          let gain = 0; for (let j = j0; j <= j1; j++) for (let i = i0; i < limit; i++) gain += left[j * nu + i]
          const a = (U[limit] - U[i0]) * (V[j1 + 1] - V[j0]), score = n ? gain + a * 0.05 : a; if ((!best || score > best.score) && gain > 3) best = { score, i0, i1: limit, j0, j1: j1 + 1, gain }
        }
      }
      if (!best || (n && best.gain < Math.max(4, size * 0.03))) break
      const fresh = { i0: nu, i1: 0, j0: nv, j1: 0 }
      for (let j = best.j0; j < best.j1; j++) for (let i = best.i0; i < best.i1; i++) { if (left[j * nu + i] > 0) { fresh.i0 = Math.min(fresh.i0, i); fresh.i1 = Math.max(fresh.i1, i + 1); fresh.j0 = Math.min(fresh.j0, j); fresh.j1 = Math.max(fresh.j1, j + 1) } left[j * nu + i] = 0 }
      const span = (b) => ({ u0: U[b.i0], u1: U[b.i1], v0: V[b.j0], v1: V[b.j1] }); rects.push({ ...span(best), fresh: span(fresh) })
    }
    lid(ring, eave + 0.02)
    if (!rects.length) return
    const main = rects[0], wide = (q) => q.u1 - q.u0, deep = (q) => q.v1 - q.v0; main.long = measured == null ? wide(main) >= deep(main) : Math.abs(Math.cos(measured - axis)) > 0.7
    const steep = (ridge - eave) / ((main.long ? deep(main) : wide(main)) / 2)
    rects.forEach((q, n) => {
      if (n) {
        q.long = wide(q) >= deep(q)
        if (q.long === main.long) { Object.assign(q, q.fresh); const [lo, hi, m0, m1] = q.long ? [q.v0, q.v1, main.v0, main.v1] : [q.u0, q.u1, main.u0, main.u1]; if (hi - lo < 4.6 && (Math.abs(lo - m1) < 0.8 || Math.abs(hi - m0) < 0.8)) return leanTo(q, Math.abs(lo - m1) < 0.8, steep) }
      }
      const half = (q.long ? deep(q) : wide(q)) / 2, high = n ? Math.min(ridge - 0.12 * n, eave + Math.max(0.6, steep * half)) : ridge, ends = [true, true]
      let a = q.long ? q.u0 : q.v0, b = q.long ? q.u1 : q.v1
      if (n) {
        const m0 = q.long ? main.u0 : main.v0, m1 = q.long ? main.u1 : main.v1, line = q.long === main.long ? null : (m0 + m1) / 2, across = q.long ? q.v0 < main.v1 - 0.5 && q.v1 > main.v0 + 0.5 : q.u0 < main.u1 - 0.5 && q.u1 > main.u0 + 0.5
        // the end which lies in the main body stops under its ridge, or at its gable when both ridges run the same way
        if (across) { if (a > m0 - 0.6 && a < m1 - 0.6) { const to = line ?? m1 - 0.3; if (b - to > 1) { a = to; ends[0] = false } } if (b < m1 + 0.6 && b > m0 + 0.6) { const to = line ?? m0 + 0.3; if (to - a > 1) { b = to; ends[1] = false } } }
      }
      const P = q.long ? xy : (u, v) => xy(v, u), lo = q.long ? q.v0 : q.u0, hi = q.long ? q.v1 : q.u1
      if (q.long) pitched(P(a, lo), P(b, lo), P(a, hi), P(b, hi), eave, high, hip, ends); else pitched(P(b, lo), P(a, lo), P(b, hi), P(a, hi), eave, high, hip, [ends[1], ends[0]])
    })
    /** a narrow part along the main body: one slope which runs up under the main roof */
    function leanTo(q, above, steep) {
      const P = q.long ? xy : (al, ac) => xy(ac, al), [a, b, lo, hi] = q.long ? [q.u0, q.u1, q.v0, q.v1] : [q.v0, q.v1, q.u0, q.u1], [inner, outer, s] = above ? [lo, hi, 1] : [hi, lo, -1], w = hi - lo, slope = 0.34, x = (slope * w) / Math.max(steep - slope, 0.3), z = (d) => eave + THICK + slope * (w - d), o = P(0, 0), dirOf = (p) => [p[0] - o[0], p[1] - o[1], 0], look = dirOf(P(0, s)), side = dirOf(P(1, 0))
      const at = (al, d) => [...P(al, inner + s * d), z(d)], A = a - 0.2, B = b + 0.2, out = w + 0.4
      roof([at(A, out), at(B, out), at(B, -x), at(A, -x)]); trim([at(A, out), at(B, out), [...at(B, out).slice(0, 2), z(out) - THICK], [...at(A, out).slice(0, 2), z(out) - THICK]], look)
      for (const [al, d] of [[a, -1], [b, 1]]) wall([[...P(al, outer), eave - 0.02], [...P(al, inner), eave - 0.02], [...P(al, inner), z(0)], [...P(al, outer), eave + THICK]], [side[0] * d, side[1] * d, 0])
    }
  }
}
