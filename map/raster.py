"""Reading the height models of ČÚZK (CC BY 4.0) over blocks of 8 × 8 squares of the town; what was downloaded stays in cache/map/."""
import json, os, subprocess
import numpy as np
from scipy import ndimage
from frame import E, N, O, TILE
from tif import read_tif
HERE = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(HERE, "../cache/map"); os.makedirs(RAW, exist_ok=True)
SIDE, ROOM = 8 * TILE, 100
Z0 = json.load(open(os.path.join(HERE, "ground.json")))["z0"]

def raster(svc, px, tag, at):
    """(heights, a function which reads them at places of the town) over one block"""
    c = np.array([O + x * E + y * N for x in (at[0] * SIDE - ROOM, (at[0] + 1) * SIDE + ROOM) for y in (at[1] * SIDE - ROOM, (at[1] + 1) * SIDE + ROOM)]); lo, hi = np.floor(c.min(0)), np.ceil(c.max(0)); W, H = ((hi - lo) / px).astype(int)
    p = os.path.join(RAW, f"{tag}_{at[0]}_{at[1]}.tif")
    if not os.path.exists(p):
        subprocess.run(["curl", "-s", "-f", "-m", "100", "--retry", "3", "--retry-delay", "4", "-o", p + ".part", f"https://ags.cuzk.gov.cz/arcgis2/rest/services/{svc}/ImageServer/exportImage?bbox={lo[0]:.0f},{lo[1]:.0f},{hi[0]:.0f},{hi[1]:.0f}"
                        f"&bboxSR=5514&imageSR=5514&size={W},{H}&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image"], check=True); os.replace(p + ".part", p)
    A = read_tif(p); assert A.shape == (H, W), (A.shape, H, W); bad = ~np.isfinite(A) | (A < 100) | (A > 2000)
    if bad.any(): A = A[tuple(ndimage.distance_transform_edt(bad, return_distances=False, return_indices=True))]
    def read(x, y):
        sx, sy = O[0] + x * E[0] + y * N[0], O[1] + x * E[1] + y * N[1]
        return ndimage.map_coordinates(A, [(hi[1] - sy) / px - 0.5, (sx - lo[0]) / px - 0.5], order=1, mode="nearest") - Z0
    return read
