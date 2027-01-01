"""The frame of the town: metres from the middle of Staré náměstí, x east, y north, and its squares of 128 m."""
import numpy as np
from pyproj import Transformer

LAT0, LON0 = 49.901705, 16.447964
_sj = Transformer.from_crs(4326, 5514, always_xy=True)
O = np.array(_sj.transform(LON0, LAT0))                       # the middle of the square in S-JTSK
_e = np.array(_sj.transform(LON0 + 1e-4, LAT0)) - O; E = _e / np.linalg.norm(_e)
_n = np.array(_sj.transform(LON0, LAT0 + 1e-4)) - O; N = _n - E * (_n @ E); N /= np.linalg.norm(N)

TILE = 128
X0, X1, Y0, Y1 = -1280, 896, -1024, 768                       # what the lidar ground covers, in whole squares
def tiles():
    """[i, j] of every square; it lies between i·128 and (i+1)·128 metres east, j·128 and (j+1)·128 north"""
    return [(i, j) for j in range(Y0 // TILE, Y1 // TILE) for i in range(X0 // TILE, X1 // TILE)]
