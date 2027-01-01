"""The tall chimneys. Where they stand and how high the two highest are says the national map (ZABAGED, ČÚZK, CC BY 4.0), the rest is measured
in the surface of June 2024 (DMP OK, ČÚZK) and on the aerial photo, where a chimney leans like a house and shows its side.
  .venv/bin/python map/chimneys.py
Writes map/chimneys.json [{id, at: [x, y], base, h, how: map | surface | photo (where the height is from), wide: [below, at the top], tip: where the photo
shows the top, colour, pipes: 2 where two steel pipes stand side by side}]. A chimney of which neither says how high it is, is left out."""
import json, math, os, sys
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "../bake")]
from raster import SIDE, raster  # noqa: E402
from frame import TILE  # noqa: E402
# number in ZABAGED: place, the top on the photo, width below and at the top, height of the map (0: not given), pipes
KNOWN = {"4819681": ((362.0, -583.8), (363.2, -572.7), 4.6, 2.4, 58, 1), "4819678": ((-886.1, -20.4), (-880.9, -28.6), 5.7, 2.8, 50, 1), "4819768": ((-10.6, -1936.9), (-8.2, -1941.2), 3.4, 3.4, 0, 1), "4819680": ((412.4, -243.8), (415.1, -252.7), 0.9, 0.9, 0, 2)}
def photo(p):
    """the median colour of the photo on a square metre"""
    i, j = (int(v // TILE) for v in p); a = np.asarray(Image.open(os.path.join(HERE, f"../cache/photo/{i}_{j}.webp")).convert("RGB")); x, y = int((p[0] - i * TILE) * 8), int(((j + 1) * TILE - p[1]) * 8); return np.median(a[max(0, y - 4):y + 4, max(0, x - 4):x + 4].reshape(-1, 3), 0)
houses = {h["id"]: np.mean(h["pts"], 0) for h in json.load(open(os.path.join(HERE, "town.json")))["houses"]}; lean = json.load(open(os.path.join(HERE, "lean.json"))); places = np.array(lean["places"]); out = []
for k, (at, tip, low, top, high, pipes) in KNOWN.items():
    b = (int(at[0] // SIDE), int(at[1] // SIDE)); x, y = np.meshgrid(np.arange(at[0] - 6, at[0] + 6.1, 0.5), np.arange(at[1] - 6, at[1] + 6.1, 0.5)); land = raster("dmr5g", 1.0, "dmr5g", b); base = float(land(np.array([at[0]]), np.array([at[1]]))[0]); up = raster("dmp", 0.5, "dmp05", b)(x, y) - base
    seen, how = float(up.max()), "map"; place = at
    if seen > 20: m = up > 0.6 * seen; place = (float(x[m].mean()), float(y[m].mean()))
    if not high and seen > 20: high, how = seen, "surface"
    if not high:
        # how far its top lies aside on the photo, by the lean of that picture of the houses around which leans the same way
        d = np.array(tip) - at; near = sorted({lean["houses"][i] for i in sorted((i for i in lean["houses"] if i in houses), key=lambda i: math.dist(houses[i], at))[:40]}); v = np.array(at) - places[near]; r = np.hypot(*v.T); high, how = float(np.hypot(*d) / (r[int((v @ d / r).argmax())] / lean["height"])), "photo"
    # the colour of its sunny side, below its aerials
    d = np.array(tip) - at; side = np.array([-d[1], d[0]]) / np.hypot(*d) * (low + top) / 4; c = max((np.median([photo(np.array(at) + d * t + side * o) for t in (0.15, 0.25, 0.35)], 0) for o in (-0.6, -0.3, 0, 0.3, 0.6)), key=lambda q: float(q.sum()))
    out.append({"id": f"z{k}", "at": [round(v, 1) for v in place], "base": round(base, 2), "h": round(high, 1), "how": how, "wide": [low, top], "tip": list(tip), "colour": "#" + "".join(f"{int(v):02x}" for v in c), **({"pipes": pipes} if pipes > 1 else {})}); print(out[-1], "surface says", round(seen, 1))
json.dump(out, open(os.path.join(HERE, "chimneys.json"), "w"), separators=(",", ":"))
