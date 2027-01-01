"""The town from the air: cuts the orthophoto of ČÚZK into the tiles of the model.

    .venv/bin/python bake/photo.py             downloads what is missing, then cuts
    .venv/bin/python bake/photo.py --offline   only cuts

The photo is open data, © ČÚZK, CC BY 4.0. Changed here: turned into the frame of this project, cut, compressed.
Writes cache/photo/<i>_<j>.webp, one square of 128 m with 1024 px on a side (12.5 cm a pixel), north up.
"""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
from frame import N, E, O, TILE, tiles

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
RAW, OUT = os.path.join(ROOT, "cache/photo-raw"), os.path.join(ROOT, "cache/photo")
URL = "https://ags.cuzk.cz/arcgis1/rest/services/ORTOFOTO/MapServer/export"
PX, CHUNK = 0.125, 3          # metres a pixel; tiles on a side of one downloaded picture
os.makedirs(RAW, exist_ok=True); os.makedirs(OUT, exist_ok=True)

def chunk(ci, cj):
    """one downloaded picture: its name, box in S-JTSK and size; the axes of S-JTSK are turned against ours"""
    x, y, s = ci * CHUNK * TILE, cj * CHUNK * TILE, CHUNK * TILE
    c = np.array([O + a * E + b * N for a in (x, x + s) for b in (y, y + s)])
    lo, hi = np.floor(c.min(0)) - 1, np.ceil(c.max(0)) + 1
    w, h = np.round((hi - lo) / PX).astype(int)
    assert max(w, h) <= 4096, (w, h)
    return os.path.join(RAW, f"{ci}_{cj}.jpg"), lo, hi, (int(w), int(h))

def load(c):
    path, lo, hi, (w, h) = chunk(*c)
    if os.path.exists(path): return 0
    if "--offline" in sys.argv: raise SystemExit(f"{path} is missing")
    q = f"?bbox={lo[0]},{lo[1]},{hi[0]},{hi[1]}&bboxSR=5514&imageSR=5514&size={w},{h}&format=jpg&f=image"
    subprocess.run(["curl", "-s", "-f", "-m", "120", "--retry", "3", "-A", "ceska-trebova-3d/1.0", "-o", path + ".part", URL + q], check=True)
    os.replace(path + ".part", path); return 1

def cut(c):
    path, lo, hi, (w, h) = chunk(*c); im = None; n = 0
    for (i, j) in tiles():
        if (i // CHUNK, j // CHUNK) != c: continue
        out = os.path.join(OUT, f"{i}_{j}.webp")
        if os.path.exists(out): continue
        im = im or Image.open(path).convert("RGB")
        # pixel of the tile -> metres of the town -> S-JTSK -> pixel of the picture
        size, m = round(TILE / PX), PX
        p0 = O + i * TILE * E + (j + 1) * TILE * N
        ax, ay, dx, dy = (p0[0] - lo[0]) / PX, (hi[1] - p0[1]) / PX, E * m / PX, -N * m / PX
        im.transform((size, size), Image.AFFINE, (dx[0], dy[0], ax, -dx[1], -dy[1], ay), Image.BICUBIC).save(out, quality=82, method=4); n += 1
    return n

if __name__ == "__main__":
    chunks = sorted({(i // CHUNK, j // CHUNK) for i, j in tiles()})
    with ThreadPoolExecutor(4) as ex: got = sum(ex.map(load, chunks))
    with ThreadPoolExecutor(3) as ex: made = sum(ex.map(cut, chunks))
    print(f"{len(chunks)} pictures ({got} new), {len(tiles())} tiles ({made} new)")
