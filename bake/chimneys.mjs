/**
 * Draws the tall chimneys of map/chimneys.json: a round shaft which grows narrower. Their place, height and width are measured; the aerials and
 * platforms on them are not here.
 */
import fs from 'node:fs'
import path from 'node:path'
import { ROOT } from './map.mjs'

export const chimneys = JSON.parse(fs.readFileSync(path.join(ROOT, 'map/chimneys.json'), 'utf8'))
const ring = (x, y, r, z, n) => Array.from({ length: n }, (_, i) => [x + r * Math.cos((2 * Math.PI * i) / n), y + r * Math.sin((2 * Math.PI * i) / n), z])
/** the plan of a chimney at the ground */
export const plan = (c) => ring(...c.at, c.pipes ? 1.4 : c.wide[0] / 2, 0, 12).map(([x, y]) => [x, y])
/** gives its faces to `add(corners, where they look, colour)`; `n` sides */
export function chimney(c, colour, n, add) {
  for (const [x, y] of c.pipes ? [[c.at[0] - 0.8, c.at[1]], [c.at[0] + 0.8, c.at[1]]] : [c.at]) {
    const low = ring(x, y, c.wide[0] / 2, c.base - 1, n), top = ring(x, y, c.wide[1] / 2, c.base + c.h, n), mouth = ring(x, y, c.wide[1] * 0.36, c.base + c.h + 0.01, n)
    for (let i = 0; i < n; i++) { const k = (i + 1) % n, a = (2 * Math.PI * (i + 0.5)) / n; add([low[i], low[k], top[k], top[i]], [Math.cos(a), Math.sin(a), 0], colour) }
    add(top, [0, 0, 1], colour); add(mouth, [0, 0, 1], [0.02, 0.02, 0.02])
  }
}
