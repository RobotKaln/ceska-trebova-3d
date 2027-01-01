/**
 * The town in the browser. Frame of three.js: x east, y up, z south; the data of the map say [east, north], so north = −z.
 * The photo of the ground and of the roofs is shown as it is, with its own morning light and shadows; walls and trees are
 * lit from where the sun stood when it was taken.
 */
import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js'
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js'

export const TILE = 128, BOX = { x0: -1280, y0: -1024, x1: 896, y1: 768 }, FAR = 4096
export const SUN = new THREE.Vector3(0.78, 0.6, 0.14).normalize()
const url = (f) => `${import.meta.env.BASE_URL}town/${f}`, json = (f) => fetch(url(f)).then((r) => r.json())
const SKY = new THREE.Color('#c9d8e4'), cols = (BOX.x1 - BOX.x0) / 2 + 1, rows = (BOX.y1 - BOX.y0) / 2 + 1
/** how the picture is developed: in the raw photo sunlit asphalt and paving are 10 to 20 % too red and the shadows deep and very blue */
const develop = `float l = dot(diffuseColor.rgb, vec3(.3,.59,.11)), dusk = 1. - smoothstep(.02, .2, l); vec3 c = mix(vec3(l), diffuseColor.rgb, 1.22 - .55 * dusk) * mix(vec3(1.02,1.13,1.13), vec3(1.85,1.72,1.40), dusk); diffuseColor.rgb = clamp(c, 0., 1.);`
/** 1 while the viewer shows what is measured and what is a guess */
const honest = { value: 0 }
const GUESS = 'vec3(.62,.50,.86)'

async function heights(name, w, h, unit) {
  const r = await fetch(url(`${name}.bin.gz`)); let b = await r.arrayBuffer()
  // some servers unpack .gz on their own
  if (new Uint8Array(b, 0, 2)[0] === 0x1f && new Uint8Array(b, 0, 2)[1] === 0x8b) b = await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()
  const d = new Int16Array(b), z = new Float32Array(w * h); let first = 0
  for (let j = 0; j < h; j++) { let v = first + d[j * w]; first = v; z[j * w] = v * unit; for (let i = 1; i < w; i++) { v += d[j * w + i]; z[j * w + i] = v * unit } }
  return z
}
/** loads a picture no larger than `most` pixels on a side; the ground counts its rows from the south, a roof from the north */
async function picture(f, most, imageOrientation = 'flipY') {
  const blob = await (await fetch(url(f))).blob(); let im = await createImageBitmap(blob, { imageOrientation })
  if (Math.max(im.width, im.height) > most) { const k = most / Math.max(im.width, im.height), full = im; im = await createImageBitmap(blob, { imageOrientation, resizeWidth: Math.round(full.width * k), resizeHeight: Math.round(full.height * k), resizeQuality: 'high' }); full.close() }
  const t = new THREE.Texture(im); t.flipY = false; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; t.needsUpdate = true; t.addEventListener('dispose', () => im.close())
  return t
}
const photo = (map, tint) => { const m = new THREE.MeshBasicMaterial({ map, color: map ? 0xffffff : 0x77716c, vertexColors: !!tint }); m.onBeforeCompile = (s) => {
  s.uniforms.honest = honest
  s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nuniform float honest; float h2(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }`)
    .replace('#include <map_fragment>', `#include <map_fragment>\n${develop}`)
    .replace('#include <color_fragment>', tint ? `if (honest > .5 && vColor.a < .7) diffuseColor.rgb = mix(diffuseColor.rgb, ${GUESS}, .6);` : '')
}; m.customProgramCacheKey = () => `photo${tint}`; return m }

export async function open(scene, progress) {
  scene.background = SKY; scene.fog = new THREE.Fog(SKY, 1400, 6500)
  scene.add(new THREE.HemisphereLight('#e6eef6', '#a39a8a', 2.1)); const sun = new THREE.DirectionalLight('#fff1dc', 2); sun.position.copy(SUN); scene.add(sun)
  const sky = new THREE.Mesh(new THREE.SphereGeometry(7800, 24, 12), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false, uniforms: { low: { value: SKY } }, vertexShader: 'varying float h; void main(){ h = normalize(position).y; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: 'uniform vec3 low; varying float h; void main(){ gl_FragColor = vec4(mix(low, vec3(.16,.36,.66), smoothstep(.0, .55, h)), 1.);\n#include <colorspace_fragment>\n}' }))
  sky.renderOrder = -1; sky.frustumCulled = false; scene.add(sky)

  let done = 0; const step = (p) => p.then((v) => { progress(++done / 9); return v })
  const [z, far, wide, country, squares, places, trees, houses, names] = await Promise.all([heights('ground', cols, rows, 0.01), heights('around', 513, 513, 0.1), picture('ground.webp', 4096), picture('around.webp', 4096), json('squares.json'), json('places.json'), json('trees.json'), json('houses.json'), json('names.json')].map(step))
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), bilinear = (a, w, h, gx, gy) => { gx = clamp(gx, 0, w - 1.001); gy = clamp(gy, 0, h - 1.001); const i = Math.floor(gx), j = Math.floor(gy), u = gx - i, v = gy - j, k = j * w + i; return (a[k] * (1 - u) + a[k + 1] * u) * (1 - v) + (a[k + w] * (1 - u) + a[k + w + 1] * u) * v }
  const inTown = (x, y) => x > BOX.x0 && x < BOX.x1 && y > BOX.y0 && y < BOX.y1
  /** height of the ground at [east, north] */
  const ground = (x, y) => (inTown(x, y) ? bilinear(z, cols, rows, (x - BOX.x0) / 2, (y - BOX.y0) / 2) : bilinear(far, 513, 513, (x + FAR) / 16, (y + FAR) / 16))

  // ---- the country around: the surface measured with its woods ----
  {
    const g = new THREE.BufferGeometry(), p = new Float32Array(513 * 513 * 3), uv = new Float32Array(513 * 513 * 2), index = []
    for (let j = 0; j < 513; j++) for (let i = 0; i < 513; i++) { const k = j * 513 + i; p[k * 3] = i * 16 - FAR; p[k * 3 + 1] = far[k]; p[k * 3 + 2] = FAR - j * 16; uv[k * 2] = i / 512; uv[k * 2 + 1] = j / 512 }
    for (let j = 0; j < 512; j++) for (let i = 0; i < 512; i++) { const x = i * 16 - FAR, y = j * 16 - FAR; if (x >= BOX.x0 && x < BOX.x1 && y >= BOX.y0 && y < BOX.y1) continue; const a = j * 513 + i; index.push(a, a + 1, a + 514, a, a + 514, a + 513) }
    g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); g.setIndex(index); g.computeBoundingSphere()
    scene.add(new THREE.Mesh(g, photo(country)))
  }

  // ---- the ground of the town: near squares in full detail ----
  const lands = [], coarse = photo(wide)
  function patch(i, j, s) {
    const n = TILE / s, g = new THREE.BufferGeometry(), p = [], uv = [], index = [], put = (a, b, drop) => { const x = i * TILE + a * s, y = j * TILE + b * s; p.push(x, z[((y - BOX.y0) / 2) * cols + (x - BOX.x0) / 2] - drop, -y); uv.push(s > 2 ? (x - BOX.x0) / (BOX.x1 - BOX.x0) : a / n, s > 2 ? (y - BOX.y0) / (BOX.y1 - BOX.y0) : b / n) }
    for (let b = 0; b <= n; b++) for (let a = 0; a <= n; a++) put(a, b, 0)
    for (let b = 0; b < n; b++) for (let a = 0; a < n; a++) { const k = b * (n + 1) + a; index.push(k, k + 1, k + n + 2, k, k + n + 2, k + n + 1) }
    // a skirt hides the cracks between squares of different detail
    for (const edge of [(t) => [t, 0], (t) => [n, t], (t) => [n - t, n], (t) => [0, n - t]]) for (let t = 0; t < n; t++) { const k = p.length / 3, [a, b] = edge(t), [c, d] = edge(t + 1); put(a, b, 0); put(c, d, 0); put(c, d, 2.5); put(a, b, 2.5); index.push(k, k + 2, k + 1, k, k + 3, k + 2) }
    g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(index); g.computeBoundingSphere(); return g
  }
  for (let i = BOX.x0 / TILE; i < BOX.x1 / TILE; i++) for (let j = BOX.y0 / TILE; j < BOX.y1 / TILE; j++) { const m = new THREE.Mesh(patch(i, j, 8), coarse); scene.add(m); lands.push({ i, j, far: m, near: null, level: 0, busy: false, x: (i + 0.5) * TILE, y: (j + 0.5) * TILE }) }

  // ---- houses ----
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder), wallMat = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }), glass = windowMaterial(), town = new THREE.Group(), blocks = []; scene.add(town)
  wallMat.onBeforeCompile = (s) => { s.uniforms.honest = honest; s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float honest;').replace('#include <color_fragment>', `diffuseColor.rgb *= vColor.rgb; if (honest > .5 && vColor.a < .7) diffuseColor.rgb = mix(diffuseColor.rgb, ${GUESS}, .7);`) }
  for (const [i, j] of squares) blocks.push({ file: `houses/${i}_${j}`, x: (i + 0.5) * TILE, y: (j + 0.5) * TILE, group: null, roof: null, level: 0, busy: false })
  for (const p of places) if (p.roof) blocks.push({ file: `places/${p.zone}_roof`, x: p.x, y: p.y, group: null, roof: null, level: 0, busy: false })
  async function raise(b) {
    const { scene: g } = await loader.loadAsync(url(`${b.file}.glb`)); b.group = g; g.position.set(b.x, 0, -b.y)
    g.traverse((o) => { if (!o.isMesh) return; const kind = o.material.name; o.material = kind === 'roof' ? (b.roof = photo(null, true)) : kind === 'wall' ? wallMat : glass; if (kind === 'window') b.windows = o; o.matrixAutoUpdate = false; o.updateMatrix() })
    g.updateMatrixWorld(true); town.add(g)
  }
  for (const p of places) p.at = new THREE.Vector3(p.x, p.z, -p.y)
  const marks = new THREE.Group(); scene.add(marks)
  async function place(p) { const { scene: g } = await loader.loadAsync(url(`places/${p.zone}.glb`)); g.position.copy(p.at); g.updateMatrixWorld(true); g.traverse((o) => { if (o.isMesh) daylight(o.material) }); marks.add(g); p.group = g }

  // ---- trees: where the lidar saw them, as high and wide as it measured; what kind they are nobody knows ----
  const groves = plant(trees, ground, scene)

  // ---- what is loaded and how finely, by the distance of the camera ----
  const eye = new THREE.Vector3(); let running = 0
  // what fails is tried three times, each time later, and then left out: the rest of the town must not wait for it
  const job = (o, f) => { o.busy = true; running++; f().then(() => { o.fails = 0 }, (e) => { console.warn(String(e)); o.fails = (o.fails ?? 0) + 1; o.rest = performance.now() + 2000 * o.fails ** 2 }).finally(() => { o.busy = false; running--; state.dirty = true }) }, idle = (o) => !o.busy && !(o.fails > 2) && !(o.rest > performance.now())
  function update(camera) {
    eye.copy(camera.position); const up = Math.max(0, eye.y - ground(eye.x, -eye.z)), away = (o) => Math.hypot(Math.max(0, Math.abs(o.x - eye.x) - TILE / 2), Math.max(0, Math.abs(o.y + eye.z) - TILE / 2), up * 0.9)
    for (const b of blocks) { b.d = away(b); if (b.windows) b.windows.visible = !honest.value && b.d < 620 }
    for (const l of lands) l.d = away(l)
    for (const g of groves) { const d = Math.hypot(g.userData.x - eye.x, g.userData.y + eye.z); g.visible = d < 2600; g.userData.detail(d + up < 330) }
    if (running > 5) return
    for (const p of places) if (!p.group && idle(p)) { job(p, () => place(p)); return }
    for (const b of blocks.filter(idle).sort((a, c) => a.d - c.d)) {
      if (running > 5) return
      if (!b.group) { job(b, () => raise(b)); continue }
      const want = b.d < 260 ? 3 : b.d < 750 ? 2 : 1
      if (want > b.level || (want < b.level && b.d > [0, 0, 950, 420][b.level])) job(b, async () => { const t = await picture(`${b.file}.webp`, [0, 200, 640, 1536][want], 'none'); b.roof.map?.dispose(); const fresh = !b.roof.map; b.roof.map = t; b.roof.color.set(0xffffff); if (fresh) b.roof.needsUpdate = true; b.level = want })
    }
    for (const l of lands.filter(idle).sort((a, c) => a.d - c.d)) {
      if (running > 5) return
      const want = l.d < 240 ? 2 : l.d < 620 ? 1 : 0
      if (want > l.level) job(l, async () => { const t = await picture(`ground/${l.i}_${l.j}.webp`, want > 1 ? 1024 : 448); if (l.near) { l.near.material.map.dispose(); l.near.material.map = t } else { l.near = new THREE.Mesh(patch(l.i, l.j, 2), photo(t)); scene.add(l.near); l.far.visible = false } l.level = want })
      else if (want < l.level && l.d > (l.level > 1 ? 380 : 800)) { scene.remove(l.near); l.near.geometry.dispose(); l.near.material.map.dispose(); l.near.material.dispose(); l.near = null; l.level = 0; l.far.visible = true; state.dirty = true }
    }
  }
  const state = { ground, houses: lay(houses), names, town, marks, update, dirty: true, get loading() { return running }, get ready() { return [...blocks, ...places].every((o) => o.group || o.fails > 2) }, honest(on) { honest.value = on ? 1 : 0; state.dirty = true } }
  return state
}

/** the hand-made models were painted for an evening: by day their colours are paler, metal is dull and no window is lit */
function daylight(m) {
  if (m.userData.day) return; m.userData.day = true; if (m.map) m.map.anisotropy = 4; m.emissiveIntensity = 0; if (/Window|Glass|Glow|Room/.test(m.name)) { m.color.set('#3a4651'); m.userData.glass = true } m.metalness = Math.min(m.metalness, 0.2); m.roughness = Math.max(m.roughness, 0.6)
  m.onBeforeCompile = (s) => { s.fragmentShader = s.fragmentShader.replace('#include <color_fragment>', '#include <color_fragment>\nvec3 g = vec3(dot(diffuseColor.rgb, vec3(.3,.59,.11))); diffuseColor.rgb = mix(g, diffuseColor.rgb, .74); diffuseColor.rgb = mix(diffuseColor.rgb, sqrt(diffuseColor.rgb), .28);') }; m.customProgramCacheKey = () => 'day'
}

/** a window of a house: a frame, a cross and glass which shows the sky; the same one everywhere, it is only a sketch */
function windowMaterial() {
  const c = document.createElement('canvas'); c.width = 64; c.height = 96; const g = c.getContext('2d'); g.fillStyle = '#e9e6df'; g.fillRect(0, 0, 64, 96)
  const sky = g.createLinearGradient(0, 0, 0, 96); sky.addColorStop(0, '#6d8296'); sky.addColorStop(0.5, '#3c4a58'); sky.addColorStop(1, '#2a333d'); g.fillStyle = sky
  for (const [x, y, w, h] of [[6, 6, 24, 26], [34, 6, 24, 26], [6, 36, 24, 54], [34, 36, 24, 54]]) g.fillRect(x, y, w, h)
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.flipY = false; t.anisotropy = 4
  return new THREE.MeshLambertMaterial({ map: t, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 })
}

/** where a tree stands, how high and wide it is and its colour are measured; the shape of the crown is a sketch */
function crown() { const m = new THREE.MeshLambertMaterial({ vertexColors: true }); m.onBeforeCompile = (s) => { s.uniforms.honest = honest; s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float honest;').replace('#include <color_fragment>', `#include <color_fragment>\nif (honest > .5) diffuseColor.rgb = mix(diffuseColor.rgb, ${GUESS}, .3);`) }; return m }

/** a crown: a lumpy ball, shaded darker below */
function crownShape(detail) {
  const rough = new THREE.IcosahedronGeometry(1, detail); rough.deleteAttribute('normal'); rough.deleteAttribute('uv'); const ball = mergeVertices(rough), p = ball.attributes.position, shade = new Float32Array(p.count * 3), v = new THREE.Vector3()
  for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); const k = 1 + 0.13 * Math.sin(v.x * 5.1 + 1) * Math.sin(v.y * 4.3 + 2) + 0.1 * Math.sin(v.z * 6.7 + v.x * 3); p.setXYZ(i, v.x * k, v.y * k, v.z * k); const s = 0.62 + 0.38 * THREE.MathUtils.smoothstep(v.y, -0.9, 0.5); shade.set([s, s, s], i * 3) }
  ball.setAttribute('color', new THREE.BufferAttribute(shade, 3)); ball.computeVertexNormals()
  return ball
}

function plant(trees, ground, scene) {
  const ball = crownShape(5), coarse = crownShape(1)
  const trunk = new THREE.CylinderGeometry(0.6, 1, 1, 6, 1, true).translate(0, 0.5, 0), leaf = crown(), bark = new THREE.MeshLambertMaterial({ color: '#ffffff' }), cells = new Map(), groves = [], m = new THREE.Matrix4(), v = new THREE.Vector3(), q = new THREE.Quaternion(), c = new THREE.Color(), c2 = new THREE.Color(), up = new THREE.Vector3(0, 1, 0)
  for (const t of trees) { const k = `${Math.floor(t[0] / 256)},${Math.floor(t[1] / 256)}`; if (!cells.has(k)) cells.set(k, []); cells.get(k).push(t) }
  for (const [key, list] of cells) {
    const crowns = new THREE.InstancedMesh(coarse, leaf, list.length), stems = new THREE.InstancedMesh(trunk, bark, list.length), g = new THREE.Group(), [i, j] = key.split(',').map(Number)
    list.forEach(([x, y, h, r, red, green, blue], n) => {
      const z = ground(x, y), wide = Math.min(Math.max(r * 1.25, h * 0.2, 1), h * 0.44), low = h * (h > 6 ? 0.24 : 0.12), tall = (h - low) / 2
      q.setFromAxisAngle(up, (n * 2.4) % 6.28); m.compose(v.set(x, z + low + tall, -y), q, new THREE.Vector3(wide, tall, wide)); crowns.setMatrixAt(n, m)
      // the crown from above is in full light; here the light comes on its own
      c.setRGB(red / 255, green / 255, blue / 255, THREE.SRGBColorSpace).lerp(c2.setRGB(0.1, 0.18, 0.045), 0.5).multiplyScalar(1.75); crowns.setColorAt(n, c)
      const w = 0.05 + h * 0.014; m.compose(v.set(x, z - 0.2, -y), q, new THREE.Vector3(w, low + tall * 0.7, w)); stems.setMatrixAt(n, m); stems.setColorAt(n, c.set('#5d5044'))
    })
    crowns.computeBoundingSphere(); stems.computeBoundingSphere(); g.add(crowns, stems); g.userData = { x: (i + 0.5) * 256, y: (j + 0.5) * 256, detail(near) { crowns.geometry = near ? ball : coarse } }; scene.add(g); groves.push(g)
  }
  return groves
}

/** the plans of the houses, sorted so that one can ask who stands at a place */
function lay(houses) {
  const cells = new Map(), S = 32
  for (const h of houses) { const xs = h.pts.filter((_, i) => !(i % 2)), ys = h.pts.filter((_, i) => i % 2); h.box = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]; h.at = [(h.box[0] + h.box[2]) / 2, (h.box[1] + h.box[3]) / 2]; for (let i = Math.floor(h.box[0] / S); i <= Math.floor(h.box[2] / S); i++) for (let j = Math.floor(h.box[1] / S); j <= Math.floor(h.box[3] / S); j++) { const k = i * 4096 + j; if (!cells.has(k)) cells.set(k, []); cells.get(k).push(h) } }
  const inside = (p, x, y) => { let odd = false; for (let i = 0, j = p.length - 2; i < p.length; j = i, i += 2) if (p[i + 1] > y !== p[j + 1] > y && x < ((p[j] - p[i]) * (y - p[i + 1])) / (p[j + 1] - p[i + 1]) + p[i]) odd = !odd; return odd }
  const edge = (p, x, y) => { let d = Infinity; for (let i = 0, j = p.length - 2; i < p.length; j = i, i += 2) { const ax = p[j], ay = p[j + 1], dx = p[i] - ax, dy = p[i + 1] - ay, t = Math.min(1, Math.max(0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1))); d = Math.min(d, Math.hypot(ax + dx * t - x, ay + dy * t - y)) } return d }
  return {
    all: houses,
    /** the house at a place, or one nearer than `m` metres */
    at(x, y, m = 0) { let best = null, far = m; for (const h of cells.get(Math.floor(x / S) * 4096 + Math.floor(y / S)) ?? []) { if (x < h.box[0] - m || x > h.box[2] + m || y < h.box[1] - m || y > h.box[3] + m) continue; if (inside(h.pts, x, y)) return h; const d = edge(h.pts, x, y); if (d < far) { far = d; best = h } } return best },
  }
}
