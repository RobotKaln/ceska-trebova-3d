/**
 * The power lines and the masts of map/power.json. Where a pole stands, the voltage and the number of wires are from the map, the height of some towers
 * is measured; their lattice, their arms and how the wires hang are a sketch.
 */
import * as THREE from 'three'

/** the arms of a pole [height, half of its length] and where n wires hang on it [aside, height] */
function rig({ kind, h }, n) {
  if (kind === 'portal') return { arms: [], wires: Array.from({ length: n }, (_, i) => [n > 1 ? (i / (n - 1) - 0.5) * 5 : 0, h]) }
  if (kind === 'pole') return { arms: n > 3 ? [[h - 0.3, 1.3], [h - 1.5, 1.3]] : [[h - 0.3, 1.3]], wires: [[-1.25, h - 0.1], [0, h + 0.2], [1.25, h - 0.1], [-1.25, h - 1.3], [0, h - 1.3], [1.25, h - 1.3]].slice(0, n) }
  const k = h > 24 ? 1 : 0.45, arms = [[h - 2.5 * k, 2.8 * k + 0.3], [h - 6 * k, 3.8 * k + 0.3], [h - 9.5 * k, 3 * k + 0.3]]
  if (n <= 3) return h > 24 ? { arms, wires: [[-arms[0][1], arms[0][0] - 1], [arms[1][1], arms[1][0] - 1], [-arms[2][1], arms[2][0] - 1]].slice(0, n) } : { arms: [[h - 0.9, 1.7]], wires: [[-1.6, h - 1.2], [0, h], [1.6, h - 1.2]].slice(0, n) }
  const wide = n > 6 ? 1.6 : 1; return { arms: arms.map(([z, w]) => [z, w * wide]), wires: arms.flatMap(([z, w]) => [-1, 1].flatMap((s) => (n > 6 ? [s * w * wide, s * w * 0.8] : [s * w]).map((a) => [a, z - k]))).slice(0, n) }
}

export function power({ poles, spans }, ground, honest, guess) {
  const p = [], normal = [], c = [], group = new THREE.Group(), v = new THREE.Vector3(), side = new THREE.Vector3(), up = new THREE.Vector3(), colour = new THREE.Color()
  let paint = [0, 0, 0, 1]
  const flat = (a, b, d, e, n) => { for (const q of [a, b, d, a, d, e]) { p.push(q.x, q.y, q.z); normal.push(n.x, n.y, n.z); c.push(...paint) } }
  /** a bar with so many sides, `r` and `s` thick at its ends */
  const bar = (a, b, r, s = r, sides = 3) => {
    v.subVectors(b, a).normalize(); side.set(0, 1, 0); if (Math.abs(v.y) > 0.9) side.set(1, 0, 0); side.cross(v).normalize(); up.crossVectors(v, side); const on = (q, t, w) => q.clone().addScaledVector(side, Math.cos(t) * w).addScaledVector(up, Math.sin(t) * w)
    for (let i = 0; i < sides; i++) { const t = (2 * Math.PI * i) / sides, u = (2 * Math.PI * (i + 1)) / sides, m = (t + u) / 2; flat(on(a, t, r), on(a, u, r), on(b, u, s), on(b, t, s), side.clone().multiplyScalar(Math.cos(m)).addScaledVector(up, Math.sin(m))) }
  }
  const most = poles.map(() => 0); for (const [a, b, n] of spans) { most[a] = Math.max(most[a], n); most[b] = Math.max(most[b], n) }
  poles.forEach((q, i) => {
    const [x, y] = q.at, [ax, ay] = q.arm, z = ground(x, y), h = q.h, at = (along, across, t) => new THREE.Vector3(x + ax * along - ay * across, z + t, -(y + ay * along + ax * across)); q.base = z
    colour.set(q.colour); paint = [colour.r, colour.g, colour.b, q.how === 'guess' ? 0.5 : 1]
    if (q.kind === 'pole') { bar(at(0, 0, -0.3), at(0, 0, h), 0.19, 0.11, 6); q.wide = 0.3 }
    else if (q.kind === 'portal') { for (const s of [-3.8, 3.8]) bar(at(s, 0, -0.3), at(s, 0, h), 0.22, 0.22, 4); bar(at(-3.8, 0, h), at(3.8, 0, h), 0.25, 0.25, 4); q.wide = 3.8 }
    else {
      // four legs which come together, and crosses between them
      const low = q.kind === 'mast' ? (h > 36 ? 1.7 : 0.8) : h > 30 ? 2.7 : h > 24 ? 1.9 : 0.45 + h * 0.025, high = q.kind === 'mast' ? low * 0.5 : h > 24 ? 0.45 : 0.25, w = (t) => low + (high - low) * Math.min(1, t / (h * 0.9)), corner = ([s, r], t) => at(s * w(t), r * w(t), t), legs = [[-1, -1], [1, -1], [1, 1], [-1, 1]], thick = h > 24 ? 0.09 : 0.055
      for (const l of legs) { bar(corner(l, -0.3), corner(l, h * 0.9), thick); bar(corner(l, h * 0.9), corner(l, h), thick) }
      for (let t = 0; t < h - 0.5;) { const top = Math.min(h, t + Math.max(0.9, w(t) * 2)); for (let k = 0; k < 4; k++) { const a = legs[k], b = legs[(k + 1) % 4]; bar(corner(a, t), corner(b, top), thick * 0.55); bar(corner(b, t), corner(a, top), thick * 0.55) } t = top }
      q.wide = low
    }
    if (most[i]) for (const [t, w] of rig(q, most[i]).arms) { bar(at(-w, 0, t), at(w, 0, t), q.kind === 'pole' ? 0.07 : 0.09); if (q.kind === 'tower') for (const s of [-1, 1]) bar(at(s * w, 0, t), at(0, 0, t + (h > 24 ? 1.3 : 0.6)), 0.05) }
  })
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(normal, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(c, 4))
  const steel = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }), tint = (k) => `if (honest > .5 && ${k}) diffuseColor.rgb = mix(diffuseColor.rgb, ${guess}, .8);`
  steel.onBeforeCompile = (s) => { s.uniforms.honest = honest; s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float honest;').replace('#include <color_fragment>', `diffuseColor.rgb *= vColor.rgb; ${tint('vColor.a < .7')}`) }
  group.add(new THREE.Mesh(g, steel))

  // ---- the wires: they hang the more the longer they are, and fade away from afar, where they are thinner than a point of the picture ----
  const line = []
  for (const [a, b, n] of spans) {
    const A = poles[a], B = poles[b], u = [B.at[0] - A.at[0], B.at[1] - A.at[1]], l = Math.hypot(...u), turn = (q) => (q.arm[0] * -u[1] + q.arm[1] * u[0] < 0 ? -1 : 1), from = rig(A, n).wires, to = rig(B, n).wires, s = turn(A), t = turn(B), steps = Math.max(4, Math.min(12, Math.round(l / 14))), sag = l * l / 8000
    const order = (w, k) => w.map(([d, h]) => [d * k, h]).sort((e, f) => e[0] - f[0] || e[1] - f[1]), P = order(from, s), Q = order(to, t)
    for (let i = 0; i < Math.min(P.length, Q.length); i++) {
      const on = (q, [d, h], k) => [q.at[0] + q.arm[0] * d * k, q.at[1] + q.arm[1] * d * k, q.base + h], e = on(A, P[i], s), f = on(B, Q[i], t), pt = (k) => [e[0] + (f[0] - e[0]) * k, e[2] + (f[2] - e[2]) * k - sag * 4 * k * (1 - k), -(e[1] + (f[1] - e[1]) * k)]
      for (let k = 0; k < steps; k++) line.push(...pt(k / steps), ...pt((k + 1) / steps))
    }
  }
  const w = new THREE.BufferGeometry(); w.setAttribute('position', new THREE.Float32BufferAttribute(line, 3))
  const wire = new THREE.LineBasicMaterial({ color: '#3a3f44', transparent: true, depthWrite: false })
  wire.onBeforeCompile = (s) => { s.uniforms.honest = honest; s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float honest;').replace('#include <color_fragment>', `${tint('true')}\ndiffuseColor.a = .75 * (1. - .9 * smoothstep(120., 1100., 1. / gl_FragCoord.w));`) }
  group.add(new THREE.LineSegments(w, wire))
  return {
    group, poles, spans,
    /** the pole which a ray from `o` along `d` meets within reach of a finger: { pole, t: how far } */
    hit(o, d, most = 900) {
      let best = null
      for (const q of poles) {
        const x = q.at[0] - o.x, z = -q.at[1] - o.z, flat = d.x * d.x + d.z * d.z || 1e-9, t = (x * d.x + z * d.z) / flat; if (t < 1 || t > most || (best && t > best.t)) continue
        const off = Math.hypot(d.x * t - x, d.z * t - z), h = o.y + d.y * t; if (off < q.wide * 0.8 + t * 0.006 && h > q.base - 0.5 && h < q.base + q.h + 1) best = { pole: q, t }
      }
      return best
    },
  }
}
