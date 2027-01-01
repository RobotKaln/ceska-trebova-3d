"""The frame of the town: metres from the middle of Staré náměstí, x east, y north, and its squares of 128 m."""
import json, os
import numpy as np
from pyproj import Transformer

LAT0, LON0 = 49.901705, 16.447964
_sj = Transformer.from_crs(4326, 5514, always_xy=True)
O = np.array(_sj.transform(LON0, LAT0))                       # the middle of the square in S-JTSK
_e = np.array(_sj.transform(LON0 + 1e-4, LAT0)) - O; E = _e / np.linalg.norm(_e)
_n = np.array(_sj.transform(LON0, LAT0 + 1e-4)) - O; N = _n - E * (_n @ E); N /= np.linalg.norm(N)

TILE = 128
_f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../map/extent.json"); _e = json.load(open(_f)) if os.path.exists(_f) else {"x0": 0, "x1": 0, "y0": 0, "y1": 0, "squares": []}
X0, X1, Y0, Y1 = (_e[k] for k in ("x0", "x1", "y0", "y1"))      # the box around all squares of the town
SQUARES = {tuple(s) for s in _e["squares"]}
def houses():
    """The houses which stand, with what the surface of the day of the photo says about them (map/surface.py); `new` are those finished after the photo."""
    m = os.path.join(os.path.dirname(_f), ""); s = m + "surface.json"; S = json.load(open(s)) if os.path.exists(s) else {}
    return [{**h, **{k: v for k, v in S.get(h["id"], {}).items() if k != "why"}} for h in json.load(open(m + "town.json"))["houses"] if "gone" not in S.get(h["id"], {})]
def tiles():
    """[i, j] of every square of the town; it lies between i·128 and (i+1)·128 metres east, j·128 and (j+1)·128 north"""
    return sorted(SQUARES, key=lambda s: (s[1], s[0]))
