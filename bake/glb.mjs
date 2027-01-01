/** Writing the files of the model: packed meshes with few materials. */
import fs from 'node:fs'
import path from 'node:path'
import { Document, Logger, NodeIO } from '@gltf-transform/core'
import { ALL_EXTENSIONS, EXTMeshoptCompression, EXTTextureWebP, KHRMeshQuantization } from '@gltf-transform/extensions'
import { quantize, reorder, weld } from '@gltf-transform/functions'
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer'
import { clamp } from './map.mjs'

await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready])
export const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder })
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
export const bin = () => ({ p: [], n: [], uv: [], c: [] })
/** adds a convex face given around its edge in the frame of the map, turned to look along `look`; uv and colour are for each corner */
export function face(b, pts, look, uv, colour) {
  let n = [0, 0, 0]; for (let i = 1; i + 1 < pts.length; i++) { const q = cross(sub(pts[i], pts[0]), sub(pts[i + 1], pts[0])); n = n.map((v, k) => v + q[k]) }
  const l = Math.hypot(...n); if (l < 1e-5) return
  const turned = n[0] * look[0] + n[1] * look[1] + n[2] * look[2] < 0; n = n.map((v) => (turned ? -v : v) / l)
  for (let i = 1; i + 1 < pts.length; i++) for (const k of turned ? [0, i + 1, i] : [0, i, i + 1]) { const v = pts[k]; b.p.push(v[0], v[2], -v[1]); b.n.push(n[0], n[2], -n[1]); if (uv) b.uv.push(...uv[k]); if (colour) b.c.push(...colour[k]) }
}
/** writes `parts` {name: bin}, their places counted from `pivot` [east, north]; `images` {name: webp} */
export async function write(file, parts, pivot, images = {}) {
  const doc = new Document().setLogger(new Logger(Logger.Verbosity.WARN)), buffer = doc.createBuffer(), scene = doc.createScene('town'); let count = 0, one = null
  doc.createExtension(KHRMeshQuantization).setRequired(true); doc.createExtension(EXTMeshoptCompression).setRequired(true).setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.FILTER })
  const acc = (type, array) => doc.createAccessor().setType(type).setArray(array).setBuffer(buffer)
  for (const [name, b] of Object.entries(parts)) {
    if (!b.p.length) continue
    const p = new Float32Array(b.p), mat = (b.n.length || !one ? doc.createMaterial(name) : one).setRoughnessFactor(0.9).setMetallicFactor(0); for (let i = 0; i < p.length; i += 3) { p[i] -= pivot[0]; p[i + 2] += pivot[1] }
    const prim = doc.createPrimitive().setMaterial(mat).setAttribute('POSITION', acc('VEC3', p))
    if (b.n.length) prim.setAttribute('NORMAL', acc('VEC3', new Float32Array(b.n)))
    if (b.uv.length) prim.setAttribute('TEXCOORD_0', acc('VEC2', new Float32Array(b.uv)))
    if (b.c.length) prim.setAttribute('COLOR_0', acc('VEC4', Uint8Array.from(b.c, (v) => Math.round(clamp(v, 0, 1) * 255))).setNormalized(true))
    if (images[name]) { doc.createExtension(EXTTextureWebP).setRequired(true); mat.setBaseColorTexture(doc.createTexture(name).setMimeType('image/webp').setImage(new Uint8Array(images[name]))) }
    scene.addChild(doc.createNode(name).setMesh(doc.createMesh(name).addPrimitive(prim))); count += p.length / 9; one = mat
  }
  await doc.transform(weld(), reorder({ encoder: MeshoptEncoder }), quantize({ quantizePosition: 14, quantizeNormal: 8, quantizeTexcoord: 14 }))
  fs.mkdirSync(path.dirname(file), { recursive: true }); await io.write(file, doc)
  return { count, bytes: fs.statSync(file).size }
}
